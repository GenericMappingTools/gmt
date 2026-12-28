#!/usr/bin/env python3
#
# Copyright (c) 1991-2026 by the GMT Team (https://www.generic-mapping-tools.org/team.html)
# See LICENSE.TXT file for copying and redistribution conditions.
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU Lesser General Public License as published by
# the Free Software Foundation; version 3 or any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Lesser General Public License for more details.
#
# Contact info: www.generic-mapping-tools.org
# -------------------------------------------------------------------------------
#
# Author:  Mohammad Mohseni Aref
# Contact: mohseni.aref@gmail.com | https://github.com/mohseniaref
# ORCID:   https://orcid.org/0000-0003-3735-178X
# Date:    2026-12-28
# -------------------------------------------------------------------------------
"""
gmt_persian.py — Persian/RTL/BiDi vector text and legend helper for GMT 6.

Shapes Unicode Persian and mixed Persian/English strings using Pango + HarfBuzz
(right-to-left layout, contextual letter joining, ZWNJ U+200C نیم‌فاصله, optional
Persian numerals, and bidirectional scientific units), converts glyph outlines
into resolution-independent PostScript vector Bézier paths (EPS) via Cairo, and
places them onto an active GMT 6 modern-mode figure via ``gmt image``.

Notes on PostScript vector output and transparency:
  PostScript/EPS has no native alpha channel; drawing semi-transparent primitives
  on a Cairo ``PSSurface`` causes Cairo to emit 300-ppi fallback raster images.
  To guarantee 100% pure vector EPS output (zero fallback rasterization), any
  alpha value in colors is pre-composited to opaque RGB against the underlying
  box/canvas background when writing EPS (while ``--png`` output preserves full
  RGBA alpha). To make a placed label box or legend translucent over a GMT map
  while preserving vector paths in PDF output, pass ``--transparency <0..100>``
  (forwarded to ``gmt image -t``).

Examples:
  # 1) Render a standalone vector EPS title
  gmt_persian.py render "نقشه سرعت تغییر شکل سطح زمین (Sentinel-1)" \\
      --font "Vazirmatn Bold 13" --color "#0f172a" -o title.eps

  # 2) Place a geographic label with a white vector halo in an active GMT session
  gmt_persian.py place "گسل شمال تبریز" --lon 46.30 --lat 38.18 \\
      --font "Vazirmatn Medium 9" --color "#7f1d1d" --halo-color white --halo-width 2.0

  # 3) Place a Persian title anchored above the map frame
  gmt_persian.py place "نقشه توپوگرافی و لرزه‌خیزی فلات ایران" \\
      --anchor TC --outside --justify BC --offset 0c/0.35c \\
      --font "Vazirmatn Bold 13" --color "#0f172a"
"""

from __future__ import annotations

__author__ = "Mohammad Mohseni Aref"
__email__ = "mohseni.aref@gmail.com"

import argparse
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Optional, Tuple

try:
    import cairo
    import gi

    gi.require_version("Pango", "1.0")
    gi.require_version("PangoCairo", "1.0")
    from gi.repository import Pango, PangoCairo
except ImportError as exc:  # pragma: no cover - environment-dependent guard
    sys.stderr.write(
        f"gmt_persian.py: missing Python Cairo/Pango GI bindings ({exc}).\n"
        "Install them via one of:\n"
        "  Conda/Mamba:   conda install -c conda-forge pygobject pycairo pango\n"
        "  Ubuntu/Debian: sudo apt install python3-gi python3-gi-cairo gir1.2-pango-1.0\n"
        "  macOS/Brew:    brew install pygobject3 py3cairo pango\n"
    )
    raise SystemExit(1) from exc

PT_PER_CM = 72.0 / 2.54

PERSIAN_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")

