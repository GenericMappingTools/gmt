#!/usr/bin/env bash
# Check that psscale sees explicit -B intervals when handling -Q and -L.

printf '1 blue 10 blue\n10 red 100 red\n' > scale.cpt
pos=-Dx2c/3c+w10c/0.5c+h

# Gridlines and labels should coincide at both ends and the midpoint.
gmt psscale -Cscale.cpt "$pos" -Q -Bxa1g1 -P > log.ps
awk '/PSL_A0_y MM/ {x=$1} /^\(.*\) bc Z/ {print $1, x}' log.ps > result.txt
printf '(1) 0\n(10) 2362\n(100) 4724\n' > answer.txt
grep -q '^N 2362 0 M 0 236 D S' log.ps || echo 'Missing center gridline' >> result.txt

# Equal-sized rectangles are valid alone and with a label, but not with a fixed interval.
gmt psscale -Cscale.cpt "$pos" -L -P > /dev/null
gmt psscale -Cscale.cpt "$pos" -L -Bx+lDepth -P > /dev/null
if gmt psscale -Cscale.cpt "$pos" -L -Bxa10 -P > equal.ps 2> err.txt; then
	echo 'Expected -L with -Bxa10 to fail' >> result.txt
elif ! grep -Fq 'Option -L: Cannot be used if -B option sets increments' err.txt; then
	echo 'Missing -L and -B conflict diagnostic' >> result.txt
fi
if [ -s equal.ps ]; then echo 'Unexpected plot for conflicting options' >> result.txt; fi
diff --strip-trailing-cr answer.txt result.txt > fail
