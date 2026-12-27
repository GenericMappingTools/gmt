#!/usr/bin/python3
"""
gmt_persian.py — Publication-quality Persian/RTL/BiDi vector text & legend engine for GMT 6.

Uses Pango + HarfBuzz + Cairo (system Python3 GI bindings) to shape Unicode Persian text
(RTL, contextual joining, ZWNJ نیم‌فاصله, Persian numerals, mixed Persian+English/math),
convert every glyph into crisp infinite-resolution vector Bézier curves (EPS), and
optionally place it directly onto an active GMT 6 modern-mode map via `gmt image`.

Why vector-outlined EPS?
  GMT's PostScript engine (postscriptlight) uses 8-bit PostScript encodings and cannot
  perform OpenType GSUB/GPOS contextual shaping or Unicode BiDi layout for Persian.
  By rendering Pango/HarfBuzz layouts to vector paths via Cairo PSSurface (EPS), every
  character is preserved as exact resolution-independent vector curves in PDF/EPS/PNG
  outputs — with zero missing-font errors in Ghostscript, Illustrator, or Inkscape.

Examples:
  # 1) Render a standalone vector EPS title
  ./gmt_persian.py render "نقشه سرعت تغییر شکل سطح زمین (Sentinel-1)" \
      --font "Vazirmatn Bold 13" --color "#0f172a" -o title.eps

  # 2) Place directly on an active GMT 6 modern-mode figure at geographic coordinates
  ./gmt_persian.py place "گسل شمال تبریز" --lon 46.30 --lat 38.18 \
      --font "Vazirmatn Medium 9" --color "#7f1d1d" --halo-color white --halo-width 2.0 \
      --gmt /raid2-gpu2/maref/Software/gmt-6.8/bin/gmt

  # 3) Place a Persian title anchored above the map frame
  ./gmt_persian.py place "نقشه توپوگرافی و لرزه‌خیزی فلات ایران" \
      --anchor TC --justify BC --offset 0c/0.35c \
      --font "Vazirmatn Bold 13" --color "#0f172a" \
      --gmt /raid2-gpu2/maref/Software/gmt-6.8/bin/gmt
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Optional, Tuple

import cairo
import gi

gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Pango, PangoCairo  # noqa: E402

PT_PER_CM = 72.0 / 2.54

PERSIAN_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")

NAMED_COLORS = {
    "black": (0.0, 0.0, 0.0, 1.0),
    "white": (1.0, 1.0, 1.0, 1.0),
    "red": (0.86, 0.15, 0.15, 1.0),
    "blue": (0.11, 0.31, 0.85, 1.0),
    "navy": (0.06, 0.15, 0.36, 1.0),
    "green": (0.08, 0.50, 0.24, 1.0),
    "gray": (0.39, 0.45, 0.55, 1.0),
    "slate": (0.06, 0.09, 0.16, 1.0),
    "transparent": (0.0, 0.0, 0.0, 0.0),
    "none": (0.0, 0.0, 0.0, 0.0),
}


def parse_color(spec: Optional[str]) -> Optional[Tuple[float, float, float, float]]:
    """Parse hex (#RRGGBB or #RRGGBBAA), rgb/rgba (r,g,b[,a]), or named color."""
    if spec is None:
        return None
    s = spec.strip().lower()
    if not s or s in ("none", "transparent"):
        return None
    if s in NAMED_COLORS:
        return NAMED_COLORS[s]
    if s.startswith("#"):
        h = s[1:]
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        if len(h) == 6:
            return (
                int(h[0:2], 16) / 255.0,
                int(h[2:4], 16) / 255.0,
                int(h[4:6], 16) / 255.0,
                1.0,
            )
        if len(h) == 8:
            return (
                int(h[0:2], 16) / 255.0,
                int(h[2:4], 16) / 255.0,
                int(h[4:6], 16) / 255.0,
                int(h[6:8], 16) / 255.0,
            )
    parts = [p.strip() for p in s.replace("/", ",").split(",") if p.strip()]
    if len(parts) in (3, 4):
        vals = [float(x) for x in parts]
        rgb = [v / 255.0 if v > 1.0 else v for v in vals[:3]]
        a = vals[3] if len(vals) == 4 else 1.0
        if a > 1.0:
            a /= 255.0
        return (rgb[0], rgb[1], rgb[2], a)
    raise ValueError(f"Unsupported color specification: {spec!r}")


def to_persian_digits(text: str, keep_latin_tokens: bool = True) -> str:
    """Convert ASCII digits to Persian digits (۰-۹), optionally preserving digits inside Latin words (e.g., Sentinel-1)."""
    if not keep_latin_tokens:
        return text.translate(PERSIAN_DIGITS)
    # Replace digits not immediately attached to ASCII letters/hyphens like Sentinel-1, GMT6, M6.5
    return re.sub(
        r"(?<![A-Za-z\-_])(\d+(?:[.,]\d+)?)(?![A-Za-z])",
        lambda m: m.group(1).translate(PERSIAN_DIGITS).replace(".", "٫"),
        text,
    )


def rounded_rect(ctx: cairo.Context, x: float, y: float, w: float, h: float, r: float) -> None:
    r = max(0.0, min(r, w / 2.0, h / 2.0))
    if r == 0.0:
        ctx.rectangle(x, y, w, h)
        return
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2.0, 0.0)
    ctx.arc(x + w - r, y + h - r, r, 0.0, math.pi / 2.0)
    ctx.arc(x + r, y + h - r, r, math.pi / 2.0, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 3.0 * math.pi / 2.0)
    ctx.close_path()


