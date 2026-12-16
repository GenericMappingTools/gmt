#!/usr/bin/env bash
# Test that -F centers bins on nodes given via -T list (#9411)
# and that automatic annotations do not depend on the -T form

# Expected output: left bin edges and counts with -F for nodes -7000,-6000,...,1000
cat << EOF > centered_bins_expect.txt
-6500	66
-5500	3798
-4500	1849
-3500	519
-2500	170
-1500	38
-500	81
EOF

gmt pshistogram @v3206_06.txt -T-7000/1000/1000 -F -Io > centered_bins_inc.txt
diff -q centered_bins_inc.txt centered_bins_expect.txt --strip-trailing-cr || exit 1

gmt pshistogram @v3206_06.txt -T-7000,-6000,-5000,-4000,-3000,-2000,-1000,0,1000 -F -Io > centered_bins_list.txt
diff -q centered_bins_list.txt centered_bins_expect.txt --strip-trailing-cr || exit 1

# Same with a node count (+n: 9 nodes) and with a reciprocal increment (+i: 1/0.001 = 1000)
gmt pshistogram @v3206_06.txt -T-7000/1000/9+n -F -Io > centered_bins_count.txt
diff -q centered_bins_count.txt centered_bins_expect.txt --strip-trailing-cr || exit 1

gmt pshistogram @v3206_06.txt -T-7000/1000/0.001+i -F -Io > centered_bins_recip.txt
diff -q centered_bins_recip.txt centered_bins_expect.txt --strip-trailing-cr || exit 1

# Automatic annotations must be the same for the list and min/max/inc forms (no -F, no -R)
gmt pshistogram @v3206_06.txt -T-7000/1000/1000 -W0.25p -Baf -JX15c -P > centered_bins_inc.ps
gmt pshistogram @v3206_06.txt -T-7000,-6000,-5000,-4000,-3000,-2000,-1000,0,1000 -W0.25p -Baf -JX15c -P > centered_bins_list.ps
for f in inc list; do
	grep -E '^\(-?[0-9]+\) ' centered_bins_$f.ps | LC_ALL=C sort -u > centered_bins_$f.annot
done
diff -q centered_bins_inc.annot centered_bins_list.annot --strip-trailing-cr || exit 1

# Clean up
rm -f centered_bins_expect.txt centered_bins_inc.txt centered_bins_list.txt centered_bins_count.txt centered_bins_recip.txt
rm -f centered_bins_inc.ps centered_bins_list.ps centered_bins_inc.annot centered_bins_list.annot

echo "PASS: -F centers bins for -T lists (#9411)"
