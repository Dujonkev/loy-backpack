"""Rendu des notifications en GIF 64×64 pour l'écran du sac."""

from __future__ import annotations

from functools import lru_cache
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .protocol import MAX_GIF_BYTES

SIZE = 64
MARGIN = 1
STATIC_FONT_SIZES = (20, 16, 14, 12, 10)
SCROLL_FONT_SIZE = 22
TITLE_FONT_SIZE = 11
TITLE_GAP = 2
LINE_GAP = 1
# Objectif de poids raisonnable : chaque bloc de 196 octets prend ~0,1 s à envoyer.
TARGET_GIF_BYTES = 16_000
FRAME_MS = 70
PAGE_FONT_SIZE = 14
PAGE_MS = 2500

RGB = tuple[int, int, int]


FONT_PATH = Path(__file__).parent / "fonts" / "DejaVuSansCondensed-Bold.ttf"


@lru_cache(maxsize=16)
def _font(size: int) -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(str(FONT_PATH), size)
    except OSError:
        try:
            return ImageFont.load_default(size=size)
        except (TypeError, OSError):  # Pillow sans FreeType
            return ImageFont.load_default()


def _width(draw: ImageDraw.ImageDraw, text: str, font) -> int:
    left, _, right, _ = draw.textbbox((0, 0), text, font=font)
    return right - left


def _line_height(font) -> int:
    ascent, descent = font.getmetrics() if hasattr(font, "getmetrics") else (8, 2)
    return ascent + descent


def _new_draw(background: RGB) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGB", (SIZE, SIZE), background)
    draw = ImageDraw.Draw(img)
    draw.fontmode = "1"  # pas d'anticrénelage : plus net sur LED et GIF plus léger
    return img, draw


def _wrap(draw: ImageDraw.ImageDraw, text: str, font, max_w: int) -> list[str] | None:
    """Coupe en lignes ; None si un mot seul dépasse la largeur."""
    lines: list[str] = []
    for paragraph in text.splitlines() or [""]:
        current = ""
        for word in paragraph.split():
            if _width(draw, word, font) > max_w:
                return None
            candidate = f"{current} {word}" if current else word
            if _width(draw, candidate, font) <= max_w:
                current = candidate
            else:
                lines.append(current)
                current = word
        lines.append(current)
    return lines


def _draw_title(draw: ImageDraw.ImageDraw, title: str, color: RGB) -> tuple[int, str]:
    """Dessine le titre sur une ligne (tronqué si besoin). Renvoie la hauteur utilisée."""
    max_w = SIZE - 2 * MARGIN
    text = title.strip()
    for size in (TITLE_FONT_SIZE, TITLE_FONT_SIZE - 1, TITLE_FONT_SIZE - 2):
        font = _font(size)
        if _width(draw, text, font) <= max_w:
            break
    if _width(draw, text, font) > max_w:
        while text and _width(draw, text + "…", font) > max_w:
            text = text[:-1]
        text = text.rstrip() + "…"
    x = (SIZE - _width(draw, text, font)) // 2
    draw.text((x, 0), text, font=font, fill=color)
    return _line_height(font) + TITLE_GAP, text


def _static_layout(message: str, top: int, background: RGB):
    """Cherche la plus grande police où le message tient sans défiler."""
    _, draw = _new_draw(background)
    avail_h = SIZE - top
    for size in STATIC_FONT_SIZES:
        font = _font(size)
        lines = _wrap(draw, message, font, SIZE - 2 * MARGIN)
        if lines is None:
            continue
        lh = _line_height(font)
        total = len(lines) * lh + (len(lines) - 1) * LINE_GAP
        if total <= avail_h:
            return font, lines, lh, total
    return None


def _to_gif(frames: list[Image.Image], duration: int | list[int] = FRAME_MS) -> bytes:
    buf = BytesIO()
    if len(frames) == 1:
        frames[0].save(buf, format="GIF")
    else:
        frames[0].save(
            buf,
            format="GIF",
            save_all=True,
            append_images=frames[1:],
            duration=duration,
            loop=0,
            optimize=True,
            disposal=1,
        )
    return buf.getvalue()