def _configure_layout(
    ctx: cairo.Context,
    text: str,
    font: str,
    align: str = "right",
    max_width_pt: Optional[float] = None,
    line_spacing: float = 1.25,
    rtl: bool = True,
    markup: bool = False,
) -> Pango.Layout:
    layout = PangoCairo.create_layout(ctx)
    pctx = layout.get_context()
    pctx.set_base_dir(Pango.Direction.RTL if rtl else Pango.Direction.LTR)
    layout.set_auto_dir(False)

    desc = Pango.FontDescription.from_string(font)
    layout.set_font_description(desc)

    align_map = {
        "right": Pango.Alignment.RIGHT,
        "center": Pango.Alignment.CENTER,
        "left": Pango.Alignment.LEFT,
    }
    layout.set_alignment(align_map.get(align.lower(), Pango.Alignment.RIGHT))
    layout.set_line_spacing(line_spacing)

    if max_width_pt is not None and max_width_pt > 0:
        layout.set_width(int(round(max_width_pt * Pango.SCALE)))
        layout.set_wrap(Pango.WrapMode.WORD_CHAR)

    # Prepend RLE/RLM for reliable RTL base direction in mixed Persian/English strings
    prepared = text
    if rtl and not markup:
        prepared = "\u202b" + text + "\u202c"

    if markup:
        layout.set_markup(prepared, -1)
    else:
        layout.set_text(prepared, -1)
    return layout


