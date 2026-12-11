#!/usr/bin/env bash
# Test that CPT records with long labels are read without overflowing the
# fixed-size buffers, and that over-long fields are rejected instead of being
# truncated or split (which could silently merge distinct categories).

fail=""

# A label is free text and may be longer than GMT_LEN64 characters
label63=$(printf '%63s' '' | tr ' ' 'L')
label64=$(printf '%64s' '' | tr ' ' 'L')
label80=$(printf '%80s' '' | tr ' ' 'L')
labelspaces="a label with spaces"
printf '0 0/0/0 1 255/255/255 ;%s\n1 255/255/255 2 0/0/0\n' "$label63" > label63.cpt
printf '0 0/0/0 1 255/255/255 ;%s\n1 255/255/255 2 0/0/0\n' "$label64" > label64.cpt
printf '0 0/0/0 1 255/255/255 ;%s\n1 255/255/255 2 0/0/0\n' "$label80" > label80.cpt
printf '0 0/0/0 1 255/255/255 ;a label with spaces\n1 255/255/255 2 0/0/0\n' > labelspaces.cpt
for f in label63 label64 label80 labelspaces; do
	if ! gmt makecpt -C${f}.cpt > ${f}.out 2> ${f}.err; then
		fail+="reading ${f}.cpt failed:"$'\n'"$(cat ${f}.err)"$'\n'
	elif [ "$(cut -d';' -f2 ${f}.out | head -1)" != "${!f}" ]; then
		fail+="the label in ${f}.cpt was not preserved in the output"$'\n'
	fi
done

# A categorical key is an identifier: an over-long key must not be truncated
key80=$(printf '%80s' '' | tr ' ' 'K')
printf '%s 0/0/255 ;alpha\nkey2 255/255/255 ;beta\n' "$key80" > key80.cpt
gmt makecpt -Ckey80.cpt > key80.out 2> key80.err
if ! grep -q "longer than 63 characters" key80.err; then
	fail+="an over-long categorical key was not reported as an error"$'\n'
fi
if [ -s key80.out ]; then
	fail+="an over-long categorical key still produced a CPT"$'\n'
fi

# The same check must hold when earlier slices have already been read
printf '0 0/0/0 1 255/255/255 ;ok\n' > keyafter.cpt
printf '%s 0/0/255 ;alpha\n' "$key80" >> keyafter.cpt
gmt makecpt -Ckeyafter.cpt > keyafter.out 2> keyafter.err
if ! grep -q "longer than 63 characters" keyafter.err; then
	fail+="an over-long key after a valid slice was not reported as an error"$'\n'
fi
if [ -s keyafter.out ]; then
	fail+="a CPT with an over-long key after a valid slice still produced output"$'\n'
fi

# Fields other than the first one must also be rejected instead of being split
field80=$(printf '%80s' '' | tr ' ' 'C')
printf '0 %s 1 255/255/255\n1 255/255/255 2 0/0/0\n' "$field80" > field80.cpt
gmt makecpt -Cfield80.cpt > field80.out 2> field80.err
if ! grep -q "longer than 63 characters" field80.err; then
	fail+="an over-long color field was not reported as an error"$'\n'
fi
if [ -s field80.out ]; then
	fail+="an over-long color field still produced a CPT"$'\n'
fi

# Background, foreground and NaN records are parsed into the same buffers
printf 'B %s\n0 0/0/0 1 255/255/255\n1 255/255/255 2 0/0/0\n' "$field80" > bfn80.cpt
gmt makecpt -Cbfn80.cpt > bfn80.out 2> bfn80.err
if ! grep -q "longer than 63 characters" bfn80.err; then
	fail+="an over-long B/F/N field was not reported as an error"$'\n'
fi
if [ -s bfn80.out ]; then
	fail+="an over-long B/F/N field still produced a CPT"$'\n'
fi

