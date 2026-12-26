#!/bin/sh
# packaging/hingeboard-openduo: adds what is missing, keeps the owner's values. Run: sh test/test_openduo.sh
R=$(mktemp -d); S="$(dirname "$0")/../packaging/hingeboard-openduo"; f=0
t() { [ "$2" = "$3" ] && echo "ok $1" || { echo "FAIL $1: got '$2' want '$3'"; f=1; }; }
echo "x external_scale external_pointer animations y" > "$R/wc"
printf 'scale = 2.5\n# animations = on\nexternal_scale = 2' > "$R/c"
sh "$S" "$R/c" "$R/wc" > /dev/null
t "added, kept, unknown left out" "$(grep -v '^#' "$R/c" | tr '\n' ';')" "scale = 2.5;external_scale = 2;external_pointer = display;animations = off;"
cp "$R/c" "$R/c2"; sh "$S" "$R/c" "$R/wc" > /dev/null; t "a second time changes nothing" "$(cmp "$R/c" "$R/c2" && echo same)" same
sh "$S" "$R/none" "$R/wc"; t "no OpenDuo: nothing" "$? $(ls "$R/none" 2> /dev/null)" "0 "
rm -r "$R"; exit $f
