"""Rendu des notifications en GIF 64×64 pour l'écran du sac."""

from __future__ import annotations

from functools import lru_cache
from io import BytesIO
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .const import MAX_IMAGE_FILE_BYTES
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
    if not frames:
        raise ValueError("Aucune image à générer")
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


def _frame_to_rgb(img: Image.Image) -> Image.Image:
    """Compose une image (RGBA, LA ou palette transparente) sur fond noir RGB."""
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        background = Image.new("RGBA", rgba.size, (0, 0, 0, 255))
        return Image.alpha_composite(background, rgba).convert("RGB")
    return img.convert("RGB")


def render_static_image(img: Image.Image) -> bytes:
    """Redimensionne une image quelconque (ou GIF animé) pour l'écran."""
    frames: list[Image.Image] = []
    durations: list[int] = []
    n = getattr(img, "n_frames", 1)
    for i in range(min(n, 120)):
        img.seek(i)
        frame = _frame_to_rgb(img)
        frame.thumbnail((SIZE, SIZE), Image.Resampling.LANCZOS)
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


def render_image_file(path: str | Path, max_bytes: int = MAX_IMAGE_FILE_BYTES) -> bytes:
    """Ouvre un fichier image (en vérifiant sa taille) et le rend en GIF 64×64."""
    file_path = Path(path)
    try:
        size = file_path.stat().st_size
    except OSError as err:
        raise ValueError(f"Image illisible : {err}") from err
    if size > max_bytes:
        raise ValueError(f"Fichier image trop volumineux ({size} octets, maximum {max_bytes})")
    try:
        with Image.open(file_path) as img:
            return render_static_image(img)
    except (OSError, Image.UnidentifiedImageError) as err:
        raise ValueError(f"Image illisible : {err}") from err