# Contiguous token scanner used by to_persian_digits(keep_latin_tokens=True):
# consumes URLs, hex colors, DOIs, and contiguous alphanumeric/technical tokens
# in one left-to-right pass so regex matching can never start mid-number
# (protecting M6.5, Sentinel-12, v6.8.0, 1.5e-4, SRTM15+, 35.5°N, U+200C, etc.,
# while converting standalone numbers, negative numbers like -15.4, and numeric
# ranges like 1970-2026).
_DIGIT_TOKEN_RE = re.compile(
    r"https?://\S+"
    r"|#[0-9A-Fa-f]{3,8}\b"
    r"|\b10\.\d{4,9}/[^\s)]+"
    r"|[A-Za-z0-9]+(?:[\-_+.:/°][A-Za-z0-9]+)*\+?"
)
_ASCII_LETTER_RE = re.compile(r"[A-Za-z]")
_DECIMAL_DOT_RE = re.compile(r"^(\d+)\.(\d+)$")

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
    """Parse hex (#RGB, #RRGGBB, #RRGGBBAA), rgb/rgba (r,g,b[,a]), or named color."""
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
        return (
            min(1.0, max(0.0, rgb[0])),
            min(1.0, max(0.0, rgb[1])),
            min(1.0, max(0.0, rgb[2])),
            min(1.0, max(0.0, a)),
        )
    raise ValueError(f"Unsupported color specification: {spec!r}")


def blend_over_rgb(
    fg_rgba: Tuple[float, float, float, float],
    bg_rgb: Tuple[float, float, float] = (1.0, 1.0, 1.0),
) -> Tuple[float, float, float]:
    """Alpha-composite an RGBA color over an opaque RGB background."""
    r, g, b, a = fg_rgba
    if a >= 1.0:
        return (r, g, b)
    inv = 1.0 - max(0.0, a)
    return (
        r * a + bg_rgb[0] * inv,
        g * a + bg_rgb[1] * inv,
        b * a + bg_rgb[2] * inv,
    )


def _set_source_color(
    ctx: cairo.Context,
    rgba: Tuple[float, float, float, float],
    for_ps: bool,
    bg_rgb: Tuple[float, float, float] = (1.0, 1.0, 1.0),
) -> Tuple[float, float, float]:
    """
    Set Cairo source color without triggering PostScript fallback rasterization.
    On PSSurface (for_ps=True), pre-composites alpha against bg_rgb and emits
    opaque set_source_rgb; on ImageSurface (for_ps=False), preserves full RGBA.
    """
    rgb = blend_over_rgb(rgba, bg_rgb)
    if for_ps:
        ctx.set_source_rgb(*rgb)
    else:
        ctx.set_source_rgba(*rgba)
    return rgb


def to_persian_digits(text: str, keep_latin_tokens: bool = True) -> str:
    """
    Convert ASCII digits to Persian digits (۰-۹).
    When keep_latin_tokens=True (default), preserves technical tokens containing
    ASCII letters, URLs, DOIs, or hex color codes (e.g. M6.5, Sentinel-12,
    v6.8.0, 1.5e-4, SRTM15+, #0f172a) completely intact.
    """
    if not keep_latin_tokens:
        return text.translate(PERSIAN_DIGITS)

    def _replace_token(match: re.Match[str]) -> str:
        tok = match.group(0)
        if tok.startswith(("#", "http://", "https://")) or tok.startswith("10.") and "/" in tok:
            return tok
        if _ASCII_LETTER_RE.search(tok):
            return tok
        dec = _DECIMAL_DOT_RE.match(tok)
        if dec:
            return f"{dec.group(1).translate(PERSIAN_DIGITS)}٫{dec.group(2).translate(PERSIAN_DIGITS)}"
        # Handle hyphen/slash-separated numeric compounds where segments may have decimals (e.g. 6.5-7.2)
        parts = re.split(r"([\-_+/°:])", tok)
        converted = []
        for part in parts:
            d_sub = _DECIMAL_DOT_RE.match(part)
            if d_sub:
                converted.append(
                    f"{d_sub.group(1).translate(PERSIAN_DIGITS)}٫{d_sub.group(2).translate(PERSIAN_DIGITS)}"
                )
            else:
                converted.append(part.translate(PERSIAN_DIGITS))
        return "".join(converted)

    return _DIGIT_TOKEN_RE.sub(_replace_token, text)


