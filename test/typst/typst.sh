#!/usr/bin/env bash
# Test Typst expressions in title, subtitle, axis labels and text.
# The fonts used for the plain text depend on the system, so there is no PostScript to
# compare with.  Instead we check that all expressions were placed as EPS without any messages.
cat << EOF > t.txt
1 2 24p,Helvetica,blue 20 LM Or "alternatively", <typst>gamma = sqrt((rho_m - rho_i)/(rho_m - rho_l))</typst>
3 1 42p,Times-Roman 0 BC This is <typst>Delta g = 2 pi rho G h</typst>
EOF
gmt pstext t.txt -R0/6/0/6 -JX16c -F+f+a+j -Bxaf+l"Stress <typst>sigma_(x x)^2 + b</typst> (MPa)" -Byaf+l"<typst>nabla^4 Psi</typst>" \
	-BWSne+t"Title <typst>2 pi rho G h</typst>"+s"Subtitle <typst>mat(1, 2; 3, 4)</typst>" -P > map.txt 2> messages.txt
n=$(grep -c "^%%BeginDocument" map.txt || true)
[ "$n" -eq 6 ] || echo "Expected 6 expressions but found $n" >> messages.txt
gmt psconvert map.txt -Tg -E50 -Fmap >> messages.txt 2>&1	# Is it valid PostScript?
[ -s map.png ] || echo "Unable to rasterize the plot" >> messages.txt
# Syntax errors must give an error message (the rest of it depends on the Typst version)
gmt psbasemap -R0/1/0/1 -JX5c -Bxaf+l"<typst>frac(a</typst>" > bad.txt 2> bad_messages.txt || true
grep -q "Typst was unable to process" bad_messages.txt || echo "No message for bad syntax" >> messages.txt
cp messages.txt fail