def render_image_bytes(data: bytes, max_bytes: int = MAX_IMAGE_FILE_BYTES) -> bytes:
    """Rend une image en mémoire (ex. capture caméra) en GIF 64×64."""
    if not data:
        raise ValueError("Image vide")
    if len(data) > max_bytes:
        raise ValueError(f"Image trop volumineuse ({len(data)} octets, maximum {max_bytes})")
    try:
        with Image.open(BytesIO(data)) as img:
            return render_static_image(img)
    except (OSError, Image.UnidentifiedImageError) as err:
        raise ValueError(f"Image illisible : {err}") from err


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
    if not message:
        raise ValueError("Le message est vide")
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
    if not message.strip():
        raise ValueError("Le message est vide")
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
    if not lines:
        raise ValueError("Le message est vide")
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
    if not message.strip():
        raise ValueError("Le message est vide")
    font = _font(SCROLL_FONT_SIZE)
    probe = ImageDraw.Draw(base)
    text_w = _width(probe, message, font)
    lh = _line_height(font)
    y = top + max(0, (SIZE - top - lh) // 2)
    distance = text_w + SIZE  # entre par la droite, sort par la gauche

    # Estime le pas initial selon la largeur pour éviter de générer des centaines de frames inutiles.
    step = min(8, max(2, ((distance // 180) + 1) * 2))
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


# --- Clignotants ----------------------------------------------------------------

SIGNAL_LEFT = "gauche"
SIGNAL_RIGHT = "droite"
SIGNAL_HAZARD = "detresse"
SIGNAL_DIRECTIONS = (SIGNAL_LEFT, SIGNAL_RIGHT, SIGNAL_HAZARD)
SIGNAL_COLOR: RGB = (255, 140, 0)
SIGNAL_STEP_MS = 120
SIGNAL_OFF_MS = 300


def _chevron(draw: ImageDraw.ImageDraw, x: int, pointing_left: bool, color: RGB) -> None:
    """Chevron épais (6 px) de 14 px de large, bien visible de loin."""
    w, top, bottom, mid = 14, 9, SIZE - 10, SIZE // 2
    tip, back = (x, x + w) if pointing_left else (x + w, x)
    for end_y in (top, bottom):
        draw.line([(back, end_y), (tip, mid)], fill=color, width=6)
    r = 3
    draw.ellipse([tip - r, mid - r, tip + r, mid + r], fill=color)


@lru_cache(maxsize=16)
def render_turn_signal(direction: str, color: RGB = SIGNAL_COLOR) -> bytes:
    """Clignotant animé : trois chevrons qui s'allument dans le sens du virage.

    « detresse » : les deux côtés clignotent ensemble (feux de détresse).
    """
    if direction not in SIGNAL_DIRECTIONS:
        raise ValueError(f"Direction inconnue : {direction}")
    color = tuple(color)
    frames: list[Image.Image] = []
    durations: list[int] = []

    if direction == SIGNAL_HAZARD:
        for lit in (True, False):
            img, draw = _new_draw((0, 0, 0))
            if lit:
                _chevron(draw, 1, True, color)
                _chevron(draw, 13, True, color)
                _chevron(draw, SIZE - 15, False, color)
                _chevron(draw, SIZE - 27, False, color)
            frames.append(img)
            durations.append(450)
        return _to_gif(frames, durations)

    left = direction == SIGNAL_LEFT
    # Positions de droite à gauche pour un virage à gauche (et inversement).
    xs = [42, 25, 8] if left else [8, 25, 42]
    for count in range(1, len(xs) + 1):
        img, draw = _new_draw((0, 0, 0))
        for x in xs[:count]:
            _chevron(draw, x, left, color)
        frames.append(img)
        durations.append(SIGNAL_STEP_MS)
    durations[-1] = 350
    frames.append(_new_draw((0, 0, 0))[0])
    durations.append(SIGNAL_OFF_MS)
    return _to_gif(frames, durations)


# --- Rotation de messages ---------------------------------------------------------


def _static_frame(
    message: str,
    title: str | None,
    text_color: RGB,
    title_color: RGB,
    background: RGB,
) -> Image.Image:
    """Une page fixe ; ValueError si le message ne tient pas sur l'écran."""
    base, draw = _new_draw(background)
    top = 0
    if title and title.strip():
        top, _ = _draw_title(draw, title, title_color)
    layout = _static_layout(message.strip(), top, background)
    if layout is None:
        raise ValueError(f"Message trop long pour une page : « {message[:30]} »")
    font, lines, lh, total = layout
    y = top + (SIZE - top - total) // 2
    for line in lines:
        draw.text(((SIZE - _width(draw, line, font)) // 2, y), line, font=font, fill=text_color)
        y += lh + LINE_GAP
    return base


def parse_rotation_item(item: str) -> tuple[str | None, str]:
    """« Titre | texte » → (titre, texte) ; sans « | », pas de titre."""
    if "|" in item:
        title, _, text = item.partition("|")
        return (title.strip() or None), text.strip()
    return None, item.strip()


def render_rotation(
    items: list[str],
    page_seconds: float = 4,
    text_color: RGB = (255, 255, 255),
    title_color: RGB = (255, 200, 0),
    background: RGB = (0, 0, 0),
) -> bytes:
    """Plusieurs messages qui tournent en boucle, dans un seul GIF.

    Le sac les fait défiler tout seul : un seul envoi Bluetooth.
    """
    entries = [parse_rotation_item(i) for i in items if i and i.strip()]
    if not entries:
        raise ValueError("Aucun message à afficher")
    frames = [
        _static_frame(text, title, tuple(text_color), tuple(title_color), tuple(background))
        for title, text in entries
    ]
    gif = _to_gif(frames, int(page_seconds * 1000))
    if len(gif) > MAX_GIF_BYTES:
        raise ValueError("Trop de messages pour l'écran du sac")
    return gif


# --- Pictogrammes : sushi (mode livraison), météo et bibliothèque d'icônes --------

WEATHER_KINDS = ("soleil", "nuageux", "pluie", "orage", "neige", "brouillard", "nuit")

# États « weather.* » de Home Assistant → pictogramme.
HA_CONDITION_TO_KIND = {
    "sunny": "soleil",
    "clear-night": "nuit",
    "partlycloudy": "nuageux",
    "cloudy": "nuageux",
    "rainy": "pluie",
    "pouring": "pluie",
    "lightning": "orage",
    "lightning-rainy": "orage",
    "snowy": "neige",
    "snowy-rainy": "neige",
    "hail": "neige",
    "fog": "brouillard",
    "windy": "nuageux",
    "windy-variant": "nuageux",
    "exceptional": "orage",
}

ICON_NAMES = (
    "heart",
    "warning",
    "battery",
    "bike",
    "stop",
    "coffee",
    "check",
    "smile",
    "tree",
    "gift",
    "snowflake",
    "star",
)

ICON_DEFAULT_COLORS: dict[str, RGB] = {
    "heart": (255, 40, 80),
    "warning": (255, 180, 0),
    "battery": (0, 220, 90),
    "bike": (0, 200, 255),
    "stop": (230, 30, 30),
    "coffee": (220, 150, 75),
    "check": (0, 220, 90),
    "smile": (255, 210, 0),
    "tree": (0, 180, 70),
    "gift": (230, 30, 50),
    "snowflake": (150, 220, 255),
    "star": (255, 210, 0),
}


def _star(draw: ImageDraw.ImageDraw, cx: int, cy: int, r: int, color: RGB) -> None:
    """Étoile à cinq branches."""
    points = []
    for i in range(10):
        a = math.radians(36 * i - 90)
        radius = r if i % 2 == 0 else r * 0.42
        points.append((cx + radius * math.cos(a), cy + radius * math.sin(a)))
    draw.polygon(points, fill=color)


def render_countdown(days: int, label: str, color: RGB = (255, 210, 0)) -> bytes:
    """Compte à rebours : « J-3 » en grand et le nom de l'événement dessous."""
    if days < 0:
        raise ValueError("la date est déjà passée")
    img, draw = _new_draw((0, 0, 0))
    big = "JOUR J" if days == 0 else f"J-{days}"
    size = 28
    while size > 10 and _width(draw, big, _font(size)) > SIZE - 4:
        size -= 1
    font = _font(size)
    draw.text(
        ((SIZE - _width(draw, big, font)) // 2, 24 - _line_height(font) // 2),
        big,
        font=font,
        fill=color,
    )
    small = _font(11)
    lines = _wrap(draw, label, small, SIZE - 2) or [label]
    for i, line in enumerate(lines[:2]):
        while line and _width(draw, line, small) > SIZE - 2:
            line = line[:-1]
        y = (44 if len(lines) == 1 else 39) + i * 12
        x = (SIZE - _width(draw, line, small)) // 2
        draw.text((x, y), line, font=small, fill=(255, 255, 255))
    return _to_gif([img])


def _sushi(draw: ImageDraw.ImageDraw, cx: int, cy: int) -> None:
    """Maki dessiné à la main : algue, riz, saumon (dessin original)."""
    draw.ellipse([cx - 15, cy - 9, cx + 15, cy + 13], fill=(20, 60, 30))  # côté algue
    draw.rectangle([cx - 15, cy - 1, cx + 15, cy + 3], fill=(20, 60, 30))
    draw.ellipse([cx - 15, cy - 13, cx + 15, cy + 5], fill=(30, 90, 45))  # dessus
    draw.ellipse([cx - 12, cy - 11, cx + 12, cy + 3], fill=(245, 245, 240))  # riz
    draw.ellipse([cx - 6, cy - 7, cx + 6, cy - 1], fill=(255, 120, 60))  # saumon
    draw.ellipse([cx - 3, cy - 6, cx + 1, cy - 4], fill=(255, 190, 150))


def _clock_page(now_text: str, color: RGB) -> Image.Image:
    img, draw = _new_draw((0, 0, 0))
    font = _font(22)
    draw.text(((SIZE - _width(draw, now_text, font)) // 2, 20), now_text, font=font, fill=color)
    return img


def render_delivery(now_text: str, label: str = "Livraison", accent: RGB = (255, 120, 60)) -> bytes:
    """Mode livraison : sushi + libellé, puis l'heure, en boucle."""
    img, draw = _new_draw((0, 0, 0))
    _sushi(draw, SIZE // 2, 24)
    font = _font(11)
    text = label
    while text and _width(draw, text, font) > SIZE - 2:
        text = text[:-1]
    draw.text(((SIZE - _width(draw, text, font)) // 2, 46), text, font=font, fill=accent)
    return _to_gif([img, _clock_page(now_text, (255, 255, 255))], [4000, 3000])


def _sun(
    draw: ImageDraw.ImageDraw, cx: int, cy: int, r: int = 9, color: RGB = (255, 200, 0)
) -> None:
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color)
    for i in range(8):
        a = i * math.pi / 4
        draw.line(
            [
                cx + math.cos(a) * (r + 3),
                cy + math.sin(a) * (r + 3),
                cx + math.cos(a) * (r + 7),
                cy + math.sin(a) * (r + 7),
            ],
            fill=color,
            width=2,
        )


def _cloud(draw: ImageDraw.ImageDraw, cx: int, cy: int, color: RGB = (210, 220, 235)) -> None:
    draw.ellipse([cx - 16, cy - 4, cx - 2, cy + 8], fill=color)
    draw.ellipse([cx - 9, cy - 11, cx + 7, cy + 5], fill=color)
    draw.ellipse([cx + 1, cy - 6, cx + 15, cy + 8], fill=color)
    draw.rectangle([cx - 10, cy + 1, cx + 9, cy + 8], fill=color)


def _weather_icon(draw: ImageDraw.ImageDraw, kind: str) -> None:
    cx, cy = SIZE // 2, 22
    if kind == "soleil":
        _sun(draw, cx, cy)
    elif kind == "nuit":
        draw.ellipse([cx - 10, cy - 10, cx + 10, cy + 10], fill=(240, 230, 160))
        draw.ellipse([cx - 4, cy - 14, cx + 14, cy + 4], fill=(0, 0, 0))
    elif kind == "nuageux":
        _sun(draw, cx + 8, cy - 6, r=6)
        _cloud(draw, cx - 2, cy + 2)
    elif kind == "pluie":
        _cloud(draw, cx, cy - 2)
        for dx in (-8, 0, 8):
            draw.line([cx + dx, cy + 9, cx + dx - 3, cy + 15], fill=(80, 160, 255), width=2)
    elif kind == "orage":
        _cloud(draw, cx, cy - 2, color=(150, 160, 175))
        draw.polygon(
            [
                (cx + 1, cy + 6),
                (cx - 5, cy + 14),
                (cx, cy + 14),
                (cx - 3, cy + 20),
                (cx + 6, cy + 10),
                (cx + 1, cy + 10),
            ],
            fill=(255, 220, 0),
        )
    elif kind == "neige":
        _cloud(draw, cx, cy - 2)
        for dx in (-8, 0, 8):
            draw.ellipse([cx + dx - 2, cy + 10, cx + dx + 2, cy + 14], fill=(255, 255, 255))
    else:  # brouillard
        for i, dy in enumerate((-6, 0, 6, 12)):
            draw.line(
                [cx - 14 + i % 2 * 3, cy + dy, cx + 14 - i % 2 * 3, cy + dy],
                fill=(180, 185, 195),
                width=3,
            )


def render_weather(
    kind: str,
    temperature: float | None = None,
    text: str | None = None,
    temperature_unit: str = "°C",
) -> bytes:
    """Pictogramme météo + température (+ petit texte optionnel)."""
    if kind not in WEATHER_KINDS:
        raise ValueError(f"Météo inconnue : {kind}")
    img, draw = _new_draw((0, 0, 0))
    _weather_icon(draw, kind)
    if temperature is not None:
        t = f"{round(temperature)}°"
        is_fahrenheit = temperature_unit.upper().endswith("F")
        temp_c = (temperature - 32.0) * 5.0 / 9.0 if is_fahrenheit else temperature
        cold = temp_c < 10
        color = (120, 190, 255) if cold else (255, 170, 60) if temp_c >= 25 else (255, 255, 255)
        font = _font(18 if text is None else 14)
        draw.text(
            ((SIZE - _width(draw, t, font)) // 2, 40 if text is None else 38),
            t,
            font=font,
            fill=color,
        )
    if text:
        font = _font(9)
        while text and _width(draw, text, font) > SIZE - 2:
            text = text[:-1]
        draw.text(
            ((SIZE - _width(draw, text, font)) // 2, 54),
            text,
            font=font,
            fill=(200, 200, 200),
        )
    return _to_gif([img])


@lru_cache(maxsize=32)
def render_icon(name: str, color: RGB | None = None) -> bytes:
    """Rend une icône pixel-art 64×64 intégrée."""
    if name not in ICON_NAMES:
        raise ValueError(f"Icône inconnue : {name}")
    c: RGB = tuple(color) if color is not None else ICON_DEFAULT_COLORS[name]
    img, draw = _new_draw((0, 0, 0))

    if name == "heart":
        draw.ellipse([10, 12, 34, 36], fill=c)
        draw.ellipse([30, 12, 54, 36], fill=c)
        draw.polygon([(11, 27), (53, 27), (32, 54)], fill=c)
        draw.ellipse([16, 17, 23, 24], fill=(255, 190, 205))
    elif name == "warning":
        draw.polygon([(32, 8), (57, 54), (7, 54)], fill=c)
        draw.rectangle([29, 22, 35, 39], fill=(0, 0, 0))
        draw.ellipse([28, 43, 36, 50], fill=(0, 0, 0))
    elif name == "battery":
        draw.rounded_rectangle([6, 18, 52, 46], radius=4, outline=c, width=4)
        draw.rectangle([52, 26, 58, 38], fill=c)
        for x in (13, 25, 37):
            draw.rectangle([x, 24, x + 8, 40], fill=c)
    elif name == "bike":
        # Roues
        draw.ellipse([6, 32, 26, 52], outline=c, width=3)
        draw.ellipse([38, 32, 58, 52], outline=c, width=3)
        # Cadre, guidon, selle
        draw.line([(16, 42), (30, 26), (45, 26), (48, 42)], fill=c, width=3)
        draw.line([(16, 42), (34, 42), (30, 26)], fill=c, width=3)
        draw.line([(34, 42), (45, 26)], fill=c, width=3)
        draw.line([(25, 22), (34, 22)], fill=c, width=3)  # selle
        draw.line([(43, 20), (50, 20)], fill=c, width=3)  # guidon
        draw.line([(45, 20), (45, 26)], fill=c, width=3)
    elif name == "stop":
        draw.polygon(
            [(20, 6), (44, 6), (58, 20), (58, 44), (44, 58), (20, 58), (6, 44), (6, 20)],
            fill=c,
        )
        font = _font(15)
        label = "STOP"
        draw.text(
            ((SIZE - _width(draw, label, font)) // 2, 23),
            label,
            font=font,
            fill=(255, 255, 255),
        )
    elif name == "coffee":
        # Vapeur
        for x in (20, 28, 36):
            draw.line([(x, 10), (x - 2, 16), (x + 2, 21)], fill=(200, 200, 200), width=2)
        # Tasse + anse + soucoupe
        draw.rounded_rectangle([12, 25, 44, 48], radius=4, fill=c)
        draw.arc([38, 28, 54, 44], start=270, end=90, fill=c, width=4)
        draw.rectangle([8, 51, 50, 55], fill=c)
    elif name == "check":
        draw.ellipse([6, 6, 58, 58], outline=c, width=4)
        draw.line([(17, 33), (28, 44), (47, 21)], fill=c, width=6)
    elif name == "smile":
        draw.ellipse([6, 6, 58, 58], fill=c)
        draw.ellipse([19, 21, 26, 28], fill=(0, 0, 0))
        draw.ellipse([38, 21, 45, 28], fill=(0, 0, 0))
        draw.arc([18, 24, 46, 48], start=20, end=160, fill=(0, 0, 0), width=4)
    elif name == "tree":
        draw.rectangle([28, 52, 36, 60], fill=(130, 75, 35))
        for top, half, bottom in ((10, 13, 26), (20, 19, 40), (32, 25, 53)):
            draw.polygon([(32, top), (32 + half, bottom), (32 - half, bottom)], fill=c)
        baubles = ((26, 22, 0), (38, 33, 1), (24, 37, 2), (43, 47, 0), (31, 46, 1), (17, 48, 2))
        for x, y, i in baubles:
            fill = ((255, 60, 60), (255, 210, 0), (90, 180, 255))[i]
            draw.ellipse([x - 2, y - 2, x + 2, y + 2], fill=fill)
        _star(draw, 32, 9, 7, (255, 220, 0))
    elif name == "gift":
        ribbon = (255, 215, 60)
        draw.rectangle([11, 32, 53, 57], fill=c)
        draw.rectangle([7, 22, 57, 32], fill=c)
        draw.rectangle([28, 22, 36, 57], fill=ribbon)
        draw.ellipse([14, 8, 32, 22], outline=ribbon, width=4)
        draw.ellipse([32, 8, 50, 22], outline=ribbon, width=4)
        draw.line([(7, 33), (57, 33)], fill=(0, 0, 0), width=1)
    elif name == "snowflake":
        for i in range(6):
            a = math.radians(60 * i - 90)
            tip = (32 + 27 * math.cos(a), 32 + 27 * math.sin(a))
            draw.line([(32, 32), tip], fill=c, width=3)
            base = (32 + 16 * math.cos(a), 32 + 16 * math.sin(a))
            for side in (-1, 1):
                b = a + side * math.radians(45)
                end = (base[0] + 9 * math.cos(b), base[1] + 9 * math.sin(b))
                draw.line([base, end], fill=c, width=2)
    elif name == "star":
        _star(draw, 32, 34, 29, c)

    return _to_gif([img])
