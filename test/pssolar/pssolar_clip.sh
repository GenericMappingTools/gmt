#!/usr/bin/env bash
# Thick terminator ends must be clipped at the map border, both for butt and round line caps
ps=pssolar_clip.ps
gmt pssolar -R60/130/-40/40 -JM3i -Ta+d2017-06-21T12:00:00 -W8p,red -Baf -P -K > $ps
gmt pssolar -R -J -Ta+d2017-06-21T12:00:00 -W8p,red -Baf --PS_LINE_CAP=round -O -X3.5i >> $ps
