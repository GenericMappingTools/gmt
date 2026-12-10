#!/usr/bin/env bash
# GMT_KNOWN_FAILURE
# grdview of a global geographic grid on radial maps (-JA and -JP) in 3-D:
# the surface must close across the 0/360 seam and the cells must be painted from back to front.
# Still failing: with -JP the cells are not painted from back to front, so nearer cells hide the peak.
ps=wrap.ps
gmt grdview test.grd -JA0/90/6i -Bg10a30p/g10a10p -JZ3i -pz130/30 -P -Qmpink -K > $ps
gmt grdview test.grd -JP6i+t-90  -Bg10a30p/g10a10p -JZ3i -pz130/30 -O -Qmpink -Y5i >> $ps
