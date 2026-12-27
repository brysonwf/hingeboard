#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-or-later
# hingeboard-panels tidy: takes back only Hingeboard's own window buttons, and not while a monitor's desk runs. Run: sh test/test_tidy.sh
R=$(mktemp -d); f=0
t() { [ "$2" = "$3" ] && echo "ok $1" || { echo "FAIL $1: got '$2' want '$3'"; f=1; }; }
printf 'HB_UID=1 HB_USER=x HB_HOME=/x\n' > "$R/user"
sed "s#/usr/lib/hingeboard/hingeboard-user#$R/user#; s#/run/hingeboard-panels#$R/desk#g; s#\[ ! -S [^]]*\]#false#" \
	"$(dirname "$0")/../session/hingeboard-panels" > "$R/p"
printf '#!/bin/sh\nshift 3; exec "$@"\n' > "$R/setpriv"
printf '#!/bin/sh\n[ "$1" = get ] && cat "%s/now" || echo "$1" >> "%s/calls"\n' "$R" "$R" > "$R/gsettings"
chmod +x "$R/setpriv" "$R/gsettings"; PATH=$R:$PATH
run() { : > "$R/calls"; echo "$1" > "$R/now"; sh "$R/p" tidy; cat "$R/calls"; }
t "ours, left over: back to the phone's" "$(run "':minimize,maximize,close'")" reset
t "the owner's own: stays" "$(run "'close:'")" ""
mkdir "$R/desk"; t "a monitor's desk runs: stays" "$(run "':minimize,maximize,close'")" ""
rm -r "$R"; exit $f