def render_text_eps(
    text: str,
    output_eps: str | Path,
    font: str = "Vazirmatn Bold 12",
    color: str = "#0f172a",
    bg: Optional[str] = None,
    border: Optional[str] = None,
    border_width: float = 0.75,
    halo_color: Optional[str] = None,
    halo_width: float = 2.0,
    pad_x: float = 4.0,
    pad_y: float = 3.0,
    radius: float = 3.0,
    align: str = "right",
    max_width_cm: Optional[float] = None,
    angle: float = 0.0,
    farsi_digits: bool = False,
    rtl: bool = True,
    markup: bool = False,
    output_png: Optional[str | Path] = None,
    png_dpi: int = 300,
) -> Tuple[float, float]:
    """
    Render shaped Persian/BiDi text to a vector-outlined EPS file.
    Returns (width_cm, height_cm).
    """
    if farsi_digits:
        text = to_persian_digits(text)

    max_width_pt = max_width_cm * PT_PER_CM if max_width_cm else None

    # 1) Measure exact ink + logical extents on a scratch surface
    scratch = cairo.RecordingSurface(cairo.CONTENT_COLOR_ALPHA, None)
    sctx = cairo.Context(scratch)
    layout = _configure_layout(sctx, text, font, align, max_width_pt, rtl=rtl, markup=markup)
    ink, logical = layout.get_extents()

    ink_x = ink.x / Pango.SCALE
    ink_y = ink.y / Pango.SCALE
    ink_w = ink.width / Pango.SCALE
    ink_h = ink.height / Pango.SCALE
    log_w = logical.width / Pango.SCALE
    log_h = logical.height / Pango.SCALE

    # Use union of ink and logical boxes so ascenders/descenders/dots never clip
    min_x = min(0.0, ink_x)
    min_y = min(0.0, ink_y)
    max_x = max(log_w, ink_x + ink_w)
    max_y = max(log_h, ink_y + ink_h)

    extra = max(halo_width, border_width) + 1.5
    box_w = (max_x - min_x) + 2.0 * (pad_x + extra)
    box_h = (max_y - min_y) + 2.0 * (pad_y + extra)

    rad = math.radians(-angle)
    cos_a = abs(math.cos(rad))
    sin_a = abs(math.sin(rad))
    canvas_w = max(2.0, box_w * cos_a + box_h * sin_a)
    canvas_h = max(2.0, box_w * sin_a + box_h * cos_a)

    fg_rgba = parse_color(color) or (0.0, 0.0, 0.0, 1.0)
    bg_rgba = parse_color(bg)
    bd_rgba = parse_color(border)
    hl_rgba = parse_color(halo_color)

    def draw(ctx: cairo.Context) -> None:
        ctx.save()
        ctx.translate(canvas_w / 2.0, canvas_h / 2.0)
        if angle != 0.0:
            ctx.rotate(rad)
        ctx.translate(-box_w / 2.0, -box_h / 2.0)

        # Optional background + border box
        if bg_rgba or bd_rgba:
            bx = extra / 2.0
            by = extra / 2.0
            bw = box_w - extra
            bh = box_h - extra
            rounded_rect(ctx, bx, by, bw, bh, radius)
            if bg_rgba:
                ctx.set_source_rgba(*bg_rgba)
                ctx.fill_preserve()
            if bd_rgba:
                ctx.set_source_rgba(*bd_rgba)
                ctx.set_line_width(border_width)
                ctx.stroke()
            else:
                ctx.new_path()

        # Render vector text path
        ctx.translate(pad_x + extra - min_x, pad_y + extra - min_y)
        lay = _configure_layout(ctx, text, font, align, max_width_pt, rtl=rtl, markup=markup)
        PangoCairo.layout_path(ctx, lay)

        if hl_rgba and halo_width > 0:
            ctx.set_source_rgba(*hl_rgba)
            ctx.set_line_width(halo_width)
            ctx.set_line_join(cairo.LINE_JOIN_ROUND)
            ctx.stroke_preserve()

        ctx.set_source_rgba(*fg_rgba)
        ctx.fill()
        ctx.restore()

    out_eps = Path(output_eps)
    out_eps.parent.mkdir(parents=True, exist_ok=True)
    ps_surf = cairo.PSSurface(str(out_eps), canvas_w, canvas_h)
    ps_surf.set_eps(True)
    ps_ctx = cairo.Context(ps_surf)
    draw(ps_ctx)
    ps_surf.show_page()
    ps_surf.finish()

    if output_png:
        scale = png_dpi / 72.0
        img_w = max(1, int(math.ceil(canvas_w * scale)))
        img_h = max(1, int(math.ceil(canvas_h * scale)))
        img_surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, img_w, img_h)
        img_ctx = cairo.Context(img_surf)
        img_ctx.scale(scale, scale)
        draw(img_ctx)
        Path(output_png).parent.mkdir(parents=True, exist_ok=True)
        img_surf.write_to_png(str(output_png))

    return (canvas_w / PT_PER_CM, canvas_h / PT_PER_CM)


