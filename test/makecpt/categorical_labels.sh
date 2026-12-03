#!/usr/bin/env bash
# Check that category keys and display labels are independent.

gmt makecpt -Ccategorical -T0/2/1 -F+cWood,Water,Gold -N > named.cpt
cp named.cpt actual
gmt makecpt -Cnamed.cpt -F+kX -N >> actual
gmt makecpt -Cnamed.cpt -F+cTrees,,Ore+kX -N >> actual
gmt makecpt -Ccategorical -TX,Y,Z -F+cWood,Water,Gold -N > keyed.cpt
gmt makecpt -Ckeyed.cpt -N >> actual

gmt grdmath -R0/4/0/2 -I0.5 X = grid.nc
gmt grd2cpt grid.nc -Cred,blue -T0/4/2 -F+kX+cWood,Water -N >> actual

gmt grd2cpt grid.nc -Cred,blue -E -N >> actual
for format in -F+c -F+cWood,Water -F+kX -F+cWood,Water+kX; do
    gmt grd2cpt grid.nc -Cred,blue -E "$format" -N >> actual
done

cat << EOF > expected
0	green	L	;Wood
1	blue	L	;Water
2	red	B	;Gold
X	green	L	;X
Y	blue	L	;Y
Z	red	B	;Z
X	green	L	;Trees
Y	blue	L
Z	red	B	;Ore
X	green	L	;Wood
Y	blue	L	;Water
Z	red	B	;Gold
X	red	L	;Wood
Y	blue	B	;Water
0	red	2	red	L
2	blue	4	blue	B
0	red	L
2	blue	B
0	red	L	;Wood
2	blue	B	;Water
X	red	L	;X
Y	blue	B	;Y
X	red	L	;Wood
Y	blue	B	;Water
EOF

diff --strip-trailing-cr expected actual > fail