def load_legend_spec(spec: str) -> list[dict[str, Any]]:
    """
    Load a legend specification from inline JSON, '-' (stdin), or a JSON file path.
    Avoids calling Path.exists() on inline JSON strings (which raises OSError
    ENAMETOOLONG on >255-byte strings on Linux/macOS or EINVAL on Windows).
    """
    stripped = spec.strip()
    if not stripped:
        raise ValueError("Empty legend --spec provided.")

    raw_json: Optional[str] = None
    if stripped == "-":
        raw_json = sys.stdin.read()
    elif stripped.startswith(("[", "{")):
        raw_json = stripped
    else:
        is_existing_file = False
        try:
            candidate = Path(spec)
            is_existing_file = candidate.is_file()
        except (OSError, ValueError):
            is_existing_file = False

        if is_existing_file:
            raw_json = Path(spec).read_text(encoding="utf-8")
        else:
            raw_json = stripped

    try:
        parsed = json.loads(raw_json)
    except json.JSONDecodeError as exc:
        preview = stripped[:80] + ("..." if len(stripped) > 80 else "")
        raise ValueError(
            f"Legend --spec is neither an existing JSON file nor valid inline JSON ({preview!r}): {exc}"
        ) from exc

    if isinstance(parsed, dict) and isinstance(parsed.get("items"), list):
        items = parsed["items"]
    elif isinstance(parsed, list):
        items = parsed
    else:
        raise ValueError("Legend --spec JSON must be a list of item objects (or {'items': [...]}).")

    for idx, item in enumerate(items):
        if not isinstance(item, dict) or "label" not in item:
            raise ValueError(f"Legend item at index {idx} must be an object containing a 'label' key.")
    return items


def _parent_pid_of(pid: int) -> Optional[int]:
    """Return the parent PID of `pid`, or None if unavailable."""
    if pid <= 0:
        return None
    # Fast path on Linux: /proc/<pid>/stat
    proc_stat = Path(f"/proc/{pid}/stat")
    try:
        if proc_stat.is_file():
            content = proc_stat.read_text(encoding="utf-8", errors="replace")
            # Comm field is enclosed in parentheses and may itself contain spaces/parens
            after_comm = content.rsplit(")", 1)[1].split()
            ppid = int(after_comm[1])
            return ppid if ppid > 0 and ppid != pid else None
    except (OSError, IndexError, ValueError):
        pass

    if sys.platform == "win32":
        return _win32_parent_map().get(pid)

    # POSIX fallback (macOS, FreeBSD, etc.)
    try:
        res = subprocess.run(
            ["ps", "-o", "ppid=", "-p", str(pid)],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
        if res.returncode == 0 and res.stdout.strip():
            ppid = int(res.stdout.strip())
            return ppid if ppid > 0 and ppid != pid else None
    except (OSError, subprocess.SubprocessError, ValueError):
        pass
    return None


def _win32_parent_map() -> dict[int, int]:
    """Build {pid: ppid} snapshot on Windows using stdlib ctypes Toolhelp32."""
    if sys.platform != "win32":
        return {}
    try:
        import ctypes
        from ctypes import wintypes

        TH32CS_SNAPPROCESS = 0x00000002
        INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

        class PROCESSENTRY32(ctypes.Structure):
            _fields_ = [
                ("dwSize", wintypes.DWORD),
                ("cntUsage", wintypes.DWORD),
                ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.POINTER(ctypes.c_ulong)),
                ("th32ModuleID", wintypes.DWORD),
                ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD),
                ("pcPriClassBase", ctypes.c_long),
                ("dwFlags", wintypes.DWORD),
                ("szExeFile", ctypes.c_char * 260),
            ]

        kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
        snap = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
        if snap == INVALID_HANDLE_VALUE:
            return {}
        try:
            entry = PROCESSENTRY32()
            entry.dwSize = ctypes.sizeof(PROCESSENTRY32)
            parents: dict[int, int] = {}
            if kernel32.Process32First(snap, ctypes.byref(entry)):
                while True:
                    parents[int(entry.th32ProcessID)] = int(entry.th32ParentProcessID)
                    if not kernel32.Process32Next(snap, ctypes.byref(entry)):
                        break
            return parents
        finally:
            kernel32.CloseHandle(snap)
    except Exception:
        return {}


