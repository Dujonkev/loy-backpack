"""Pure-Python unit tests for 64×64 LED matrix GIF rendering."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

from PIL import Image
import pytest

from custom_components.loy_backpack import protocol, render


def _open_gif(data: bytes) -> Image.Image:
    assert data.startswith((b"GIF87a", b"GIF89a"))
    assert len(data) <= protocol.MAX_GIF_BYTES
    img = Image.open(BytesIO(data))
    assert img.size == (render.SIZE, render.SIZE)
    return img


def test_render_color():
    gif = render.render_color((0, 255, 128))
    img = _open_gif(gif)
    assert img.convert("RGB").getpixel((32, 32)) == (0, 255, 128)


def test_render_text_short_and_with_title():
    gif = render.render_text("Salut", title="Info")
    img = _open_gif(gif)
    assert getattr(img, "n_frames", 1) == 1


def test_render_text_whitespace_raises_value_error():
    for empty in ("", "   ", "\n\t  "):
        with pytest.raises(ValueError):
            render.render_text(empty)


def test_render_pages_whitespace_raises_value_error():
    base, _ = render._new_draw((0, 0, 0))
    with pytest.raises(ValueError):
        render._render_pages("   \n  ", base, 0, (255, 255, 255))


def test_render_text_long_pages():
    long_msg = (
        "Bonjour tout le monde, ceci est un message assez long pour tenir sur plusieurs pages."
    )
    gif = render.render_text(long_msg)
    img = _open_gif(gif)
    assert getattr(img, "n_frames", 1) > 1


def test_render_text_scroll_long_string_optimized():
    # Previously started at step=2 even for wide banners.
    gif = render.render_text("Message defilant assez long pour tester le pas", scroll=True)
    img = _open_gif(gif)
    assert getattr(img, "n_frames", 1) > 1


def test_render_static_image_rgba_transparency_composited_on_black():
    # Transparent red pixels (alpha=0) must become black (0, 0, 0), not red!
    rgba = Image.new("RGBA", (64, 64), (255, 0, 0, 0))
    # Opaque green square in the center
    for x in range(24, 40):
        for y in range(24, 40):
            rgba.putpixel((x, y), (0, 255, 0, 255))
    gif = render.render_static_image(rgba)
    img = _open_gif(gif).convert("RGB")
    assert img.getpixel((0, 0)) == (0, 0, 0)
    assert img.getpixel((32, 32)) == (0, 255, 0)


def test_render_static_image_palette_transparency_composited_on_black():
    palette_img = Image.new("P", (64, 64), 0)
    # Palette index 0 = bright magenta, marked as transparent; index 1 = blue
    palette_img.putpalette([255, 0, 255, 0, 0, 255] + [0] * (256 * 3 - 6))
    palette_img.info["transparency"] = 0
    for x in range(20, 44):
        for y in range(20, 44):
            palette_img.putpixel((x, y), 1)
    gif = render.render_static_image(palette_img)
    img = _open_gif(gif).convert("RGB")
    assert img.getpixel((0, 0)) == (0, 0, 0)
    assert img.getpixel((32, 32)) == (0, 0, 255)


def test_render_image_file_size_guard(tmp_path: Path):
    img_path = tmp_path / "sample.png"
    Image.new("RGB", (32, 32), (10, 20, 30)).save(img_path, format="PNG")
    gif = render.render_image_file(img_path)
    _open_gif(gif)

    # Reject files exceeding max_bytes
    with pytest.raises(ValueError, match="trop volumineux"):
        render.render_image_file(img_path, max_bytes=10)

    # Reject missing files
    with pytest.raises(ValueError, match="illisible"):
        render.render_image_file(tmp_path / "missing.png")


def test_render_image_bytes_valid_and_invalid():
    buf = BytesIO()
    Image.new("RGB", (128, 96), (255, 128, 0)).save(buf, format="JPEG")
    gif = render.render_image_bytes(buf.getvalue())
    _open_gif(gif)

    with pytest.raises(ValueError, match="vide"):
        render.render_image_bytes(b"")
    with pytest.raises(ValueError, match="trop volumineuse"):
        render.render_image_bytes(buf.getvalue(), max_bytes=10)
    with pytest.raises(ValueError, match="illisible"):
        render.render_image_bytes(b"not-an-image")


def test_render_turn_signal_cached():
    render.render_turn_signal.cache_clear()
    for direction in render.SIGNAL_DIRECTIONS:
        first = render.render_turn_signal(direction)
        second = render.render_turn_signal(direction)
        assert first == second
        img = _open_gif(first)
        assert getattr(img, "n_frames", 1) >= 2
    info = render.render_turn_signal.cache_info()
    assert info.hits >= len(render.SIGNAL_DIRECTIONS)

    with pytest.raises(ValueError):
        render.render_turn_signal("invalid")


def test_render_rotation():
    gif = render.render_rotation(["Bus 7 | 4 min", "20:55"])
    img = _open_gif(gif)
    assert getattr(img, "n_frames", 1) == 2

    with pytest.raises(ValueError):
        render.render_rotation(["   ", ""])


def test_render_delivery():
    gif = render.render_delivery("19:45")
    img = _open_gif(gif)
    assert getattr(img, "n_frames", 1) == 2


def test_render_weather_celsius_and_fahrenheit():
    # 50°F == 10°C -> neutral white (not hot!), whereas 50°C would be hot orange!
    gif_f = render.render_weather("soleil", temperature=50.0, temperature_unit="°F")
    gif_c = render.render_weather("soleil", temperature=50.0, temperature_unit="°C")
    img_f = _open_gif(gif_f).convert("RGB")
    img_c = _open_gif(gif_c).convert("RGB")

    # Inspect bottom text region (y >= 40) colors
    pixels_f = {img_f.getpixel((x, y)) for x in range(64) for y in range(40, 64)}
    pixels_c = {img_c.getpixel((x, y)) for x in range(64) for y in range(40, 64)}
    assert (255, 255, 255) in pixels_f
    assert (255, 170, 60) not in pixels_f
    assert (255, 170, 60) in pixels_c

    # 32°F == 0°C -> cold blue
    gif_cold_f = render.render_weather("neige", temperature=32.0, temperature_unit="°F")
    img_cold = _open_gif(gif_cold_f).convert("RGB")
    pixels_cold = {img_cold.getpixel((x, y)) for x in range(64) for y in range(40, 64)}
    assert (120, 190, 255) in pixels_cold

    # All weather kinds render cleanly
    for kind in render.WEATHER_KINDS:
        _open_gif(render.render_weather(kind, temperature=18.0, text="Home"))

    with pytest.raises(ValueError):
        render.render_weather("tornado")


def test_render_icon_all_and_custom_color():
    render.render_icon.cache_clear()
    for name in render.ICON_NAMES:
        gif = render.render_icon(name)
        img = _open_gif(gif).convert("RGB")
        # Must not be all black
        colors = {rgb for _count, rgb in img.getcolors(maxcolors=256 * 256)}
        assert len(colors) >= 2
    # Custom color override
    custom = render.render_icon("heart", (0, 255, 255))
    img_custom = _open_gif(custom).convert("RGB")
    custom_colors = {rgb for _count, rgb in img_custom.getcolors(maxcolors=256 * 256)}
    assert (0, 255, 255) in custom_colors
    # Cache hit on repeat call
    assert render.render_icon("heart", (0, 255, 255)) == custom
    assert render.render_icon.cache_info().hits >= 1

    with pytest.raises(ValueError):
        render.render_icon("unknown_icon")


def test_render_countdown() -> None:
    for days in (0, 3, 365):
        img = Image.open(BytesIO(render.render_countdown(days, "Réveillon de Noël")))
        assert img.size == (64, 64)
    with pytest.raises(ValueError):
        render.render_countdown(-1, "Noël")


def test_christmas_icons_exist() -> None:
    for name in ("tree", "gift", "snowflake", "star"):
        assert name in render.ICON_NAMES
