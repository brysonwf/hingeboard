#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-or-later
# session/hingeboard-monitor against a fake /sys: moving the cable must not close the desktop. Run: sh test/test_monitor.sh
R=$(mktemp -d); mkdir -p $R/bin $R/drm/card0-DP-1; T=$R/m.sh
sed "s#/sys/class/drm#$R/drm#g; s#/run/hingeboard-monitor#$R/state#; s#KEEP=10#KEEP=\${KEEP:-6}#; s#ASIDE=10#ASIDE=1#;\
s#sleep 3; do#sleep 0.3; do#; s#sleep 2; done#sleep 0.1; done#" \
	"$(dirname "$0")/../session/hingeboard-monitor" > "$T"
# writes down what was asked, in order; the desktop runs from its first start on
cat > $R/bin/systemctl <<'END'
#!/bin/sh
case "$*" in
is-active*) [ -e "$FAKE/up" ]; exit ;;
"stop hingeboard-close.timer" | "show "*) exit ;;
"start hingeboard-desk") touch "$FAKE/up"; echo start ;;
"kill -s "*) echo "$3" ;;
*) echo "$1" ;;
esac >> "$FAKE/calls"
END
cat > $R/bin/duoctl <<'END'
#!/bin/sh
[ "$1" != get_outputs ] || { echo '"name": "DP-1"'; exit; }
[ "$1" != get_state ] || { w=$(cat "$FAKE/window")
	echo "{\"ok\": {\"windows\": [{\"app_id\": \"org.freedesktop.Xwayland\", \"w\": ${w%x*}, \"h\": ${w#*x}}]}}"; exit; }
[ "$1" != activate_window ] || cat "$FAKE"/drm/card0-DP-1/modes > "$FAKE/window"
echo "${1%%_*}" >> "$FAKE/calls"
END
printf '#!/bin/sh\necho later >> "$FAKE/calls"\n' > $R/bin/systemd-run
printf '#!/bin/sh\necho pointer >> "$FAKE/calls"\n' > $R/bin/hingeboard-warp
chmod +x $R/bin/*; export FAKE=$R PATH=$R/bin:$PATH
S=$R/drm/card0-DP-1/status; f=0; M=$R/drm/card0-DP-1/modes; echo 3840x2160 > $M; cp $M $R/window
t() { got=$(uniq $R/calls 2>/dev/null | tr '\n' ' '); [ "$got" = "$2" ] && echo "ok $1" || { echo "FAIL $1: got '$got' want '$2'"; f=1; }; : > $R/calls; }
echo connected > $S; sh $T; t "plugged in" "start "
sh $T; t "nothing changed" ""
echo disconnected > $S; (sleep 1.5; echo connected > $S) & sh $T; wait; t "gone for a moment" "minimize activate USR1 pointer "
echo disconnected > $S; sh $T; t "gone: a phone, the desktop waits" "minimize stop USR2 minimize later minimize "
echo connected > $S; sh $T; t "back: the same desktop" "start activate USR1 "
echo disconnected > $S; sh $T; rm $R/up; : > $R/calls; echo connected > $S; sh $T; t "back after it was closed: a new one" "start "
echo disconnected > $S; rm $R/up; sh $T; t "no desktop to keep" "minimize stop "
echo connected > $S; (sleep 0.1; echo disconnected > $S; sleep 1; echo connected > $S) & sh $T; wait; sh $T; t "a flicker at plug-in" "start "
echo 538x757 > $R/window; sh $T; t "a second away: small as the panel, made big again" "activate USR1 "
echo 1920x1080 > $M; sh $T; t "the link stepped down: the desktop at the new size" "activate USR1 "
sh $T; t "it fits: left alone" ""
echo disconnected > $S; rm "$R/state"; sh $T; t "a start without a monitor: the window buttons are looked at" "later "
sh $T; t "only once" ""
echo connected > $S; sh $T; : > $R/calls
echo 1024x768 > $M; sh $T; t "the plug's bad side: left alone" ""
rm -r "$R"
exit $f