def render_static_image(img: Image.Image) -> bytes:
    """Redimensionne une image quelconque (ou GIF animé) pour l'écran."""
    frames: list[Image.Image] = []
    durations: list[int] = []
    n = getattr(img, "n_frames", 1)
    for i in range(min(n, 120)):
        img.seek(i)
        frame = img.convert("RGB")
        frame.thumbnail((SIZE, SIZE), Image.LANCZOS)
        canvas = Image.new("RGB", (SIZE, SIZE), (0, 0, 0))
        canvas.paste(frame, ((SIZE - frame.width) // 2, (SIZE - frame.height) // 2))
        frames.append(canvas)
        durations.append(int(img.info.get("duration", 100)) or 100)
    gif = _to_gif(frames, durations if len(frames) > 1 else FRAME_MS)
    # Trop lourd : on garde une image sur deux, puis seulement la première.
    while len(gif) > MAX_GIF_BYTES and len(frames) > 1:
        frames = frames[::2]
        durations = [d * 2 for d in durations[::2]]
        gif = _to_gif(frames, durations if len(frames) > 1 else FRAME_MS)
    return gif


def render_color(color: RGB) -> bytes:
    """Écran rempli d'une couleur unie."""
    return _to_gif([Image.new("RGB", (SIZE, SIZE), tuple(color))])


def render_text(
    message: str,
    title: str | None = None,
    text_color: RGB = (255, 255, 255),
    title_color: RGB = (255, 200, 0),
    background: RGB = (0, 0, 0),
    scroll: bool | None = None,
) -> bytes:
    """Rend une notification.

    scroll=None : défilement seulement si le texte ne tient pas à l'écran.
    """
    message = " ".join(message.split()) if scroll else message.strip()
    text_color, title_color, background = (
        tuple(text_color),
        tuple(title_color),
        tuple(background),
    )

    base, draw = _new_draw(background)
    top = 0
    if title and title.strip():
        top, _ = _draw_title(draw, title, title_color)

    layout = None if scroll else _static_layout(message, top, background)
    if layout is not None:
        font, lines, lh, total = layout
        y = top + (SIZE - top - total) // 2
        for line in lines:
            x = (SIZE - _width(draw, line, font)) // 2
            draw.text((x, y), line, font=font, fill=text_color)
            y += lh + LINE_GAP
        return _to_gif([base])

    if scroll:
        return _render_scroll(" ".join(message.split()), base, top, text_color)
    return _render_pages(message, base, top, text_color)


def _render_pages(message: str, base: Image.Image, top: int, color: RGB) -> bytes:
    """Texte trop long : plusieurs pages qui s'enchaînent (GIF très léger)."""
    draw = ImageDraw.Draw(base)
    avail_h = SIZE - top
    for size in (PAGE_FONT_SIZE, PAGE_FONT_SIZE - 2, PAGE_FONT_SIZE - 4):
        font = _font(size)
        lines = _wrap(draw, message, font, SIZE - 2 * MARGIN)
        if lines is not None:
            break
    else:  # un mot plus large que l'écran : défilement
        return _render_scroll(" ".join(message.split()), base, top, color)
    lh = _line_height(font)
    per_page = max(1, (avail_h + LINE_GAP) // (lh + LINE_GAP))
    lines = [line for line in lines if line]
    frames = []
    for start in range(0, len(lines), per_page):
        page = lines[start : start + per_page]
        frame = base.copy()
        d = ImageDraw.Draw(frame)
        d.fontmode = "1"
        total = len(page) * lh + (len(page) - 1) * LINE_GAP
        y = top + (avail_h - total) // 2
        for line in page:
            d.text(((SIZE - _width(d, line, font)) // 2, y), line, font=font, fill=color)
            y += lh + LINE_GAP
        frames.append(frame)
    gif = _to_gif(frames, PAGE_MS)
    if len(gif) > MAX_GIF_BYTES:
        raise ValueError("Message trop long pour l'écran du sac")
    return gif


def _render_scroll(message: str, base: Image.Image, top: int, color: RGB) -> bytes:
    """Texte défilant de droite à gauche sous le titre."""
    font = _font(SCROLL_FONT_SIZE)
    probe = ImageDraw.Draw(base)
    text_w = _width(probe, message, font)
    lh = _line_height(font)
    y = top + max(0, (SIZE - top - lh) // 2)
    distance = text_w + SIZE  # entre par la droite, sort par la gauche

    step = 2
    while True:
        frames = []
        for offset in range(0, distance + 1, step):
            frame = base.copy()
            d = ImageDraw.Draw(frame)
            d.fontmode = "1"
            d.text((SIZE - offset, y), message, font=font, fill=color)
            frames.append(frame)
        gif = _to_gif(frames, FRAME_MS * step // 2)
        if len(gif) <= TARGET_GIF_BYTES or step >= 8:
            break
        step += 2
    if len(gif) > MAX_GIF_BYTES:
        raise ValueError("Message trop long pour l'écran du sac")
    return gif