# ... but -M says to ignore B/N/F records, so the same file must still read
if ! gmt makecpt -M -Cbfn80.cpt > bfn80M.out 2> bfn80M.err; then
	fail+="-M could not ignore an over-long B/F/N record:"$'\n'"$(cat bfn80M.err)"$'\n'
elif [ ! -s bfn80M.out ]; then
	fail+="-M dropped the whole CPT because of a B/F/N record it should ignore"$'\n'
fi

# A skipped B/F/N record only uses its first field; junk after the four fields
# that sscanf reads must not be rejected
printf 'B - L U B %s\n0 0/0/0 1 255/255/255\n1 255/255/255 2 0/0/0\n' "$field80" > bfnjunk.cpt
if ! gmt makecpt -Cbfnjunk.cpt > bfnjunk.out 2> bfnjunk.err; then
	fail+="unparsed fields after a skipped B record were rejected:"$'\n'"$(cat bfnjunk.err)"$'\n'
elif [ ! -s bfnjunk.out ]; then
	fail+="a skipped B record with extra fields dropped the CPT"$'\n'
fi

# A record that starts with ';' is not a label, so the whole record is parsed
leadsemi=$(printf ';%62sred' '' | tr ' ' 'K')
printf '%s\n0 0/0/0 1 255/255/255\n1 255/255/255 2 0/0/0\n' "$leadsemi" > leadsemi.cpt
gmt makecpt -Cleadsemi.cpt > leadsemi.out 2> leadsemi.err
if ! grep -q "longer than 63 characters" leadsemi.err; then
	fail+="a record starting with a long ';' field was not reported as an error"$'\n'
fi
if [ -s leadsemi.out ]; then
	fail+="a record starting with a long ';' field still produced a CPT"$'\n'
fi

