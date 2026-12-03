#!/usr/bin/env bash
# Check that category keys and display labels are independent.

gmt makecpt -Ccategorical -T0/2/1 -F+cWood,Water,Gold -N > named.cpt
cp named.cpt actual
gmt makecpt -Cnamed.cpt -F+kA -N >> actual
gmt makecpt -Cnamed.cpt -F+cTrees,,Ore+kA -N >> actual
gmt makecpt -Ccategorical -TA,B,C -F+cWood,Water,Gold -N >> actual

gmt grdmath -R0/2/0/2 -I0.5 X = grid.nc
gmt grd2cpt grid.nc -Cred,blue -T0/2/1 -F+kA+cWood,Water -N >> actual

cat << EOF > expected
0	green	L	;Wood
1	blue	L	;Water
2	red	B	;Gold
A	green	L	;A
B	blue	L	;B
C	red	B	;C
A	green	L	;Trees
B	blue	L
C	red	B	;Ore
A	green	L	;Wood
B	blue	L	;Water
C	red	B	;Gold
A	red	L	;Wood
B	blue	B	;Water
EOF

diff --strip-trailing-cr expected actual > fail
