#!/usr/bin/env bash
#
# Testing the formats of the Q (focal mechanism) legend record of gmt pslegend:
# each psmeca -S format (a, c, p, m, d, z, x, y, t) given before the values,
# including non-double-couple tensors (explosion, implosion and CLVD),
# and fills for the extensional quadrants given as fill,efill.
# See https://github.com/GenericMappingTools/gmt/issues/4445

ps=legend_meca_formats.ps

gmt set FONT_ANNOT_PRIMARY 10p
gmt makecpt -Cjet -T0/10 > z.cpt

gmt psbasemap -R0/10/0/10 -JX6i/7i -B0 -P -K > $ps
gmt pslegend -R -J -Dx0.2i/0.2i+w5.6i+jBL -F+p+gwhite -O >> $ps <<END
H 14p,Helvetica-Bold Formats of the Q record
D 0.1i 0.5p
N 2
Q - 0.4i 30 50 90 red 0.5p - Default (a)
Q - 0.4i a 30 50 90 red 0.5p - a 30 50 90
Q - 0.4i c 30 50 90 210 40 90 red 0.5p - c Two nodal planes
Q - 0.4i p 30 50 210 1 red 0.5p - p Planes and fault
Q - 0.4i m 1 1 1 0 0 0 red 0.5p - m Explosion
Q - 0.4i m -1 -1 -1 0 0 0 red 0.5p - m Implosion
Q - 0.4i m 2 -1 -1 0 0 0 red 0.5p - m CLVD
Q - 0.4i m 0.88 -0.53 -0.35 0.43 -0.27 0.73 red 0.5p - m Moment tensor
Q - 0.4i d 0.88 -0.53 -0.35 0.43 -0.27 0.73 red 0.5p - d Its double couple
Q - 0.4i z 0.88 -0.53 -0.35 0.43 -0.27 0.73 red 0.5p - z Its zero trace part
Q - 0.4i x 1.2 0 90 -0.2 90 0 -1.0 0 0 red 0.5p - x Principal axes
Q - 0.4i y 1.2 0 90 -0.2 90 0 -1.0 0 0 red 0.5p - y Its double couple
Q - 0.4i t 1.2 0 90 -0.2 90 0 -1.0 0 0 red 0.5p - t Its zero trace part
Q - 0.4i thrust red 0.5p - Keyword thrust
D 0.1i 0.5p
A z.cpt
Q - 0.4i thrust red,lightblue 0.5p - red,lightblue
Q - 0.4i normal -,yellow 0.5p - -,yellow (default fill)
Q - 0.4i dextral 0/128/0,255/200/0 0.5p - r/g/b,r/g/b
Q - 0.4i sinistral z=2,z=8 0.5p - z=2,z=8
Q - 0.4i m -1 -1 -1 0 0 0 red,navy 0.5p - m Implosion, navy
Q - 0.4i thrust red,- 0.5p - red,- (default efill)
END
