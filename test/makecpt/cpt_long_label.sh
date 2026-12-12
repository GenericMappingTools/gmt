#!/usr/bin/env bash
# Test that long CPT labels and overlong record fields do not overflow the
# fixed-size buffers used by gmtlib_read_cpt (GenericMappingTools/gmt#9406).

label() { printf "%${2}s" "" | tr ' ' "$1"; }

# 63, 64 and 80-byte labels must all be read back in full.
for n in 63 64 80; do
	L=$(label A "$n")
	printf '0 0/0/0 1 255/255/255 ;%s\n1 255/255/255 2 0/0/0\n' "$L" > "label$n.cpt"
	if ! gmt makecpt -Clabel$n.cpt > "label$n.out" 2> "label$n.err"; then
		echo "makecpt failed for a $n-byte label" >> fail
		continue
	fi
	got=$(sed -n '1s/^.*;//p' "label$n.out")
	[ "$got" = "$L" ] || echo "a $n-byte label was not preserved" >> fail
done

# A CPT written with long labels must be readable again (the reported crash).
gmt grdmath -R0/4/0/4 -I1 X = g.nc
A=$(label A 80); B=$(label B 80); C=$(label C 80)
if ! gmt grd2cpt g.nc -Cviridis -E3 -F+c"$A,$B,$C" > written.cpt 2> written.err; then
	echo "grd2cpt failed to write a CPT with 80-byte labels" >> fail
elif ! gmt makecpt -Cwritten.cpt > reread.out 2> reread.err; then
	echo "makecpt failed to read back a CPT with 80-byte labels" >> fail
else
	got=$(sed -n '1s/^.*;//p' reread.out)
	[ "$got" = "$A" ] || echo "the first 80-byte label was not preserved after the round trip" >> fail
fi

# A 63-byte categorical key is accepted; a 64-byte one is rejected instead of
# being split into extra columns or silently truncated.
K63=$(label K 63)
printf '%s 0/0/255 ;alpha\nkey2 255/255/255 ;beta\n' "$K63" > key63.cpt
gmt makecpt -Ckey63.cpt > key63.out 2> key63.err
[ -s key63.out ] || echo "a 63-byte categorical key was rejected" >> fail

K64=$(label K 64)
printf '%s 0/0/255 ;alpha\nkey2 255/255/255 ;beta\n' "$K64" > key64.cpt
gmt makecpt -Ckey64.cpt > key64.out 2> key64.err
if [ -s key64.out ] || ! grep -q "ERROR" key64.err; then
	echo "a 64-byte categorical key was not rejected" >> fail
fi

# A valid labeled record followed by an overlong record must be rejected
# cleanly; the first label must not leak or crash the parser.
printf '0 0/0/0 1 255/255/255 ;keep\n%s 0/0/255 ;bad\n' "$K64" > mixed.cpt
gmt makecpt -Cmixed.cpt > mixed.out 2> mixed.err
if [ -s mixed.out ] || ! grep -q "ERROR" mixed.err; then
	echo "a mixed CPT with an overlong record was not rejected" >> fail
fi
grep -q "Caught signal\|Segmentation" mixed.err && echo "a mixed CPT crashed the parser" >> fail

# GMT_CPT_EXTEND_BNF (-D) must not read data[-1] when the first record is
# rejected; the overlong B field leaves no slices to extend.
B64=$(label B 64)
printf 'B %s\n0 0/0/0 1 255/255/255\n' "$B64" > bfn64.cpt
gmt makecpt -D -Cbfn64.cpt > bfn64.out 2> bfn64.err
if [ -s bfn64.out ] || ! grep -q "ERROR" bfn64.err; then
	echo "makecpt -D with an overlong B field did not fail cleanly" >> fail
fi
grep -q "Caught signal\|Segmentation" bfn64.err && echo "makecpt -D with an overlong B field crashed the parser" >> fail

# A 63-digit RANGE endpoint is accepted; 64-digit endpoints are rejected
# instead of being truncated (left endpoint) or silently truncated (right).
R63=$(printf '1%062d' 0)
printf 'RANGE = 0/%s\n0 0/0/0 1 255/255/255\n' "$R63" > range63.cpt
gmt makecpt -Crange63.cpt > range63.out 2> range63.err
[ -s range63.out ] || echo "a 63-digit RANGE endpoint was rejected" >> fail

R64=$(printf '1%063d' 0)
printf 'RANGE = 0/%s\n0 0/0/0 1 255/255/255\n' "$R64" > range64.cpt
gmt makecpt -Crange64.cpt > range64.out 2> range64.err
if [ -s range64.out ] || ! grep -q "ERROR" range64.err; then
	echo "a 64-digit right RANGE endpoint was not rejected" >> fail
fi

printf 'RANGE = %s/1\n0 0/0/0 1 255/255/255\n' "$R64" > range64l.cpt
gmt makecpt -Crange64l.cpt > range64l.out 2> range64l.err
if [ -s range64l.out ] || ! grep -q "ERROR" range64l.err; then
	echo "a 64-digit left RANGE endpoint was not rejected" >> fail
fi