# The last record may fill the line buffer exactly (a missing newline is fine)
prefix='0 0/0/0 1 255/255/255 ;'
fill=$((4095 - ${#prefix}))
lastline=$(printf '%*s' "$fill" '' | tr ' ' 'G')
printf '%s%s' "$prefix" "$lastline" > line4095.cpt
if ! gmt makecpt -Cline4095.cpt > line4095.out 2> line4095.err; then
	fail+="a 4095-byte last record was rejected:"$'\n'"$(cat line4095.err)"$'\n'
elif [ "$(sed -n '1s/.*;//p' line4095.out | wc -c)" -ne $((fill + 1)) ]; then
	fail+="a 4095-byte last record lost part of its label"$'\n'
fi

# ... and so may a 4095-character record that is still followed by a newline
printf '%s%s\n' "$prefix" "$lastline" > line4095nl.cpt
if ! gmt makecpt -Cline4095nl.cpt > line4095nl.out 2> line4095nl.err; then
	fail+="a 4095-byte record followed by a newline was rejected:"$'\n'"$(cat line4095nl.err)"$'\n'
elif [ "$(sed -n '1s/.*;//p' line4095nl.out | wc -c)" -ne $((fill + 1)) ]; then
	fail+="a 4095-byte record followed by a newline lost part of its label"$'\n'
fi

# Windows line endings: the CR of a CRLF pair must not count against the limit
printf '0 0/0/0 1 255/255/255 ;crlf label\r\n1 255/255/255 2 0/0/0\r\n' > crlf.cpt
if ! gmt makecpt -Ccrlf.cpt > crlf.out 2> crlf.err; then
	fail+="a CPT with CRLF line endings did not read:"$'\n'"$(cat crlf.err)"$'\n'
elif [ "$(cut -d';' -f2 crlf.out | head -1)" != "crlf label" ]; then
	fail+="a CPT with CRLF line endings lost or changed its label"$'\n'
fi
printf '%s%s\r\n' "$prefix" "$lastline" > line4095crlf.cpt
if ! gmt makecpt -Cline4095crlf.cpt > line4095crlf.out 2> line4095crlf.err; then
	fail+="a 4095-byte CRLF record was rejected:"$'\n'"$(cat line4095crlf.err)"$'\n'
elif [ "$(sed -n '1s/.*;//p' line4095crlf.out | wc -c)" -ne $((fill + 1)) ]; then
	fail+="a 4095-byte CRLF record lost part of its label"$'\n'
fi

# A bare CR that is not followed by LF is record content and counts against the limit
printf '%s%s\r' "$prefix" "$lastline" > line4095cr.cpt
gmt makecpt -Cline4095cr.cpt > line4095cr.out 2> line4095cr.err
if ! grep -q "longer than 4095 characters" line4095cr.err; then
	fail+="a 4096-byte record with a bare CR was not reported as an error"$'\n'
fi
if [ -s line4095cr.out ]; then
	fail+="a 4096-byte record with a bare CR still produced a CPT"$'\n'
fi
printf '0 0/0/0 1 255/255/255 ;bare cr\r' > barecr.cpt
if ! gmt makecpt -Cbarecr.cpt > barecr.out 2> barecr.err; then
	fail+="a short record ending in a bare CR was rejected:"$'\n'"$(cat barecr.err)"$'\n'
elif [ "$(cut -d';' -f2 barecr.out | head -1)" != "bare cr" ]; then
	fail+="a short record ending in a bare CR changed its label"$'\n'
fi

# A physical line must fit in the record buffer instead of being split
longline=$(printf '%5000s' '' | tr ' ' 'F')
printf '0 0/0/0 1 255/255/255 ;%s\n1 255/255/255 2 0/0/0\n' "$longline" > longline.cpt
gmt makecpt -Clongline.cpt > longline.out 2> longline.err
if ! grep -q "longer than 4095 characters" longline.err; then
	fail+="a record longer than the line buffer was not reported as an error"$'\n'
fi
if [ -s longline.out ]; then
	fail+="a record longer than the line buffer still produced a CPT"$'\n'
fi

# A record that is exactly one byte too long must be rejected, not split
borderline=$(printf '%*s' $((4096 - ${#prefix})) '' | tr ' ' 'F')
printf '%s%s\n' "$prefix" "$borderline" > line4096.cpt
gmt makecpt -Cline4096.cpt > line4096.out 2> line4096.err
if ! grep -q "longer than 4095 characters" line4096.err; then
	fail+="a 4096-character record was not reported as an error"$'\n'
fi
if [ -s line4096.out ]; then
	fail+="a 4096-character record still produced a CPT"$'\n'
fi

# A NUL byte cannot be stored in a C string: the record must be rejected instead of
# letting the truncated prefix pass the checks
{ printf '0 0/0/0 1 255/255/255 ;ok\0hidden\n'; printf '1 255/255/255 2 0/0/0\n'; } > nulbyte.cpt
gmt makecpt -Cnulbyte.cpt > nulbyte.out 2> nulbyte.err
if ! grep -q "NUL byte" nulbyte.err; then
	fail+="a record with an embedded NUL byte was not reported as an error"$'\n'
fi
if [ -s nulbyte.out ]; then
	fail+="a record with an embedded NUL byte still produced a CPT"$'\n'
fi

# The same holds when the NUL byte is the last byte of the file
{ printf '0 0/0/0 1 255/255/255 ;ok\0'; } > nulbyteEOF.cpt
gmt makecpt -CnulbyteEOF.cpt > nulbyteEOF.out 2> nulbyteEOF.err
if ! grep -q "NUL byte" nulbyteEOF.err; then
	fail+="a trailing NUL byte at end of file was not reported as an error"$'\n'
fi
if [ -s nulbyteEOF.out ]; then
	fail+="a trailing NUL byte at end of file still produced a CPT"$'\n'
fi

# Individual fields can fit while their concatenated color does not
color25=$(printf '%025d' 1)
printf '0 %s %s %s 1 255 255 255\n1 0 0 0 2 255 255 255\n' "$color25" "$color25" "$color25" > longcolor.cpt
gmt makecpt -Clongcolor.cpt > longcolor.out 2> longcolor.err
if ! grep -q "Color specification" longcolor.err; then
	fail+="a concatenated color longer than 63 characters was not reported as an error"$'\n'
fi
if [ -s longcolor.out ]; then
	fail+="a concatenated color longer than 63 characters still produced a CPT"$'\n'
fi

# Both sides of the RANGE header are parsed into the same fixed-size buffers
rangeL80=$(printf '%80s' '' | tr ' ' 'D')
rangeR80=$(printf '%80s' '' | tr ' ' 'E')
printf 'RANGE = %s/1\n0 0/0/0 1 255/255/255\n1 255/255/255 2 0/0/0\n' "$rangeL80" > rangeL80.cpt
printf 'RANGE = 0/%s\n0 0/0/0 1 255/255/255\n1 255/255/255 2 0/0/0\n' "$rangeR80" > rangeR80.cpt
for f in rangeL80 rangeR80; do
	gmt makecpt -C${f}.cpt > ${f}.out 2> ${f}.err
	if ! grep -q "Could not parse RANGE" ${f}.err; then
		fail+="an over-long RANGE value in ${f}.cpt was not reported as an error"$'\n'
	fi
	if [ -s ${f}.out ]; then
		fail+="an over-long RANGE value in ${f}.cpt still produced a CPT"$'\n'
	fi
done

# A blank before the right value is still valid and must not change the result
printf 'RANGE = 0/ 1\n0 0/0/0 1 255/255/255\n1 255/255/255 2 0/0/0\n' > rangeblank.cpt
printf 'RANGE = 0/1\n0 0/0/0 1 255/255/255\n1 255/255/255 2 0/0/0\n' > rangeplain.cpt
if ! gmt makecpt -Crangeblank.cpt > rangeblank.out 2> rangeblank.err; then
	fail+="a blank before the RANGE right value broke the CPT:"$'\n'"$(cat rangeblank.err)"$'\n'
elif ! gmt makecpt -Crangeplain.cpt > rangeplain.out 2> rangeplain.err; then
	fail+="a plain RANGE did not read:"$'\n'"$(cat rangeplain.err)"$'\n'
elif [ ! -s rangeblank.out ] || [ ! -s rangeplain.out ]; then
	fail+="RANGE test CPTs produced no output"$'\n'
elif ! cmp -s rangeblank.out rangeplain.out; then
	fail+="a blank before the RANGE right value changed the result"$'\n'
fi
# Make sure the comparison above cannot pass because RANGE was ignored altogether
printf '0 0/0/0 1 255/255/255\n1 255/255/255 2 0/0/0\n' > rangenone.cpt
gmt makecpt -Crangenone.cpt > rangenone.out 2> rangenone.err
if [ ! -s rangenone.out ]; then
	fail+="could not read the CPT without RANGE:"$'\n'"$(cat rangenone.err)"$'\n'
elif cmp -s rangeplain.out rangenone.out; then
	fail+="the RANGE header did not change the result"$'\n'
fi

# A missing side is not a valid RANGE
printf 'RANGE = /1\n0 0/0/0 1 255/255/255\n1 255/255/255 2 0/0/0\n' > rangeemptyL.cpt
printf 'RANGE = 0/\n0 0/0/0 1 255/255/255\n1 255/255/255 2 0/0/0\n' > rangeemptyR.cpt
for f in rangeemptyL rangeemptyR; do
	gmt makecpt -C${f}.cpt > ${f}.out 2> ${f}.err
	if ! grep -q "Could not parse RANGE" ${f}.err; then
		fail+="the incomplete RANGE value in ${f}.cpt was accepted"$'\n'
	fi
	if [ -s ${f}.out ]; then
		fail+="the incomplete RANGE value in ${f}.cpt still produced a CPT"$'\n'
	fi
done

printf '%s' "$fail" > fail
