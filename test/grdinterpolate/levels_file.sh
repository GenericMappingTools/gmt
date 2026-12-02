#!/usr/bin/env bash
#
# Output levels given via -T<file> must give the same result as -T<list>.
# See https://github.com/GenericMappingTools/gmt/issues/9367

# Two-layer cube at z = 30 and 40
gmt grdmath -R0/2/0/2 -I1 X Y ADD 30 ADD = layer30.nc
gmt grdmath -R0/2/0/2 -I1 X Y ADD 40 ADD = layer40.nc
gmt grdinterpolate layer30.nc layer40.nc -Z30/40/10 -Gcube.nc

# Two equidistant levels, one level, and variable levels
printf '30\n34\n' > two.txt
printf '34\n' > one.txt
printf '30\n32\n37\n' > var.txt
for case in "two 30,34 2" "one 34 1" "var 30,32,37 3"; do
	set -- $case
	gmt grdinterpolate cube.nc -Fl -T$2 -Glist_$1.nc
	gmt grdinterpolate cube.nc -Fl -T$1.txt -Gfile_$1.nc
	# Export every output level, not just the first one (a single level is written as a 2-D grid)
	for ((k = 0; k < $3; k++)); do
		[ $3 -gt 1 ] && layer="?cube[$k]" || layer=""
		gmt grd2xyz "list_$1.nc$layer" >> list_$1.txt
		gmt grd2xyz "file_$1.nc$layer" >> file_$1.txt
	done
	diff -q --strip-trailing-cr list_$1.txt file_$1.txt >> fail
done
