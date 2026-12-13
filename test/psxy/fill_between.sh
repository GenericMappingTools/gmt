#!/usr/bin/env bash
# Fill between two curves with -Mc and -Ms (#9336)

cat > three.txt << END
0 0.2  0.4
2 0.1  -0.1
3 0.0  0.6
4 0.3  -0.1
5 -0.4 -0.6
9 0.2  0.4
END
cat > s0.txt << END
0 0
1 0.9
2 0.5
3 -0.7
4 -0.9
5 0.2
6 1.0
7 0.3
8 -0.8
9 -0.8
10 0.4
END
cat > s1.txt << END
1.5 0.4
2.5 0.1
4.2 -0.4
5.5 -0.5
7.5 -0.1
8.6 0.2
END

gmt begin fill_between ps
	gmt subplot begin 2x1 -Fs15c/6c -R-1/10/-1/1 -JX15c/6c -Baf -BWSne
		gmt plot three.txt -W1p,black -Ggreen -Mc+p1p,blue+glightblue -c
		gmt plot three.txt -Sc0.15c -Gblack -i0,1
		gmt plot three.txt -Sc0.15c -Gblue -i0,2
		gmt plot s0.txt s1.txt -W1p,black -Ggreen -Ms+p1p,blue+glightblue -c
		gmt plot s0.txt -Sc0.15c -Gblack
		gmt plot s1.txt -Sc0.15c -Gblue
	gmt subplot end
gmt end
