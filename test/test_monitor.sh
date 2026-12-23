#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-or-later
# session/hingeboard-monitor against a fake /sys: a short monitor drop must not close the desktop. Run: sh test/test_monitor.sh
R=$(mktemp -d); mkdir -p $R/bin $R/drm/card0-DP-1; T=$R/m.sh
sed "s#/sys/class/drm#$R/drm#g; s#/run/hingeboard-monitor#$R/state#; s#KEEP=20#KEEP=\${KEEP:-6}#; s#sleep 3; do#sleep 0.3; do#" \
	"$(dirname "$0")/../session/hingeboard-monitor" > "$T"
printf '#!/bin/sh\necho "$1" >> %s/calls\n' $R > $R/bin/systemctl; chmod +x $R/bin/systemctl; export PATH=$R/bin:$PATH
S=$R/drm/card0-DP-1/status; f=0
t() { got=$(tr '\n' ' ' < $R/calls 2>/dev/null); [ "$got" = "$2" ] && echo "ok $1" || { echo "FAIL $1: got '$got' want '$2'"; f=1; }; : > $R/calls; }
echo connected > $S; sh $T; t "plugged in" "start "
sh $T; t "nothing changed" ""
echo disconnected > $S; (sleep 1.5; echo connected > $S) & sh $T; wait; t "gone for a moment" "kill "
echo disconnected > $S; sh $T; t "gone for good" "stop "
echo connected > $S; (sleep 0.1; echo disconnected > $S; sleep 1; echo connected > $S) & sh $T; wait; sh $T; t "a flicker at plug-in" "start "
exit $f