def get_ancestor_pids(start_pid: Optional[int] = None, max_depth: int = 16) -> list[int]:
    """Return ordered list of ancestor PIDs [ppid, pppid, ...] from nearest upward."""
    ancestors: list[int] = []
    seen: set[int] = set()
    if start_pid is None:
        ppid = os.getppid()
        if ppid > 0:
            ancestors.append(ppid)
            seen.add(ppid)
        cur = ppid
    else:
        cur = start_pid
        seen.add(cur)

    win_map = _win32_parent_map() if sys.platform == "win32" else None

    while cur and cur > 1 and len(ancestors) < max_depth:
        nxt = win_map.get(cur) if win_map is not None else _parent_pid_of(cur)
        if nxt is None or nxt <= 0 or nxt in seen:
            break
        ancestors.append(nxt)
        seen.add(nxt)
        cur = nxt
    return ancestors


def _gmt_session_dirs(gmt_bin: str = "gmt") -> list[Path]:
    """
    Return candidate GMT modern-mode session directories in priority order,
    mirroring GMT's gmt_init.c (GMT_SESSIONDIR -> GMT_USERDIR/sessions -> ~/.gmt/sessions -> tmpdir).
    """
    dirs: list[Path] = []
    env_sdir = os.environ.get("GMT_SESSIONDIR")
    if env_sdir:
        dirs.append(Path(env_sdir))

    env_udir = os.environ.get("GMT_USERDIR")
    if env_udir:
        dirs.append(Path(env_udir) / "sessions")

    dirs.append(Path.home() / ".gmt" / "sessions")
    dirs.append(Path(tempfile.gettempdir()))

    existing = [d for d in dirs if d.is_dir()]
    if existing:
        return existing

    # Fallback: ask GMT directly for its configured userdir
    try:
        res = subprocess.run(
            [gmt_bin, "--show-userdir"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        if res.returncode == 0 and res.stdout.strip():
            udir_sessions = Path(res.stdout.strip()) / "sessions"
            if udir_sessions.is_dir():
                return [udir_sessions]
    except (OSError, subprocess.SubprocessError):
        pass
    return []


def resolve_gmt_session_name(
    gmt_bin: str = "gmt",
    session_name: Optional[str] = None,
    session_dirs: Optional[list[Path]] = None,
    ancestors: Optional[list[int]] = None,
) -> str:
    """
    Resolve the active GMT 6 modern-mode session name reliably across shells,
    subshells, wrapper launchers (uv run, conda run), and Windows Git Bash/MSYS2.
    """
    if session_name:
        return session_name
    env_name = os.environ.get("GMT_SESSION_NAME")
    if env_name:
        return env_name

    anc_list = ancestors if ancestors is not None else get_ancestor_pids()
    sdirs = session_dirs if session_dirs is not None else _gmt_session_dirs(gmt_bin)

    for pid in anc_list:
        target = f"gmt_session.{pid}"
        for sdir in sdirs:
            if (sdir / target).is_dir():
                return str(pid)

    # Mirror gmt_api.c fallback on Windows bash where GMT uses grandparent PID (PPPID)
    if sys.platform == "win32" and os.environ.get("SHELL") and len(anc_list) >= 2:
        return str(anc_list[1])

    return str(anc_list[0]) if anc_list else str(os.getppid())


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

    # Prepend RLE..PDF for deterministic RTL base direction in mixed Persian/English strings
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
    Render shaped Persian/BiDi text to a 100% vector-outlined EPS file.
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

    def draw(ctx: cairo.Context, for_ps: bool) -> None:
        ctx.save()
        ctx.translate(canvas_w / 2.0, canvas_h / 2.0)
        if angle != 0.0:
            ctx.rotate(rad)
        ctx.translate(-box_w / 2.0, -box_h / 2.0)

        backdrop_rgb = (1.0, 1.0, 1.0)
        if bg_rgba or bd_rgba:
            bx = extra / 2.0
            by = extra / 2.0
            bw = box_w - extra
            bh = box_h - extra
            rounded_rect(ctx, bx, by, bw, bh, radius)
            if bg_rgba:
                backdrop_rgb = _set_source_color(ctx, bg_rgba, for_ps=for_ps, bg_rgb=backdrop_rgb)
                ctx.fill_preserve()
            if bd_rgba:
                _set_source_color(ctx, bd_rgba, for_ps=for_ps, bg_rgb=backdrop_rgb)
                ctx.set_line_width(border_width)
                ctx.stroke()
            else:
                ctx.new_path()

        # Render vector text path
        ctx.translate(pad_x + extra - min_x, pad_y + extra - min_y)
        lay = _configure_layout(ctx, text, font, align, max_width_pt, rtl=rtl, markup=markup)
        PangoCairo.layout_path(ctx, lay)

        if hl_rgba and halo_width > 0:
            halo_rgb = _set_source_color(ctx, hl_rgba, for_ps=for_ps, bg_rgb=backdrop_rgb)
            ctx.set_line_width(halo_width)
            ctx.set_line_join(cairo.LINE_JOIN_ROUND)
            ctx.stroke_preserve()
            backdrop_rgb = halo_rgb

        _set_source_color(ctx, fg_rgba, for_ps=for_ps, bg_rgb=backdrop_rgb)
        ctx.fill()
        ctx.restore()

    out_eps = Path(output_eps)
    out_eps.parent.mkdir(parents=True, exist_ok=True)
    ps_surf = cairo.PSSurface(str(out_eps), canvas_w, canvas_h)
    ps_surf.set_eps(True)
    ps_ctx = cairo.Context(ps_surf)
    draw(ps_ctx, for_ps=True)
    ps_surf.show_page()
    ps_surf.finish()

    if output_png:
        scale = png_dpi / 72.0
        img_w = max(1, int(math.ceil(canvas_w * scale)))
        img_h = max(1, int(math.ceil(canvas_h * scale)))
        img_surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, img_w, img_h)
        img_ctx = cairo.Context(img_surf)
        img_ctx.scale(scale, scale)
        draw(img_ctx, for_ps=False)
        Path(output_png).parent.mkdir(parents=True, exist_ok=True)
        img_surf.write_to_png(str(output_png))

    return (canvas_w / PT_PER_CM, canvas_h / PT_PER_CM)


def render_legend_eps(
    items: list[dict[str, Any]],
    output_eps: str | Path,
    title: Optional[str] = None,
    font: str = "Estedad Regular 9",
    title_font: str = "Vazirmatn Bold 10",
    bg: str = "#ffffff",
    border: str = "#334155",
    border_width: float = 0.75,
    pad: float = 8.0,
    row_gap: float = 5.0,
    swatch_w: float = 20.0,
    radius: float = 4.0,
    farsi_digits: bool = False,
) -> Tuple[float, float]:
    """
    Render a clean RTL Persian map legend box as 100% pure vector EPS
    (all internal colors pre-composited to opaque RGB so Cairo never emits
    fallback raster images).
    Each item dict supports:
      {"label": "گسل فعال", "type": "line"|"dashed"|"circle"|"triangle"|"square"|"box",
       "color": "#dc2626", "stroke": "#111827", "width": 1.6}
    """
    scratch = cairo.RecordingSurface(cairo.CONTENT_COLOR_ALPHA, None)
    sctx = cairo.Context(scratch)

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
        lbl = to_persian_digits(str(it["label"])) if farsi_digits else str(it["label"])
        lay = _configure_layout(sctx, lbl, font, align="right", rtl=True)
        _, log = lay.get_extents()
        lw = log.width / Pango.SCALE
        lh = max(8.5, log.height / Pango.SCALE)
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
    backdrop_rgb = (1.0, 1.0, 1.0)

    rounded_rect(ctx, 1.0, 1.0, box_w - 2.0, box_h - 2.0, radius)
    if bg_rgba:
        backdrop_rgb = _set_source_color(ctx, bg_rgba, for_ps=True, bg_rgb=backdrop_rgb)
        ctx.fill_preserve()
    if bd_rgba:
        _set_source_color(ctx, bd_rgba, for_ps=True, bg_rgb=backdrop_rgb)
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
        ctx.set_source_rgb(0.06, 0.09, 0.16)
        ctx.fill()
        ctx.restore()
        y += t_log.height / Pango.SCALE + 2.0
        # Opaque divider under title (avoids PostScript alpha fallback rasterization)
        _set_source_color(ctx, (0.58, 0.64, 0.72, 0.55), for_ps=True, bg_rgb=backdrop_rgb)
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
            _set_source_color(ctx, col, for_ps=True, bg_rgb=backdrop_rgb)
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
            swatch_rgb = _set_source_color(ctx, col, for_ps=True, bg_rgb=backdrop_rgb)
            ctx.fill_preserve()
            if stk:
                _set_source_color(ctx, stk, for_ps=True, bg_rgb=swatch_rgb)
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
            swatch_rgb = _set_source_color(ctx, col, for_ps=True, bg_rgb=backdrop_rgb)
            ctx.fill_preserve()
            if stk:
                _set_source_color(ctx, stk, for_ps=True, bg_rgb=swatch_rgb)
                ctx.set_line_width(0.7)
                ctx.stroke()
            else:
                ctx.new_path()
        elif kind in ("square", "box"):
            cx = (swatch_x_left + swatch_x_right) / 2.0
            bw = swatch_w * 0.65 if kind == "box" else 7.0
            bh = 7.0
            ctx.rectangle(cx - bw / 2.0, cy - bh / 2.0, bw, bh)
            swatch_rgb = _set_source_color(ctx, col, for_ps=True, bg_rgb=backdrop_rgb)
            ctx.fill_preserve()
            if stk:
                _set_source_color(ctx, stk, for_ps=True, bg_rgb=swatch_rgb)
                ctx.set_line_width(0.7)
                ctx.stroke()
            else:
                ctx.new_path()
        ctx.restore()

        lay = _configure_layout(ctx, lbl, font, align="right", rtl=True)
        ctx.save()
        ctx.translate(swatch_x_left - gap_swatch - lw, y)
        PangoCairo.layout_path(ctx, lay)
        ctx.set_source_rgb(0.06, 0.09, 0.16)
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
    transparency: float = 0.0,
    session_name: Optional[str] = None,
) -> None:
    """Place a rendered EPS onto the active GMT 6 modern-mode session using ``gmt image``."""
    if (lon is None) != (lat is None):
        raise ValueError("Both --lon and --lat must be provided together.")

    if lon is not None and lat is not None:
        d_arg = f"-Dg{lon}/{lat}+j{justify}+w{width_cm:.4f}c"
    elif anchor:
        code = "J" if outside else "j"
        d_arg = f"-D{code}{anchor}+j{justify}+w{width_cm:.4f}c"
    elif paper_xy:
        d_arg = f"-Dx{paper_xy}+j{justify}+w{width_cm:.4f}c"
    else:
        raise ValueError(
            "Provide either (--lon & --lat), --anchor (e.g. TL/TC/BR), or --paper-xy (e.g. 5c/10c)."
        )

    if offset:
        d_arg += f"+o{offset}"

    cmd = [gmt_bin, "image", str(eps_path), d_arg]
    if transparency and transparency > 0.0:
        if not (0.0 <= transparency <= 100.0):
            raise ValueError(f"--transparency must be between 0 and 100 (got {transparency}).")
        cmd.append(f"-t{transparency:g}")

    env = os.environ.copy()
    env["GMT_SESSION_NAME"] = resolve_gmt_session_name(gmt_bin=gmt_bin, session_name=session_name)
    subprocess.run(cmd, check=True, env=env)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Render shaped Persian/RTL vector text and legends for GMT 6."
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    def add_style_args(p: argparse.ArgumentParser) -> None:
        p.add_argument("--font", default="Vazirmatn Bold 12", help='Pango font spec, e.g. "Vazirmatn Bold 12"')
        p.add_argument("--color", default="#0f172a", help="Text color (hex, r,g,b, or name)")
        p.add_argument("--bg", default=None, help="Background box fill color (e.g. #ffffff)")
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
    p_plc.add_argument(
        "--transparency",
        type=float,
        default=0.0,
        help="Vector PDF transparency percentage (0-100) passed to gmt image -t",
    )
    p_plc.add_argument("--session-name", default=None, help="Explicit GMT modern-mode session name override")
    add_style_args(p_plc)

    p_leg = sub.add_parser("legend", help="Render a Persian vector legend from JSON and optionally place in GMT")
    p_leg.add_argument("--spec", required=True, help="Inline JSON string, '-' for stdin, or path to JSON file")
    p_leg.add_argument("--title", default=None, help="Legend title in Persian")
    p_leg.add_argument("--font", default="Estedad Regular 9")
    p_leg.add_argument("--title-font", default="Vazirmatn Bold 10")
    p_leg.add_argument("--bg", default="#ffffff", help="Legend background color (default: opaque #ffffff)")
    p_leg.add_argument("--border", default="#334155")
    p_leg.add_argument("--pad", type=float, default=8.0)
    p_leg.add_argument("--row-gap", type=float, default=5.0)
    p_leg.add_argument("--swatch-w", type=float, default=20.0)
    p_leg.add_argument("--farsi-digits", action="store_true")
    p_leg.add_argument("-o", "--output", default=None, help="Output .eps path (temp if placing)")
    p_leg.add_argument("--place", action="store_true", help="Directly place onto active GMT session")
    p_leg.add_argument("--gmt", default=os.environ.get("GMT_BIN", "gmt"))
    p_leg.add_argument("--anchor", default="BL")
    p_leg.add_argument("--outside", action="store_true")
    p_leg.add_argument("--justify", default="BL")
    p_leg.add_argument("--offset", default="0.25c/0.25c")
    p_leg.add_argument(
        "--transparency",
        type=float,
        default=0.0,
        help="Vector PDF transparency percentage (0-100) passed to gmt image -t",
    )
    p_leg.add_argument("--session-name", default=None, help="Explicit GMT modern-mode session name override")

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
                transparency=args.transparency,
                session_name=args.session_name,
            )
        return 0

    if args.cmd == "legend":
        items = load_legend_spec(args.spec)
        if args.place and not args.output:
            with tempfile.TemporaryDirectory(prefix="gmt_fa_leg_") as tmp:
                eps = Path(tmp) / "legend.eps"
                w, _ = render_legend_eps(
                    items,
                    eps,
                    title=args.title,
                    font=args.font,
                    title_font=args.title_font,
                    bg=args.bg,
                    border=args.border,
                    pad=args.pad,
                    row_gap=args.row_gap,
                    swatch_w=args.swatch_w,
                    farsi_digits=args.farsi_digits,
                )
                place_eps_in_gmt(
                    eps,
                    w,
                    gmt_bin=args.gmt,
                    anchor=args.anchor,
                    outside=args.outside,
                    justify=args.justify,
                    offset=args.offset,
                    transparency=args.transparency,
                    session_name=args.session_name,
                )
        else:
            out = args.output or "legend.eps"
            w, h = render_legend_eps(
                items,
                out,
                title=args.title,
                font=args.font,
                title_font=args.title_font,
                bg=args.bg,
                border=args.border,
                pad=args.pad,
                row_gap=args.row_gap,
                swatch_w=args.swatch_w,
                farsi_digits=args.farsi_digits,
            )
            if args.place:
                place_eps_in_gmt(
                    out,
                    w,
                    gmt_bin=args.gmt,
                    anchor=args.anchor,
                    outside=args.outside,
                    justify=args.justify,
                    offset=args.offset,
                    transparency=args.transparency,
                    session_name=args.session_name,
                )
            else:
                print(f"{out} width={w:.4f}cm height={h:.4f}cm")
        return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
