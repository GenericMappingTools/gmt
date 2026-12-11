#!/usr/bin/env bash
#
# The data range of a written 3-D cube must be the min/max of its nodes,
# not of the padding around each layer.

gmt grdmath -R0/4/0/4 -I1 X Y ADD 30 ADD = layer30.nc
gmt grdmath -R0/4/0/4 -I1 X 2 EQ NaN X Y MUL 40 ADD IFELSE = layer40.nc
gmt grdinterpolate layer30.nc layer40.nc -Z30/40/10 -Gstack.nc
gmt grdinterpolate stack.nc -T30/40/2.5 -R1/3/1/3 -Ginterp.nc
# Expected range from the nodes of every layer, and range reported by grdinfo
for case in "stack 2" "interp 5"; do
	set -- $case
	for ((k = 0; k < $2; k++)); do
		gmt grd2xyz "$1.nc?cube[$k]" -o2 -s
	done | gmt info -C -o0,1 >> answer.txt
	gmt grdinfo $1.nc -Cn -o6,7 >> result.txt
done
diff -q --strip-trailing-cr result.txt answer.txt > fail
