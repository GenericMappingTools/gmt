#!/usr/bin/env bash
# Test that categorical keys B, F, and N are written escaped and read back as keys

cat << EOF > answer.cpt
A	green	L	;A
\B	blue	L	;B
C	red	B	;C
D	green	L	;D
E	blue	L	;E
\F	red	B	;F
L	green	L	;L
M	blue	L	;M
\N	red	B	;N
EOF

rm -f result.cpt
for key in A D L; do
	gmt makecpt -Ccategorical -T0/2/1 -F+k${key} -N > keys.cpt
	gmt makecpt -Ckeys.cpt -N >> result.cpt
done

diff answer.cpt result.cpt --strip-trailing-cr > fail
