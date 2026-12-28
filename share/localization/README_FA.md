# Persian (Farsi) Support & Vector Typography Guide for GMT 6

GMT includes Persian time/compass localization files (`gmt_fa.locale` and `gmt_fa_ascii.locale`) and a Pango + HarfBuzz + Cairo vector text helper (`share/tools/gmt_persian.py`) for publication-quality Right-to-Left (RTL), contextually shaped Persian & bilingual cartography.

## 1. Why a Vector Helper is Needed for Persian Text

GMT's PostScript engine (`postscriptlight`) uses 8-bit PostScript encodings and cannot perform OpenType GSUB/GPOS contextual letter joining, Unicode BiDi layout, or Zero-Width Non-Joiner (`U+200C`, نیم‌فاصله) shaping required by Persian/Arabic scripts.

`share/tools/gmt_persian.py` solves this cleanly without modifying GMT's PostScript core:
- Shapes UTF-8 Persian and mixed Persian/English strings using **Pango + HarfBuzz**.
- Renders every glyph as resolution-independent **vector Bézier outlines** into an EPS file via **Cairo `PSSurface`**, preventing missing-font glitches in Ghostscript, PDF viewers, Inkscape, or Illustrator. Because PostScript/EPS has no native alpha channel, internal alpha values are pre-composited to opaque RGB so Cairo never emits 300-ppi fallback raster images; whole-overlay translucency over a map is supported via `--transparency <0..100>` (`gmt image -t`).
- Automatically discovers active GMT 6 modern-mode sessions across shells, subshells, wrapper launchers (`uv run`, `conda run`), and Windows Git Bash/MSYS2, placing labels, titles, colorbar labels, rotated geographic names (with halos), and full RTL map legends via `gmt image`.

## 2. Recommended Open-Source Persian Fonts (TTF & WOFF2)

| Application | Recommended Font |
| :--- | :--- |
| Map titles & headings | **Vazirmatn Bold** |
| Geographic place names | **Vazirmatn Medium** (with white halo) |
| Map legends | **Estedad Regular** |
| Colorbar labels | **Vazirmatn Regular** |
| Web GIS / Documentation | **Vazirmatn / Estedad (WOFF2)** |
| Scientific reports | **Vazirmatn** or **Noto Naskh Arabic** |

## 3. Quick Setup on Ubuntu / Debian

```bash
# Install system Pango/HarfBuzz/Cairo Python bindings
sudo apt install fontconfig ghostscript gir1.2-pango-1.0 python3-cairo python3-gi python3-gi-cairo

# Install static Persian TTF fonts
mkdir -p ~/.local/share/fonts/persian
cp /path/to/persian-fonts/*.ttf ~/.local/share/fonts/persian/
fc-cache -fv

# Verify fonts
fc-match Vazirmatn && fc-match Estedad
```

## 4. Usage Example (GMT 6 Modern Mode)

```bash
gmt begin iran_fa png,pdf E300
  gmt grdimage @earth_relief_02m -R43.5/64.0/24.5/40.5 -JM16c -Coleron -I+d -Bxa4f2 -Bya4f2 -BWSne
  gmt coast -Dh -W1/0.6p,3/105/161 -N1/0.9p,51/65/85,--
  gmt colorbar -DJBC+w12.5c/0.35c+o0c/0.85c+h+e -Bxa1000f500

  gmt_persian.py place "نقشه توپوگرافی فلات ایران — GMT 6" \
    --anchor TC --outside --justify BC --offset 0c/0.55c \
    --font "Vazirmatn Bold 13" --color "#0f172a"

  gmt_persian.py place "تهران" --lon 51.25 --lat 35.12 \
    --font "Vazirmatn Bold 9.5" --color "#991b1b" --halo-color white --halo-width 2.6

  gmt_persian.py place "ارتفاع توپوگرافی و ژرفای بستر دریا (متر)" \
    --anchor BC --outside --justify TC --offset 0c/1.65c \
    --font "Vazirmatn Regular 9.5" --color "#0f172a"
gmt end
```

See `doc/examples/persian_iran_map/render_iran_fa.sh` for a complete reproducible example with a Persian RTL legend box.
