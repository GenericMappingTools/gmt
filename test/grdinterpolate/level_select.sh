#!/usr/bin/env bash
#
# Selecting a cube layer by value via file.nc?(level) must return the layer
# closest to that level, also when the levels are not equidistant.
# Each layer is filled with its own level value, so any node tells which layer was read.

gmt grdmath -R0/1/0/1 -I1 30 = layer30.nc
gmt grdmath -R0/1/0/1 -I1 40 = layer40.nc
gmt grdinterpolate layer30.nc layer40.nc -Z30/40/10 -Gcube.nc
gmt grdinterpolate cube.nc -Fl -T30/40/2  -Geven.nc
gmt grdinterpolate cube.nc -Fl -T30,32,37 -Guneven.nc

# cube requested_level expected_layer
cat << EOF > answer.txt
even 30 30
even 31.9 32
even 33.9 34
even 39.9 40
even 45 40
uneven 29 30
uneven 32 32
uneven 34 32
uneven 35 37
uneven 37 37
uneven 40 37
EOF
while read cube level expected; do
	echo $cube $level $(gmt grd2xyz "$cube.nc?($level)" -o2 | head -1)
done < answer.txt > result.txt
diff -q --strip-trailing-cr result.txt answer.txt > fail
