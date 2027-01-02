#!/usr/bin/env bash
# Check that +c labels survive the assignment of +k lookup keys (issue #9377).
gmt makecpt -Ccategorical -T0/2/1 -F+cWood,Water,Gold+kX -N > keyed.cpt
gmt makecpt -Ckeyed.cpt -N > actual
gmt grdmath -R0/4/0/2 -I0.5 X = grid.nc
gmt grd2cpt grid.nc -Cred,blue -T0/4/2 -F+kX+cWood,Water -N >> actual
printf 'Pine\nLake\n' > keys.txt
gmt grd2cpt grid.nc -Cred,blue -E -F+cWood,Water+kkeys.txt -N >> actual
# An empty field skips a label, while a short list defaults the remaining labels to their keys.
gmt makecpt -Ccategorical -T0/2/1 -F+cWood,,Gold+kX -N >> actual
gmt makecpt -Ccategorical -T0/2/1 -F+cWood,Water+kX -N >> actual

cat << EOF > expected
X	green	L	;Wood
Y	blue	L	;Water
Z	red	B	;Gold
X	red	L	;Wood
Y	blue	B	;Water
Pine	red	L	;Wood
Lake	blue	B	;Water
X	green	L	;Wood
Y	blue	L
Z	red	B	;Gold
X	green	L	;Wood
Y	blue	L	;Water
Z	red	B	;Z
EOF
diff --strip-trailing-cr expected actual > fail
