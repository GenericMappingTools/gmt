#!/usr/bin/env bash
#
# Test grdsample of an in-memory grid matrix when -I uses the +n (number of nodes) modifier.
# See https://github.com/GenericMappingTools/pygmt/issues/5044.
cat << EOF > answer.txt
11 11 2 1 -20 20
EOF
testapi_grdsample_matrix > results.txt
diff -q --strip-trailing-cr results.txt answer.txt > fail
