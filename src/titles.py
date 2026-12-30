"""Episode typography shared by the transparent video layer and the JPEG."""
import re
from pathlib import Path


def validate(options):
    for key in ("enabled", "shadow", "thumbnail", "progress"):
        if type(options[key]) is not bool:
            raise ValueError(f"title.{key} wymaga true lub false.")
    for key, maximum in (("position_x", 1), ("position_y", 1), ("max_width", 1),
                         ("max_height", 1), ("font_size", 300), ("display_duration", 86400),
                         ("fade", 60)):
        value = options[key]
        if type(value) not in (int, float) or not 0 <= value <= maximum:
            raise ValueError(f"Niepoprawna wartość title.{key}.")
    for axis, dimension in (("position_x", "max_width"), ("position_y", "max_height")):
        if not options[dimension] or options[axis] + options[dimension] > 1:
            raise ValueError("Obszar napisów musi mieścić się w kadrze.")
    if not options["font_size"] or not isinstance(options["font"], str):
        raise ValueError("Sprawdź font i font_size.")
    if not re.fullmatch("#[0-9a-fA-F]{6}", str(options["color"])):
        raise ValueError("title.color wymaga koloru #RRGGBB.")
    if not isinstance(options["text"], str):
        raise ValueError("title.text musi być tekstem.")
    options["text"] = " ".join(options["text"].split())
    episode = options["episode"]
    if episode is not None and (type(episode) is not int or episode < 1):
        raise ValueError("Numer odcinka musi być dodatnią liczbą całkowitą.")


def wrap(text, font, width):
    lines = []
    line = ""
    for word in text.split():
        candidate = f"{line} {word}".strip()
        if font.getlength(candidate) <= width:
            line = candidate
            continue
        if line:
            lines.append(line)
        line = ""
        for char in word:
            if line and font.getlength(line + char) > width:
                lines.append(line)
                line = ""
            line += char
    if line:
        lines.append(line)
    return "\n".join(lines)


def layer(size, options, thumbnail=False):
    from PIL import Image, ImageDraw, ImageFont

    w, h = size
    scale = min(w / 1920, h / 1080)
    x, y = round(w * options["position_x"]), round(h * options["position_y"])
    width = round(w * options["max_width"])
    height = round(h * (options["max_height"] + options["position_y"])) - y
    canvas = Image.new("RGBA", (width, height))
    draw = ImageDraw.Draw(canvas)
    family = options["font"]
    bundled = family == "Lora"
    path = Path(__file__).resolve().parents[1] / "fonts/Lora.ttf" if bundled else Path(family)

    def font(px, weight):
        face = ImageFont.truetype(str(path), px)
        if bundled:
            face.set_variation_by_name(weight)
        return face

    inset = max(1, round(3 * scale))
    top = inset
    if options["episode"] is not None:
        label = f"ODCINEK  {options['episode']:02d}"
        face = font(max(6, round((34 if thumbnail else 28) * scale)), "SemiBold")
        gold = "#FFCF89"
        box = draw.textbbox((0, 0), label, font=face)
        end = box[2] + inset
        bottom = top + box[3] - box[1]
        if end > width or bottom > height:
            raise ValueError("Za mało miejsca na numer odcinka.")
        draw.text((inset, top - box[1]), label, font=face, fill=gold)
        if end + 100 * scale < width:
            mid = (top + bottom) // 2
            draw.line((end + 22 * scale, mid, end + 100 * scale, mid), gold, max(1, round(2 * scale)))
        top = bottom + round(24 * scale)
    if options["text"]:
        maximum = round(options["font_size"] * scale * (1.45 if thumbnail else 1))
        for px in range(maximum, 4, -1):
            face = font(px, "Bold" if thumbnail else "Medium")
            spacing = round(px * 0.21)
            text = wrap(options["text"], face, width - 3 * inset)
            left, upper, right, lower = draw.multiline_textbbox((0, 0), text, font=face, spacing=spacing)
            if right - left <= width - 3 * inset and lower - upper <= height - top - 2 * inset:
                break
        else:
            raise ValueError("Tytuł się nie mieści. Skróć tekst lub zwiększ obszar napisów.")
        if options["shadow"]:
            draw.multiline_text((2 * inset - left, top - upper + inset), text,
                                fill="#08101C99", font=face, spacing=spacing)
        draw.multiline_text((inset - left, top - upper), text, fill=options["color"],
                            font=face, spacing=spacing)
    return canvas, (x, y)


def prepare(image, size, config, overlay, thumbnail):
    try:
        from PIL import Image, ImageOps
    except ImportError as exc:
        raise RuntimeError("Napisy wymagają Pillow. Uruchom python -m pip install -r requirements.txt") from exc
    options = config["title"]
    canvas, position = layer(size, options)
    canvas.save(overlay)
    if thumbnail:
        with Image.open(image) as source:
            cover = ImageOps.pad(ImageOps.exif_transpose(source).convert("RGBA"), (1920, 1080),
                                 color=config["background"])
        base = Image.new("RGBA", cover.size, config["background"])
        base.alpha_composite(cover)
        text, origin = layer(base.size, options, thumbnail=True)
        base.alpha_composite(text, origin)
        base.convert("RGB").save(thumbnail, quality=94, optimize=True)
    return position