def render_legend_eps(
    items: list[dict],
    output_eps: str | Path,
    title: Optional[str] = None,
    font: str = "Estedad Regular 9",
    title_font: str = "Vazirmatn Bold 10",
    bg: str = "#fffffff0",
    border: str = "#334155",
    border_width: float = 0.75,
    pad: float = 8.0,
    row_gap: float = 5.0,
    swatch_w: float = 20.0,
    radius: float = 4.0,
    farsi_digits: bool = False,
) -> Tuple[float, float]:
    """
    Render a clean RTL Persian map legend box as pure vector EPS.
    Each item dict supports:
      {"label": "گسل فعال", "type": "line"|"dashed"|"circle"|"triangle"|"square"|"box",
       "color": "#dc2626", "stroke": "#111827", "width": 1.6}
    """
    scratch = cairo.RecordingSurface(cairo.CONTENT_COLOR_ALPHA, None)
    sctx = cairo.Context(scratch)

    title_layout = None
    title_h = 0.0
    max_label_w = 0.0

    if title:
        t_str = to_persian_digits(title) if farsi_digits else title
        title_layout = _configure_layout(sctx, t_str, title_font, align="right", rtl=True)
        _, t_log = title_layout.get_extents()
        max_label_w = max(max_label_w, t_log.width / Pango.SCALE)
        title_h = t_log.height / Pango.SCALE + 6.0

    row_metrics = []
    for it in items:
        lbl = to_persian_digits(it["label"]) if farsi_digits else it["label"]
        lay = _configure_layout(sctx, lbl, font, align="right", rtl=True)
        _, log = lay.get_extents()
        lw = log.width / Pango.SCALE
        lh = max(12.0, log.height / Pango.SCALE)
        max_label_w = max(max_label_w, lw)
        row_metrics.append((it, lbl, lw, lh))

    gap_swatch = 8.0
    box_w = pad * 2.0 + swatch_w + gap_swatch + max_label_w + 4.0
    box_h = pad * 2.0 + title_h + sum(m[3] for m in row_metrics) + row_gap * max(0, len(row_metrics) - 1) + 2.0

    out_eps = Path(output_eps)
    out_eps.parent.mkdir(parents=True, exist_ok=True)
    ps_surf = cairo.PSSurface(str(out_eps), box_w, box_h)
    ps_surf.set_eps(True)
    ctx = cairo.Context(ps_surf)

    bg_rgba = parse_color(bg)
    bd_rgba = parse_color(border)
    rounded_rect(ctx, 1.0, 1.0, box_w - 2.0, box_h - 2.0, radius)
    if bg_rgba:
        ctx.set_source_rgba(*bg_rgba)
        ctx.fill_preserve()
    if bd_rgba:
        ctx.set_source_rgba(*bd_rgba)
        ctx.set_line_width(border_width)
        ctx.stroke()
    else:
        ctx.new_path()

    y = pad
    if title:
        t_str = to_persian_digits(title) if farsi_digits else title
        t_lay = _configure_layout(ctx, t_str, title_font, align="right", rtl=True)
        _, t_log = t_lay.get_extents()
        tw = t_log.width / Pango.SCALE
        ctx.save()
        ctx.translate(box_w - pad - tw, y)
        PangoCairo.layout_path(ctx, t_lay)
        ctx.set_source_rgba(0.06, 0.09, 0.16, 1.0)
        ctx.fill()
        ctx.restore()
        y += t_log.height / Pango.SCALE + 2.0
        # Subtle divider under title
        ctx.set_source_rgba(0.58, 0.64, 0.72, 0.55)
        ctx.set_line_width(0.5)
        ctx.move_to(pad, y)
        ctx.line_to(box_w - pad, y)
        ctx.stroke()
        y += 4.0

    # RTL layout: swatch on right, label to its left (reads naturally right-to-left)
    swatch_x_right = box_w - pad
    swatch_x_left = swatch_x_right - swatch_w

    for it, lbl, lw, lh in row_metrics:
        cy = y + lh / 2.0
        kind = it.get("type", "line")
        col = parse_color(it.get("color", "#dc2626")) or (0.86, 0.15, 0.15, 1.0)
        stk = parse_color(it.get("stroke", "#0f172a"))
        sw = float(it.get("width", 1.8))

        ctx.save()
        if kind in ("line", "dashed"):
            ctx.set_source_rgba(*col)
            ctx.set_line_width(sw)
            if kind == "dashed":
                ctx.set_dash([4.0, 2.5])
            ctx.move_to(swatch_x_left, cy)
            ctx.line_to(swatch_x_right, cy)
            ctx.stroke()
        elif kind == "circle":
            cx = (swatch_x_left + swatch_x_right) / 2.0
            r = float(it.get("size", 3.6))
            ctx.arc(cx, cy, r, 0, 2 * math.pi)
            ctx.set_source_rgba(*col)
            ctx.fill_preserve()
            if stk:
                ctx.set_source_rgba(*stk)
                ctx.set_line_width(0.7)
                ctx.stroke()
            else:
                ctx.new_path()
        elif kind == "triangle":
            cx = (swatch_x_left + swatch_x_right) / 2.0
            r = float(it.get("size", 4.5))
            ctx.move_to(cx, cy - r)
            ctx.line_to(cx + r, cy + r * 0.8)
            ctx.line_to(cx - r, cy + r * 0.8)
            ctx.close_path()
            ctx.set_source_rgba(*col)
            ctx.fill_preserve()
            if stk:
                ctx.set_source_rgba(*stk)
                ctx.set_line_width(0.7)
                ctx.stroke()
            else:
                ctx.new_path()
        elif kind in ("square", "box"):
            cx = (swatch_x_left + swatch_x_right) / 2.0
            bw = swatch_w * 0.65 if kind == "box" else 7.0
            bh = 7.0
            ctx.rectangle(cx - bw / 2.0, cy - bh / 2.0, bw, bh)
            ctx.set_source_rgba(*col)
            ctx.fill_preserve()
            if stk:
                ctx.set_source_rgba(*stk)
                ctx.set_line_width(0.7)
                ctx.stroke()
            else:
                ctx.new_path()
        ctx.restore()

        lay = _configure_layout(ctx, lbl, font, align="right", rtl=True)
        ctx.save()
        ctx.translate(swatch_x_left - gap_swatch - lw, y)
        PangoCairo.layout_path(ctx, lay)
        ctx.set_source_rgba(0.06, 0.09, 0.16, 1.0)
        ctx.fill()
        ctx.restore()

        y += lh + row_gap

    ps_surf.show_page()
    ps_surf.finish()
    return (box_w / PT_PER_CM, box_h / PT_PER_CM)


