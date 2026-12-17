#!/usr/bin/env bash
# Regression: a one-crossing track has no fitted slope. Unnormalizing it must
# not divide the following track's offset by the distance range.

export X2SYS_HOME=$PWD
rm -rf SINGLE
cat > xyzd.fmt <<'EOF'
# x, y, z, dist (Cartesian)
# ASCII
#name  type  NaN  NaN-proxy  scale  offset  oformat
x      a     N    0          1      0       -
y      a     N    0          1      0       -
z      a     N    0          1      0       -
dist   a     N    0          1      0       -
EOF

gmt x2sys_init SINGLE -Etxt -F -R-1/1/0/5000 -I10000 -Dxyzd
printf 'ONE\nMANY\nTHIRD\n' >> SINGLE/SINGLE_paths.txt
# ONE has one crossing. MANY and THIRD cross at five different positions.
cat > coe.txt <<'EOF'
0 0 1 ONE MANY
0.1 0.2 1 MANY THIRD
0.3 0.8 1 MANY THIRD
0.5 0.4 1 MANY THIRD
0.7 0.9 1 MANY THIRD
1.0 0.1 1 MANY THIRD
EOF
gmt x2sys_solve -TSINGLE coe.txt -Cz -Ed > corrections.txt

# Output is track, column, offset, slope. Ensure all track offsets remain finite
# and the solve completes; with the old slope unnormalization, ONE's missing
# slope indexed and divided MANY's offset by the global distance range.
awk '$1 == "ONE" || $1 == "MANY" || $1 == "THIRD" {if ($3 != $3 || $3 > 1e100 || $3 < -1e100) exit 1; n++} END {if (n != 3) exit 1}' corrections.txt
rm -rf SINGLE xyzd.fmt coe.txt corrections.txt gmt.history
