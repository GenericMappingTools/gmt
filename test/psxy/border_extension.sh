#!/usr/bin/env bash
# A line crossing the map border at a shallow angle must not draw a stray segment (issue #5954)
gmt begin border_extension ps
	gmt plot border_extension.txt -JX10c/5c -W4p -R-8.22653e-14/3.935039/9.907071e-08/0.43307
gmt end
