#!/usr/bin/env bash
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
# Author:  Mohammad Mohseni Aref (mohseni.aref@gmail.com | https://github.com/mohseniaref | https://orcid.org/0000-0003-3735-178X)
# Reproducible GMT 6 Persian Topographic Map of Iran using share/tools/gmt_persian.py
set -euo pipefail

GMT="${GMT_BIN:-gmt}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FA="${GMT_PERSIAN_TOOL:-${SCRIPT_DIR}/../../../share/tools/gmt_persian.py}"

cat > cities_iran.txt <<'EOF'
51.3890 35.6892
46.2919 38.0962
59.6062 36.2972
51.6660 32.6539
52.5311 29.5918
49.5832 37.2808
57.0834 30.2839
56.2666 27.1832
48.6706 31.3183
EOF

cat > legend_iran.json <<'EOF'
[
  {"label": "پایتخت (تهران)", "type": "square", "color": "#dc2626", "stroke": "#111827"},
  {"label": "مراکز استان‌ها", "type": "circle", "color": "#f59e0b", "stroke": "#111827", "size": 3.8},
  {"label": "قله دماوند (۵۶۱۰ متر)", "type": "triangle", "color": "#7c3aed", "stroke": "#ffffff", "size": 4.8},
  {"label": "مرزهای بین‌المللی", "type": "dashed", "color": "#334155", "width": 1.4},
  {"label": "خط ساحلی و دریاچه‌ها", "type": "line", "color": "#0369a1", "width": 1.3}
]
EOF

"$GMT" begin iran_persian_map png,pdf E300
  "$GMT" set MAP_FRAME_TYPE fancy MAP_FRAME_WIDTH 0.12c FONT_ANNOT_PRIMARY 8.5p,Helvetica,black FORMAT_GEO_MAP dddF

  "$GMT" grdimage @earth_relief_02m -R43.5/64.0/24.5/40.5 -JM16c -Coleron -I+d -Bxa4f2 -Bya4f2 -BWSne
  "$GMT" coast -Dh -W1/0.6p,3/105/161 -W2/0.5p,3/105/161 -N1/0.9p,51/65/85,-- -S204/232/248@35
  "$GMT" plot cities_iran.txt -Sc0.20c -G#f59e0b -W0.6p,#111827
  echo "51.3890 35.6892" | "$GMT" plot -Ss0.28c -G#dc2626 -W0.8p,#111827
  echo "52.1094 35.9519" | "$GMT" plot -St0.34c -G#7c3aed -W0.7p,white
  "$GMT" colorbar -DJBC+w12.5c/0.35c+o0c/0.85c+h+e -Bxa1000f500

  "$FA" place "نقشه توپوگرافی فلات ایران — استاندارد نگارش فارسی در GMT 6" \
    --anchor TC --outside --justify BC --offset 0c/0.55c \
    --font "Vazirmatn Bold 13" --color "#0f172a" --align center --gmt "$GMT"

  "$FA" place "ارتفاع توپوگرافی و ژرفای بستر دریا (متر)" \
    --anchor BC --outside --justify TC --offset 0c/1.75c \
    --font "Vazirmatn Regular 9.5" --color "#0f172a" --align center --gmt "$GMT"

  "$FA" place "تهران" --lon 51.25 --lat 35.12 --font "Vazirmatn Bold 9.5" --color "#991b1b" --halo-color white --halo-width 2.6 --gmt "$GMT"
  "$FA" place "تبریز" --lon 46.29 --lat 38.58 --font "Vazirmatn Medium 8.5" --color "#0f172a" --halo-color white --halo-width 2.2 --gmt "$GMT"
  "$FA" place "مشهد" --lon 59.61 --lat 36.80 --font "Vazirmatn Medium 8.5" --color "#0f172a" --halo-color white --halo-width 2.2 --gmt "$GMT"
  "$FA" place "اصفهان" --lon 52.35 --lat 32.72 --font "Vazirmatn Medium 8.5" --color "#0f172a" --halo-color white --halo-width 2.2 --gmt "$GMT"
  "$FA" place "شیراز" --lon 52.53 --lat 29.05 --font "Vazirmatn Medium 8.5" --color "#0f172a" --halo-color white --halo-width 2.2 --gmt "$GMT"
  "$FA" place "رشت" --lon 49.00 --lat 37.65 --font "Vazirmatn Medium 8" --color "#0f172a" --halo-color white --halo-width 2.0 --gmt "$GMT"
  "$FA" place "کرمان" --lon 57.08 --lat 30.80 --font "Vazirmatn Medium 8.5" --color "#0f172a" --halo-color white --halo-width 2.2 --gmt "$GMT"
  "$FA" place "بندرعباس" --lon 56.27 --lat 27.72 --font "Vazirmatn Medium 8" --color "#0f172a" --halo-color white --halo-width 2.0 --gmt "$GMT"
  "$FA" place "اهواز" --lon 48.67 --lat 31.82 --font "Vazirmatn Medium 8" --color "#0f172a" --halo-color white --halo-width 2.0 --gmt "$GMT"
  "$FA" place "قله دماوند (۵۶۱۰ متر)" --lon 54.65 --lat 36.28 --font "Estedad Bold 7.5" --color "#5b21b6" --bg "#ffffff" --border "#7c3aed" --border-width 0.55 --pad-x 3 --pad-y 2 --transparency 12 --gmt "$GMT"
  "$FA" place "رشته‌کوه زاگرس" --lon 49.05 --lat 33.45 --angle -42 --font "Estedad Bold 8.5" --color "#3f2e1d" --halo-color white --halo-width 2.2 --gmt "$GMT"
  "$FA" place "دریای خزر" --lon 51.5 --lat 38.6 --font "Vazirmatn Bold 10.5" --color "#0c4a6e" --halo-color white --halo-width 2.2 --gmt "$GMT"
  "$FA" place "خلیج فارس" --lon 52.55 --lat 26.55 --angle -25 --font "Vazirmatn Bold 9.5" --color "#0c4a6e" --halo-color white --halo-width 2.2 --gmt "$GMT"
  "$FA" place "دریای عمان" --lon 59.5 --lat 25.05 --font "Vazirmatn Bold 9.5" --color "#0c4a6e" --halo-color white --halo-width 2.2 --gmt "$GMT"
  "$FA" place "دریاچه ارومیه" --lon 45.2 --lat 37.1 --font "Estedad Medium 7.5" --color "#0369a1" --halo-color white --halo-width 1.8 --gmt "$GMT"

  "$FA" legend --spec legend_iran.json --title "راهنمای نقشه" \
    --font "Estedad Regular 7.5" --title-font "Vazirmatn Bold 8.5" \
    --place --anchor BL --justify BL --offset 0.22c/0.22c --gmt "$GMT"
"$GMT" end

rm -f cities_iran.txt legend_iran.json
