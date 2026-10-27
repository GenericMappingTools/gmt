#!/usr/bin/env bash
#
# Testing the Q (focal mechanism) legend record of gmt pslegend:
# automatic and specific offsets, L/C/R justification, default fill and pen,
# a second column and S symbols or L labels sharing a row with taller Q symbols.
# See https://github.com/GenericMappingTools/gmt/issues/4445

ps=legend_meca.ps

gmt set FONT_ANNOT_PRIMARY 10p

gmt psbasemap -R0/10/0/10 -JX6i/8i -B5f1 -P -K > $ps
gmt pslegend -R -J -Dx0.5i/0.5i+w5i+jBL -C0.1i/0.1i -F+p+gazure1+r -O >> $ps <<END
H 14p,Helvetica-Bold Focal mechanisms in a legend
D 0.1i 0.5p
N 1
Q - 0.5i 30 50 90 red 0.5p - Thrust (automatic offsets)
Q 0.3i 0.5i 200 60 -90 blue 0.5p 0.9i Normal (specific offsets)
Q - 0.5i 0 90 0 - - - Strike-slip (default fill and pen)
Q - 0.5i thrust red 0.5p - Keyword thrust
Q - 0.5i normal blue 0.5p - Keyword normal
Q - 0.5i sinistral green 0.5p - Keyword sinistral
Q - 0.5i dextral yellow 0.5p - Keyword dextral
D 0.1i 0.5p
N 3
Q L 0.4i 30 50 90 red 0.5p - Left
Q C 0.4i 200 60 -90 blue 0.5p
Q R 0.4i 0 90 0 darkgreen 0.5p
D 0.1i 0.5p
N 2
S 0.1i c 0.15i red 0.25p 0.3i Circle row with a taller Q
Q 0.2i 0.5i 30 50 90 orange 0.5p - Thrust
S 0.1i t 0.15i blue 0.25p 0.3i Triangle
Q 0.2i 0.3i 200 60 -90 cyan 0.5p - Small
L - - L Label with a taller Q
Q - 0.5i dextral gold 0.5p - Dextral
END
