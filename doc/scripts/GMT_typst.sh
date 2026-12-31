#!/usr/bin/env bash
gmt begin GMT_typst
	gmt basemap -R-200/200/0/2 -JX15c -Bxaf+l"<typst>nabla^4 psi - Delta sigma_(x x)^2 quad (\"MPa\")</typst>" -BS
gmt end show
