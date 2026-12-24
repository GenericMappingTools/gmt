#!/usr/bin/env bash
# Check that grd2cpt -E assigns category labels and keys to the stretched CPT.
gmt grdmath -R0/4/0/2 -I0.5 X = grid.nc
gmt grd2cpt grid.nc -Cred,blue -E -F+cWood,Water -N > actual
gmt grd2cpt grid.nc -Cred,blue -E -F+kX -N > keyed.cpt
gmt makecpt -Ckeyed.cpt -N >> actual

cat << EOF > expected
0	red	L	;Wood
2	blue	B	;Water
X	red	L	;X
Y	blue	B	;Y
EOF
diff --strip-trailing-cr expected actual > fail