def place_eps_in_gmt(
    eps_path: str | Path,
    width_cm: float,
    gmt_bin: str = "gmt",
    lon: Optional[float] = None,
    lat: Optional[float] = None,
    anchor: Optional[str] = None,
    outside: bool = False,
    paper_xy: Optional[str] = None,
    justify: str = "MC",
    offset: Optional[str] = None,
) -> None:
    """Place a rendered EPS onto the active GMT 6 modern-mode session using `gmt image`."""
    if lon is not None and lat is not None:
        d_arg = f"-Dg{lon}/{lat}+j{justify}+w{width_cm:.4f}c"
    elif anchor:
        code = "J" if outside else "j"
        d_arg = f"-D{code}{anchor}+j{justify}+w{width_cm:.4f}c"
    elif paper_xy:
        d_arg = f"-Dx{paper_xy}+j{justify}+w{width_cm:.4f}c"
    else:
        raise ValueError("Provide either (--lon & --lat), --anchor (e.g. TL/TC/BR), or --paper-xy (e.g. 5c/10c)")

    if offset:
        d_arg += f"+o{offset}"

    cmd = [gmt_bin, "image", str(eps_path), d_arg]
    env = os.environ.copy()
    # Attach to the calling shell's GMT 6 modern-mode session (keyed by parent PID unless overridden)
    env.setdefault("GMT_SESSION_NAME", str(os.getppid()))
    subprocess.run(cmd, check=True, env=env)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Render shaped Persian/RTL vector text & legends for GMT 6."
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    def add_style_args(p: argparse.ArgumentParser) -> None:
        p.add_argument("--font", default="Vazirmatn Bold 12", help='Pango font spec, e.g. "Vazirmatn Bold 12"')
        p.add_argument("--color", default="#0f172a", help="Text color (hex, r,g,b, or name)")
        p.add_argument("--bg", default=None, help="Background box fill color (e.g. #ffffffdd)")
        p.add_argument("--border", default=None, help="Background box border color")
        p.add_argument("--border-width", type=float, default=0.75, help="Box border width in pt")
        p.add_argument("--halo-color", default=None, help="Text halo/stroke color (e.g. white)")
        p.add_argument("--halo-width", type=float, default=2.0, help="Text halo width in pt")
        p.add_argument("--pad-x", type=float, default=4.0, help="Horizontal padding in pt")
        p.add_argument("--pad-y", type=float, default=3.0, help="Vertical padding in pt")
        p.add_argument("--radius", type=float, default=3.0, help="Box corner radius in pt")
        p.add_argument("--align", default="right", choices=["right", "center", "left"])
        p.add_argument("--max-width-cm", type=float, default=None, help="Wrap text at this width (cm)")
        p.add_argument("--angle", type=float, default=0.0, help="Counter-clockwise rotation (degrees)")
        p.add_argument("--farsi-digits", action="store_true", help="Convert standalone digits to Persian ۰-۹")
        p.add_argument("--ltr", action="store_true", help="Use LTR base direction instead of RTL")
        p.add_argument("--markup", action="store_true", help="Treat text as Pango XML markup")

    p_ren = sub.add_parser("render", help="Render Persian text to vector EPS (and optional PNG)")
    p_ren.add_argument("text", help="Persian/BiDi UTF-8 string")
    p_ren.add_argument("-o", "--output", required=True, help="Output .eps path")
    p_ren.add_argument("--png", default=None, help="Optional preview .png path")
    add_style_args(p_ren)

    p_plc = sub.add_parser("place", help="Render Persian text and place it into an active GMT 6 session")
    p_plc.add_argument("text", help="Persian/BiDi UTF-8 string")
    p_plc.add_argument("--gmt", default=os.environ.get("GMT_BIN", "gmt"), help="Path to gmt binary")
    p_plc.add_argument("--lon", type=float, default=None, help="Geographic longitude")
    p_plc.add_argument("--lat", type=float, default=None, help="Geographic latitude")
    p_plc.add_argument("--anchor", default=None, help="Map frame anchor (TL, TC, TR, ML, MC, MR, BL, BC, BR)")
    p_plc.add_argument("--outside", action="store_true", help="Use outside-the-frame anchor (-DJ instead of -Dj)")
    p_plc.add_argument("--paper-xy", default=None, help="Paper coordinates x/y (e.g. 6c/12c)")
    p_plc.add_argument("--justify", default="MC", help="GMT justification code (default: MC)")
    p_plc.add_argument("--offset", default=None, help="GMT offset dx/dy (e.g. 0.2c/0.2c)")
    add_style_args(p_plc)

    p_leg = sub.add_parser("legend", help="Render a Persian vector legend from JSON and optionally place in GMT")
    p_leg.add_argument("--spec", required=True, help="JSON string or path to JSON file with legend items")
    p_leg.add_argument("--title", default=None, help="Legend title in Persian")
    p_leg.add_argument("--font", default="Estedad Regular 9")
    p_leg.add_argument("--title-font", default="Vazirmatn Bold 10")
    p_leg.add_argument("--bg", default="#fffffff0")
    p_leg.add_argument("--border", default="#334155")
    p_leg.add_argument("--farsi-digits", action="store_true")
    p_leg.add_argument("-o", "--output", default=None, help="Output .eps path (temp if placing)")
    p_leg.add_argument("--place", action="store_true", help="Directly place onto active GMT session")
    p_leg.add_argument("--gmt", default=os.environ.get("GMT_BIN", "gmt"))
    p_leg.add_argument("--anchor", default="BL")
    p_leg.add_argument("--justify", default="BL")
    p_leg.add_argument("--offset", default="0.25c/0.25c")

    args = parser.parse_args()

    if args.cmd == "render":
        w, h = render_text_eps(
            text=args.text,
            output_eps=args.output,
            font=args.font,
            color=args.color,
            bg=args.bg,
            border=args.border,
            border_width=args.border_width,
            halo_color=args.halo_color,
            halo_width=args.halo_width,
            pad_x=args.pad_x,
            pad_y=args.pad_y,
            radius=args.radius,
            align=args.align,
            max_width_cm=args.max_width_cm,
            angle=args.angle,
            farsi_digits=args.farsi_digits,
            rtl=not args.ltr,
            markup=args.markup,
            output_png=args.png,
        )
        print(f"{args.output} width={w:.4f}cm height={h:.4f}cm")
        return 0

    if args.cmd == "place":
        with tempfile.TemporaryDirectory(prefix="gmt_fa_") as tmp:
            eps = Path(tmp) / "label.eps"
            w, _ = render_text_eps(
                text=args.text,
                output_eps=eps,
                font=args.font,
                color=args.color,
                bg=args.bg,
                border=args.border,
                border_width=args.border_width,
                halo_color=args.halo_color,
                halo_width=args.halo_width,
                pad_x=args.pad_x,
                pad_y=args.pad_y,
                radius=args.radius,
                align=args.align,
                max_width_cm=args.max_width_cm,
                angle=args.angle,
                farsi_digits=args.farsi_digits,
                rtl=not args.ltr,
                markup=args.markup,
            )
            place_eps_in_gmt(
                eps_path=eps,
                width_cm=w,
                gmt_bin=args.gmt,
                lon=args.lon,
                lat=args.lat,
                anchor=args.anchor,
                outside=args.outside,
                paper_xy=args.paper_xy,
                justify=args.justify,
                offset=args.offset,
            )
        return 0

    if args.cmd == "legend":
        spec_path = Path(args.spec)
        items = json.loads(spec_path.read_text(encoding="utf-8")) if spec_path.exists() else json.loads(args.spec)
        if args.place and not args.output:
            with tempfile.TemporaryDirectory(prefix="gmt_fa_leg_") as tmp:
                eps = Path(tmp) / "legend.eps"
                w, _ = render_legend_eps(
                    items, eps, title=args.title, font=args.font, title_font=args.title_font,
                    bg=args.bg, border=args.border, farsi_digits=args.farsi_digits,
                )
                place_eps_in_gmt(
                    eps, w, gmt_bin=args.gmt, anchor=args.anchor,
                    justify=args.justify, offset=args.offset,
                )
        else:
            out = args.output or "legend.eps"
            w, h = render_legend_eps(
                items, out, title=args.title, font=args.font, title_font=args.title_font,
                bg=args.bg, border=args.border, farsi_digits=args.farsi_digits,
            )
            if args.place:
                place_eps_in_gmt(
                    out, w, gmt_bin=args.gmt, anchor=args.anchor,
                    justify=args.justify, offset=args.offset,
                )
            else:
                print(f"{out} width={w:.4f}cm height={h:.4f}cm")
        return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
