#!/usr/bin/env bash
# Drape a grid whose dimensions differ from those of the relief grid.
# This used to crash with -Qs and to look up the wrong nodes in the other modes. The drape is the plane
# x + y, which is recovered exactly when resampled onto the relief nodes, so a coarser or finer drape
# grid must give the same plot as one with the dimensions of the relief grid.

gmt grdmath -R0/10/0/8 -I0.5 X Y MUL 5 DIV SIN X ADD = relief.nc
gmt grdmath -R0/10/0/8 -I0.5 X Y ADD = same.nc
gmt grdmath -R0/10/0/8 -I1 X Y ADD = coarse.nc
gmt grdmath -R0/10/0/8 -I0.25 X Y ADD = fine.nc
gmt makecpt -Cjet -T-1/19/1 > t.cpt

rm -f fail
touch fail
for mode in "-Qs" "-Qg" "-Qm -Wc0.5p"; do
	for drape in same coarse fine; do
		gmt grdview relief.nc -G$drape.nc -JX10c -JZ4c -p30/35 -Ct.cpt $mode > $drape.tmp 2> $drape.log \
			|| echo "grdview $mode failed with the $drape drape grid" >> fail
		grep -a -v '^%' $drape.tmp > $drape.txt || echo "grdview $mode made no plot with the $drape drape grid" >> fail
	done
	for drape in coarse fine; do
		cmp -s same.txt $drape.txt || echo "grdview $mode: the $drape drape grid gives a different plot" >> fail
	done
done
