#!/usr/bin/env bash
# Test that -/file saves the constraints derived by greenspline -A+f6.

rm -f fail

cat << EOF > gspline_9_data.txt
0 0 0
2 1 4
3 2 4
EOF

cat << EOF > gspline_9_profile.txt
0 -2 0
2 -2 6
2 0 2
0 0 6
>
4 1 2
4 -1 8
>
1 1 5
EOF

gmt greenspline gspline_9_data.txt -R0/4/-2/2 -I0.5 -Sl -Z1 \
	-Agspline_9_profile.txt+f6 -/gspline_9_derived.txt -Ggspline_9.grd 2>/dev/null

cat << EOF > gspline_9_expected.txt
# x_mid y_mid signed_slope azimuth_deg
1	-2	3	90
2	-1	-2	0
1	0	2	270
>
4	0	3	180
EOF

diff -u gspline_9_expected.txt gspline_9_derived.txt >> fail

cat << EOF > gspline_9_short_profile.txt
1 1 5
EOF

if gmt greenspline gspline_9_data.txt -R0/4/-2/2 -I0.5 -Sl -Z1 \
	-Agspline_9_short_profile.txt+f6 -Ggspline_9_short.grd 2>/dev/null; then
	echo "FAIL: +f6 accepted a profile with fewer than 2 points" >> fail
fi
