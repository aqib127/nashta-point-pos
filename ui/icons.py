"""Crisp vector-rendered offline icons and product thumbnails via Pillow.

Falls back gracefully if Pillow is not installed (no external dependencies required).
All generated PhotoImage objects are cached in memory per key/color/size.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Dict, Optional, Tuple

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps, ImageTk

    HAS_PIL = True
except Exception:
    HAS_PIL = False

_CACHE: Dict[Tuple, object] = {}


def _hex_to_rgba(color: str, alpha: int = 255) -> Tuple[int, int, int, int]:
    c = color.lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), alpha)


def _ss_canvas(size: int, scale: int = 4):
    s = size * scale
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    return img, draw, s, scale


def _finalize(img, size: int):
    out = img.resize((size, size), Image.LANCZOS)
    return ImageTk.PhotoImage(out)


def get_icon(name: str, color: str = "#FFFFFF", size: int = 18) -> Optional[object]:
    """Return a cached anti-aliased PhotoImage icon drawn procedurally."""
    if not HAS_PIL:
        return None
    key = ("icon", name, color, size)
    if key in _CACHE:
        return _CACHE[key]

    rgba = _hex_to_rgba(color)
    img, d, s, sc = _ss_canvas(size, scale=4)
    lw = max(2, int(size * 0.10 * sc))
    p = s * 0.16

    if name == "dashboard":
        # House icon
        d.polygon(
            [(s * 0.50, p), (s - p * 0.7, s * 0.48), (p * 0.7, s * 0.48)],
            fill=rgba,
        )
        d.rounded_rectangle(
            [s * 0.24, s * 0.44, s * 0.76, s - p * 0.85],
            radius=int(s * 0.06),
            fill=rgba,
        )
        d.rectangle([s * 0.43, s * 0.61, s * 0.57, s - p * 0.85], fill=(0, 0, 0, 0))

    elif name == "pos":
        # Shopping cart icon
        d.line([(s * 0.12, s * 0.20), (s * 0.24, s * 0.20), (s * 0.34, s * 0.62), (s * 0.80, s * 0.62)], fill=rgba, width=lw, joint="curve")
        d.polygon(
            [(s * 0.27, s * 0.30), (s * 0.88, s * 0.30), (s * 0.80, s * 0.58), (s * 0.33, s * 0.58)],
            fill=rgba,
        )
        r = s * 0.075
        d.ellipse([s * 0.38 - r, s * 0.77 - r, s * 0.38 + r, s * 0.77 + r], fill=rgba)
        d.ellipse([s * 0.72 - r, s * 0.77 - r, s * 0.72 + r, s * 0.77 + r], fill=rgba)

    elif name == "cart_outline":
        # Outlined cart icon (for empty state / header)
        d.line([(s * 0.10, s * 0.20), (s * 0.23, s * 0.20), (s * 0.35, s * 0.65), (s * 0.82, s * 0.65)], fill=rgba, width=lw, joint="curve")
        d.line([(s * 0.26, s * 0.32), (s * 0.88, s * 0.32), (s * 0.81, s * 0.58), (s * 0.33, s * 0.58)], fill=rgba, width=lw, joint="curve")
        r = s * 0.07
        d.ellipse([s * 0.39 - r, s * 0.79 - r, s * 0.39 + r, s * 0.79 + r], fill=rgba)
        d.ellipse([s * 0.74 - r, s * 0.79 - r, s * 0.74 + r, s * 0.79 + r], fill=rgba)

    elif name == "orders":
        # List icon
        for fy in (0.28, 0.50, 0.72):
            r = s * 0.055
            d.ellipse([s * 0.16 - r, s * fy - r, s * 0.16 + r, s * fy + r], fill=rgba)
            d.rounded_rectangle([s * 0.29, s * fy - r * 0.78, s * 0.86, s * fy + r * 0.78], radius=int(s * 0.03), fill=rgba)

    elif name == "kitchen":
        # Chef hat icon
        d.ellipse([s * 0.20, s * 0.24, s * 0.50, s * 0.56], fill=rgba)
        d.ellipse([s * 0.50, s * 0.24, s * 0.80, s * 0.56], fill=rgba)
        d.ellipse([s * 0.33, s * 0.14, s * 0.67, s * 0.48], fill=rgba)
        d.rounded_rectangle([s * 0.28, s * 0.46, s * 0.72, s * 0.80], radius=int(s * 0.05), fill=rgba)
        d.rectangle([s * 0.28, s * 0.62, s * 0.72, s * 0.66], fill=(0, 0, 0, 0))

    elif name == "tables":
        # Dining table + chairs icon
        d.rounded_rectangle([s * 0.16, s * 0.36, s * 0.84, s * 0.47], radius=int(s * 0.04), fill=rgba)
        d.rectangle([s * 0.26, s * 0.46, s * 0.33, s * 0.78], fill=rgba)
        d.rectangle([s * 0.67, s * 0.46, s * 0.74, s * 0.78], fill=rgba)
        d.rectangle([s * 0.10, s * 0.50, s * 0.17, s * 0.78], fill=rgba)
        d.rectangle([s * 0.83, s * 0.50, s * 0.90, s * 0.78], fill=rgba)
        d.rounded_rectangle([s * 0.35, s * 0.22, s * 0.65, s * 0.31], radius=int(s * 0.03), fill=rgba)

    elif name == "products":
        # Shopping bag / box icon
        d.rounded_rectangle([s * 0.20, s * 0.30, s * 0.80, s * 0.84], radius=int(s * 0.09), fill=rgba)
        d.arc([s * 0.34, s * 0.14, s * 0.66, s * 0.46], 180, 360, fill=rgba, width=lw)
        d.ellipse([s * 0.43, s * 0.52, s * 0.57, s * 0.66], fill=(0, 0, 0, 0))

    elif name == "categories" or name == "grid":
        # 2x2 rounded grid
        g = s * 0.08
        b = (s - 2 * p - g) / 2
        rad = int(s * 0.07)
        for row in range(2):
            for col in range(2):
                x0 = p + col * (b + g)
                y0 = p + row * (b + g)
                d.rounded_rectangle([x0, y0, x0 + b, y0 + b], radius=rad, fill=rgba)

    elif name == "reports":
        # Bar chart icon
        d.rounded_rectangle([s * 0.16, s * 0.52, s * 0.31, s * 0.82], radius=int(s * 0.03), fill=rgba)
        d.rounded_rectangle([s * 0.42, s * 0.34, s * 0.57, s * 0.82], radius=int(s * 0.03), fill=rgba)
        d.rounded_rectangle([s * 0.68, s * 0.18, s * 0.83, s * 0.82], radius=int(s * 0.03), fill=rgba)

    elif name == "settings":
        # Clean gear icon
        cx, cy = s / 2, s / 2
        ro = s * 0.35
        ri = s * 0.25
        teeth = 8
        pts = []
        for i in range(teeth * 2):
            ang = i * math.pi / teeth
            r = ro if i % 2 == 0 else ri
            pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
        d.polygon(pts, fill=rgba)
        rc = s * 0.12
        d.ellipse([cx - rc, cy - rc, cx + rc, cy + rc], fill=(0, 0, 0, 0))

    elif name == "backup":
        # Cloud icon
        d.ellipse([s * 0.14, s * 0.40, s * 0.46, s * 0.72], fill=rgba)
        d.ellipse([s * 0.30, s * 0.24, s * 0.68, s * 0.62], fill=rgba)
        d.ellipse([s * 0.54, s * 0.38, s * 0.86, s * 0.72], fill=rgba)
        d.rectangle([s * 0.28, s * 0.52, s * 0.72, s * 0.72], fill=rgba)

    elif name == "logout":
        # Exit arrow icon
        d.rounded_rectangle([s * 0.16, s * 0.18, s * 0.56, s * 0.82], radius=int(s * 0.07), outline=rgba, width=lw)
        d.rectangle([s * 0.40, s * 0.32, s * 0.62, s * 0.68], fill=(0, 0, 0, 0))
        d.line([(s * 0.42, s * 0.50), (s * 0.82, s * 0.50)], fill=rgba, width=lw)
        d.line([(s * 0.66, s * 0.34), (s * 0.84, s * 0.50), (s * 0.66, s * 0.66)], fill=rgba, width=lw, joint="curve")

    elif name == "search":
        # Magnifying glass
        r = s * 0.27
        cx, cy = s * 0.43, s * 0.43
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=rgba, width=lw)
        d.line([(cx + r * 0.72, cy + r * 0.72), (s * 0.83, s * 0.83)], fill=rgba, width=lw)

    elif name == "cup":
        # Chai / beverage cup icon
        d.rounded_rectangle([s * 0.20, s * 0.34, s * 0.70, s * 0.72], radius=int(s * 0.12), fill=rgba)
        d.arc([s * 0.60, s * 0.39, s * 0.84, s * 0.62], -90, 90, fill=rgba, width=lw)
        d.rounded_rectangle([s * 0.16, s * 0.75, s * 0.74, s * 0.82], radius=int(s * 0.03), fill=rgba)

    elif name == "plus":
        d.rounded_rectangle([s * 0.44, s * 0.18, s * 0.56, s * 0.82], radius=int(s * 0.04), fill=rgba)
        d.rounded_rectangle([s * 0.18, s * 0.44, s * 0.82, s * 0.56], radius=int(s * 0.04), fill=rgba)

    elif name == "trash":
        d.rounded_rectangle([s * 0.28, s * 0.30, s * 0.72, s * 0.82], radius=int(s * 0.06), outline=rgba, width=lw)
        d.line([(s * 0.20, s * 0.28), (s * 0.80, s * 0.28)], fill=rgba, width=lw)
        d.rounded_rectangle([s * 0.40, s * 0.18, s * 0.60, s * 0.28], radius=int(s * 0.03), outline=rgba, width=max(2, lw - 1))
        d.line([(s * 0.42, s * 0.42), (s * 0.42, s * 0.70)], fill=rgba, width=max(2, lw - 2))
        d.line([(s * 0.58, s * 0.42), (s * 0.58, s * 0.70)], fill=rgba, width=max(2, lw - 2))

    elif name == "check_circle":
        d.ellipse([p, p, s - p, s - p], fill=rgba)
        d.line([(s * 0.31, s * 0.51), (s * 0.45, s * 0.66), (s * 0.70, s * 0.36)], fill=(255, 255, 255, 255), width=lw, joint="curve")

    elif name == "card":
        d.rounded_rectangle([s * 0.12, s * 0.24, s * 0.88, s * 0.76], radius=int(s * 0.08), outline=rgba, width=lw)
        d.rectangle([s * 0.12, s * 0.37, s * 0.88, s * 0.47], fill=rgba)
        d.rounded_rectangle([s * 0.24, s * 0.56, s * 0.46, s * 0.64], radius=int(s * 0.02), fill=rgba)

    elif name == "calendar":
        d.rounded_rectangle([s * 0.16, s * 0.24, s * 0.84, s * 0.82], radius=int(s * 0.08), outline=rgba, width=lw)
        d.line([(s * 0.16, s * 0.42), (s * 0.84, s * 0.42)], fill=rgba, width=lw)
        d.line([(s * 0.34, s * 0.14), (s * 0.34, s * 0.30)], fill=rgba, width=lw)
        d.line([(s * 0.66, s * 0.14), (s * 0.66, s * 0.30)], fill=rgba, width=lw)

    elif name == "user":
        d.ellipse([s * 0.32, s * 0.16, s * 0.68, s * 0.52], fill=rgba)
        d.pieslice([s * 0.16, s * 0.52, s * 0.84, s * 1.10], 180, 360, fill=rgba)

    elif name == "brand":
        # Chef hat + fork/spoon emblem matching reference top-left
        d.ellipse([s * 0.22, s * 0.14, s * 0.50, s * 0.42], fill=rgba)
        d.ellipse([s * 0.50, s * 0.14, s * 0.78, s * 0.42], fill=rgba)
        d.ellipse([s * 0.34, s * 0.06, s * 0.66, s * 0.36], fill=rgba)
        d.rounded_rectangle([s * 0.30, s * 0.34, s * 0.70, s * 0.52], radius=int(s * 0.05), fill=rgba)
        # Spoon & fork handles below
        d.rounded_rectangle([s * 0.30, s * 0.58, s * 0.37, s * 0.90], radius=int(s * 0.03), fill=rgba)
        d.rounded_rectangle([s * 0.63, s * 0.58, s * 0.70, s * 0.90], radius=int(s * 0.03), fill=rgba)
        d.ellipse([s * 0.59, s * 0.56, s * 0.74, s * 0.73], fill=rgba)
        d.rounded_rectangle([s * 0.26, s * 0.56, s * 0.41, s * 0.67], radius=int(s * 0.02), fill=rgba)

    elif name == "cash":
        d.rounded_rectangle([s * 0.12, s * 0.26, s * 0.88, s * 0.74], radius=int(s * 0.07), outline=rgba, width=lw)
        d.ellipse([s * 0.38, s * 0.38, s * 0.62, s * 0.62], fill=rgba)

    elif name == "clock":
        d.ellipse([p, p, s - p, s - p], outline=rgba, width=lw)
        d.line([(s * 0.5, s * 0.5), (s * 0.5, s * 0.30)], fill=rgba, width=lw)
        d.line([(s * 0.5, s * 0.5), (s * 0.66, s * 0.58)], fill=rgba, width=lw)

    elif name == "discount":
        d.ellipse([s * 0.22, s * 0.22, s * 0.40, s * 0.40], outline=rgba, width=lw)
        d.ellipse([s * 0.60, s * 0.60, s * 0.78, s * 0.78], outline=rgba, width=lw)
        d.line([(s * 0.74, s * 0.26), (s * 0.26, s * 0.74)], fill=rgba, width=lw)

    elif name == "key":
        d.rounded_rectangle([s * 0.12, s * 0.22, s * 0.88, s * 0.78], radius=int(s * 0.10), outline=rgba, width=lw)
        for fx in (0.30, 0.48, 0.66):
            d.rounded_rectangle([s * fx, s * 0.38, s * (fx + 0.09), s * 0.49], radius=int(s * 0.02), fill=rgba)
        d.rounded_rectangle([s * 0.28, s * 0.58, s * 0.72, s * 0.67], radius=int(s * 0.02), fill=rgba)

    else:
        # Fallback dot
        d.ellipse([s * 0.25, s * 0.25, s * 0.75, s * 0.75], fill=rgba)

    photo = _finalize(img, size)
    _CACHE[key] = photo
    return photo


def get_avatar_badge(bg_color: str = "#D7E1EE", fg_color: str = "#475569", size: int = 40) -> Optional[object]:
    """Return a crisp circular user avatar badge."""
    if not HAS_PIL:
        return None
    key = ("avatar", bg_color, fg_color, size)
    if key in _CACHE:
        return _CACHE[key]

    img, d, s, _sc = _ss_canvas(size, scale=4)
    d.ellipse([0, 0, s - 1, s - 1], fill=_hex_to_rgba(bg_color))
    # Clip user silhouette inside circle
    sil = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sil)
    fg = _hex_to_rgba(fg_color)
    sd.ellipse([s * 0.31, s * 0.20, s * 0.69, s * 0.56], fill=fg)
    sd.ellipse([s * 0.13, s * 0.60, s * 0.87, s * 1.15], fill=fg)

    mask = Image.new("L", (s, s), 0)
    md = ImageDraw.Draw(mask)
    md.ellipse([2, 2, s - 3, s - 3], fill=255)
    img.paste(sil, (0, 0), mask)
    d.ellipse([2, 2, s - 3, s - 3], outline=(255, 255, 255, 210), width=max(3, s // 24))

    photo = _finalize(img, size)
    _CACHE[key] = photo
    return photo


def get_circle_icon_badge(icon_name: str, bg_color: str, fg_color: str, size: int = 58) -> Optional[object]:
    """Return a circular colored badge containing a centered icon (e.g., empty cart state)."""
    if not HAS_PIL:
        return None
    key = ("circle_badge", icon_name, bg_color, fg_color, size)
    if key in _CACHE:
        return _CACHE[key]

    img, d, s, _sc = _ss_canvas(size, scale=4)
    d.ellipse([0, 0, s - 1, s - 1], fill=_hex_to_rgba(bg_color))
    inner_sz = int(size * 0.52)
    # Re-render icon directly onto high-res canvas
    rgba = _hex_to_rgba(fg_color)
    lw = max(3, int(s * 0.045))
    if icon_name == "cart_outline":
        ox, oy = s * 0.22, s * 0.25
        bw, bh = s * 0.56, s * 0.50
        d.line([(ox, oy + bh * 0.06), (ox + bw * 0.18, oy + bh * 0.06), (ox + bw * 0.32, oy + bh * 0.68), (ox + bw * 0.90, oy + bh * 0.68)], fill=rgba, width=lw, joint="curve")
        d.line([(ox + bw * 0.21, oy + bh * 0.22), (ox + bw * 0.98, oy + bh * 0.22), (ox + bw * 0.89, oy + bh * 0.58), (ox + bw * 0.30, oy + bh * 0.58)], fill=rgba, width=lw, joint="curve")
        r = s * 0.045
        d.ellipse([ox + bw * 0.39 - r, oy + bh * 0.86 - r, ox + bw * 0.39 + r, oy + bh * 0.86 + r], fill=rgba)
        d.ellipse([ox + bw * 0.80 - r, oy + bh * 0.86 - r, ox + bw * 0.80 + r, oy + bh * 0.86 + r], fill=rgba)
    elif icon_name == "pos":
        d.rounded_rectangle([s * 0.22, s * 0.22, s * 0.78, s * 0.78], radius=int(s * 0.14), fill=rgba)
    else:
        _ = inner_sz
        d.ellipse([s * 0.35, s * 0.35, s * 0.65, s * 0.65], fill=rgba)

    photo = _finalize(img, size)
    _CACHE[key] = photo
    return photo


def get_header_gradient(width: int = 1600, height: int = 62) -> Optional[object]:
    """Generate a sleek navy-to-royal-blue wavy top header banner matching the reference image."""
    if not HAS_PIL:
        return None
    w = max(800, min(2560, int(width)))
    key = ("header_grad", w, height)
    if key in _CACHE:
        return _CACHE[key]

    img = Image.new("RGBA", (w, height), _hex_to_rgba("#0A1D3E"))
    d = ImageDraw.Draw(img)

    # Smooth horizontal gradient base
    for x in range(w):
        t = x / max(1, w - 1)
        # Subtle glow near center-right
        glow = math.exp(-((t - 0.32) ** 2) / 0.08) * 0.45 + math.exp(-((t - 0.88) ** 2) / 0.05) * 0.35
        r = int(min(255, 10 + 18 * glow + 8 * t))
        g = int(min(255, 29 + 52 * glow + 16 * t))
        b = int(min(255, 62 + 95 * glow + 32 * t))
        d.line([(x, 0), (x, height)], fill=(r, g, b, 255))

    # Subtle translucent ribbon waves
    overlay = Image.new("RGBA", (w, height), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    od.ellipse([-120, -40, int(w * 0.38), height + 65], fill=(24, 78, 168, 42))
    od.ellipse([int(w * 0.58), -60, int(w * 1.08), height + 50], fill=(32, 96, 198, 38))
    overlay = overlay.filter(ImageFilter.GaussianBlur(radius=14))
    img = Image.alpha_composite(img, overlay)

    photo = ImageTk.PhotoImage(img)
    _CACHE[key] = photo
    return photo


def get_product_thumbnail(
    product_name: str,
    category_name: str = "",
    image_path: str = "",
    size: int = 58,
) -> Optional[object]:
    """Return a circular product thumbnail from uploaded image or attractive food badge."""
    if not HAS_PIL:
        return None
    cache_key = ("prod_thumb", product_name, category_name, image_path, size)
    if cache_key in _CACHE:
        return _CACHE[cache_key]

    # Try real product image first
    if image_path:
        p = Path(image_path)
        if p.exists() and p.is_file():
            try:
                raw = Image.open(p).convert("RGBA")
                fitted = ImageOps.fit(raw, (size * 2, size * 2), Image.LANCZOS)
                mask = Image.new("L", (size * 2, size * 2), 0)
                ImageDraw.Draw(mask).ellipse([2, 2, size * 2 - 3, size * 2 - 3], fill=255)
                out = Image.new("RGBA", (size * 2, size * 2), (0, 0, 0, 0))
                out.paste(fitted, (0, 0), mask)
                ImageDraw.Draw(out).ellipse([2, 2, size * 2 - 3, size * 2 - 3], outline=(226, 232, 240, 255), width=3)
                photo = _finalize(out, size)
                _CACHE[cache_key] = photo
                return photo
            except Exception:
                pass

    # Procedural appetizing circular food illustration based on product name
    img, d, s, _sc = _ss_canvas(size, scale=4)
    nm = (product_name or "").lower()
    cat = (category_name or "").lower()

    # Warm plate rim / subtle backdrop
    bg_palette = (241, 245, 251, 255)
    rim_color = (222, 230, 242, 255)

    if any(k in nm for k in ("water", "mineral")):
        bg_palette = (224, 242, 254, 255)
        rim_color = (186, 230, 253, 255)
    elif any(k in nm for k in ("green tea", "kahwa")):
        bg_palette = (220, 252, 231, 255)
        rim_color = (187, 247, 208, 255)
    elif any(k in nm for k in ("juice", "orange", "mango")):
        bg_palette = (255, 237, 213, 255)
        rim_color = (254, 215, 170, 255)
    elif any(k in nm for k in ("chai", "tea", "doodh", "coffee")):
        bg_palette = (245, 235, 224, 255)
        rim_color = (226, 208, 190, 255)
    elif any(k in nm for k in ("lassi", "yogurt", "raita", "dahi")):
        bg_palette = (236, 245, 241, 255)
        rim_color = (209, 230, 220, 255)
    elif any(k in nm for k in ("egg", "omelette")):
        bg_palette = (254, 249, 195, 255)
        rim_color = (253, 230, 138, 255)
    elif any(k in nm for k in ("nihari", "paya", "chana", "pickle", "achaar")):
        bg_palette = (254, 226, 210, 255)
        rim_color = (251, 196, 170, 255)
    elif "paratha" in nm or "halwa" in nm or "puri" in nm:
        bg_palette = (254, 243, 218, 255)
        rim_color = (246, 215, 152, 255)

    d.ellipse([2, 2, s - 3, s - 3], fill=bg_palette, outline=rim_color, width=6)

    if any(k in nm for k in ("water", "mineral")):
        # Water bottle
        d.rounded_rectangle([s * 0.41, s * 0.16, s * 0.59, s * 0.25], radius=int(s * 0.03), fill=(14, 116, 144, 255))
        d.rounded_rectangle([s * 0.35, s * 0.25, s * 0.65, s * 0.82], radius=int(s * 0.09), fill=(125, 211, 252, 255), outline=(2, 132, 199, 255), width=4)
        d.rectangle([s * 0.36, s * 0.46, s * 0.64, s * 0.60], fill=(2, 132, 199, 255))

    elif "juice" in nm:
        # Orange juice glass
        d.polygon([(s * 0.31, s * 0.24), (s * 0.69, s * 0.24), (s * 0.63, s * 0.80), (s * 0.37, s * 0.80)], fill=(251, 146, 60, 255), outline=(234, 88, 12, 255), width=4)
        d.ellipse([s * 0.31, s * 0.20, s * 0.69, s * 0.30], fill=(253, 186, 116, 255))
        d.line([(s * 0.56, s * 0.12), (s * 0.48, s * 0.40)], fill=(22, 163, 74, 255), width=6)

    elif any(k in nm for k in ("chai", "doodh", "tea")):
        # Cup with handle & tea surface
        is_green = "green" in nm
        tea_col = (132, 196, 82, 255) if is_green else (168, 108, 62, 255)
        cup_col = (255, 255, 255, 255)
        d.ellipse([s * 0.18, s * 0.66, s * 0.78, s * 0.81], fill=(203, 213, 225, 255))
        d.arc([s * 0.60, s * 0.36, s * 0.82, s * 0.60], -90, 90, fill=cup_col, width=10)
        d.rounded_rectangle([s * 0.23, s * 0.30, s * 0.71, s * 0.72], radius=int(s * 0.12), fill=cup_col, outline=(203, 213, 225, 255), width=4)
        d.ellipse([s * 0.26, s * 0.27, s * 0.68, s * 0.40], fill=tea_col)

    elif any(k in nm for k in ("lassi",)):
        # Tall lassi glass
        d.polygon([(s * 0.30, s * 0.22), (s * 0.70, s * 0.22), (s * 0.64, s * 0.80), (s * 0.36, s * 0.80)], fill=(255, 255, 255, 255), outline=(180, 198, 214, 255), width=4)
        d.ellipse([s * 0.30, s * 0.18, s * 0.70, s * 0.28], fill=(241, 245, 249, 255))
        d.ellipse([s * 0.44, s * 0.21, s * 0.56, s * 0.26], fill=(134, 239, 172, 255))

    elif any(k in nm for k in ("boiled egg", "extra egg")):
        # Sliced boiled egg
        d.ellipse([s * 0.18, s * 0.28, s * 0.66, s * 0.74], fill=(255, 255, 255, 255), outline=(226, 232, 240, 255), width=4)
        d.ellipse([s * 0.29, s * 0.39, s * 0.55, s * 0.63], fill=(250, 204, 21, 255))
        d.ellipse([s * 0.44, s * 0.34, s * 0.84, s * 0.72], fill=(255, 255, 255, 255), outline=(226, 232, 240, 255), width=4)
        d.ellipse([s * 0.54, s * 0.43, s * 0.75, s * 0.63], fill=(245, 158, 11, 255))

    elif "fried egg" in nm:
        # Sunny side up fried egg
        d.ellipse([s * 0.18, s * 0.24, s * 0.82, s * 0.78], fill=(255, 255, 255, 255), outline=(218, 224, 232, 255), width=4)
        d.ellipse([s * 0.34, s * 0.35, s * 0.66, s * 0.67], fill=(251, 191, 36, 255))
        d.ellipse([s * 0.41, s * 0.40, s * 0.50, s * 0.49], fill=(254, 240, 138, 255))

    elif "omelette" in nm:
        # Golden folded omelette
        d.pieslice([s * 0.16, s * 0.24, s * 0.84, s * 0.84], 180, 360, fill=(245, 190, 55, 255), outline=(180, 120, 22, 255), width=4)
        for fx, fy, col in [(0.34, 0.44, (22, 163, 74, 255)), (0.50, 0.40, (220, 38, 38, 255)), (0.62, 0.47, (22, 163, 74, 255)), (0.42, 0.50, (234, 88, 12, 255))]:
            d.ellipse([s * fx, s * fy, s * (fx + 0.06), s * (fy + 0.06)], fill=col)

    elif any(k in nm for k in ("raita", "yogurt", "dahi")):
        # White yogurt bowl with mint garnish
        d.ellipse([s * 0.16, s * 0.24, s * 0.84, s * 0.78], fill=(100, 116, 139, 255))
        d.ellipse([s * 0.22, s * 0.28, s * 0.78, s * 0.72], fill=(255, 255, 255, 255))
        if "raita" in nm:
            for fx, fy in [(0.38, 0.44), (0.52, 0.40), (0.46, 0.54), (0.60, 0.50)]:
                d.ellipse([s * fx, s * fy, s * (fx + 0.05), s * (fy + 0.05)], fill=(34, 197, 94, 255))

    elif any(k in nm for k in ("nihari", "paya", "chana", "pickle")):
        # Rich curry bowl
        bowl_fill = (180, 62, 22, 255) if "nihari" in nm else (202, 100, 30, 255)
        if "chana" in nm:
            bowl_fill = (194, 116, 36, 255)
        if "pickle" in nm:
            bowl_fill = (210, 82, 28, 255)
        d.ellipse([s * 0.14, s * 0.22, s * 0.86, s * 0.80], fill=(124, 65, 38, 255))
        d.ellipse([s * 0.21, s * 0.28, s * 0.79, s * 0.72], fill=bowl_fill)
        for fx, fy, rad, col in [
            (0.36, 0.42, 0.07, (146, 52, 18, 255)),
            (0.55, 0.40, 0.08, (234, 179, 8, 255) if "chana" in nm else (160, 44, 16, 255)),
            (0.45, 0.54, 0.07, (34, 197, 94, 255)),
            (0.60, 0.54, 0.05, (254, 240, 138, 255)),
        ]:
            d.ellipse([s * (fx - rad), s * (fy - rad), s * (fx + rad), s * (fy + rad)], fill=col)

    elif "paratha" in nm or "puri" in nm or "halwa" in nm:
        # Crispy golden flatbread / paratha
        d.ellipse([s * 0.14, s * 0.20, s * 0.86, s * 0.80], fill=(217, 149, 64, 255), outline=(146, 86, 28, 255), width=5)
        d.ellipse([s * 0.24, s * 0.29, s * 0.76, s * 0.71], fill=(238, 184, 96, 255))
        # Toasted golden spots
        spots = [(0.36, 0.40), (0.58, 0.36), (0.48, 0.56), (0.62, 0.58), (0.34, 0.58)]
        for fx, fy in spots:
            d.ellipse([s * fx, s * fy, s * (fx + 0.08), s * (fy + 0.06)], fill=(180, 108, 38, 255))
        if "anda" in nm:
            d.ellipse([s * 0.38, s * 0.38, s * 0.62, s * 0.62], fill=(255, 255, 255, 255))
            d.ellipse([s * 0.43, s * 0.43, s * 0.57, s * 0.57], fill=(250, 204, 21, 255))
    else:
        # Clean stylized monogram circle fallback
        initials = "".join(w[0] for w in (product_name or "NP").split()[:2]).upper()
        accent = (13, 110, 253, 255) if "bev" in cat or "tea" in cat else (217, 119, 6, 255)
        d.ellipse([s * 0.16, s * 0.16, s * 0.84, s * 0.84], fill=accent)
        try:
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", int(s * 0.30))
        except Exception:
            font = ImageFont.load_default()
        bbox = d.textbbox((0, 0), initials, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        d.text(((s - tw) / 2, (s - th) / 2 - bbox[1]), initials, fill=(255, 255, 255, 255), font=font)

    photo = _finalize(img, size)
    _CACHE[cache_key] = photo
    return photo
