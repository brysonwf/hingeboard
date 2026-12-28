#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-or-later
# session/hingeboard-panels with stand-ins for Plasma and the program (not as root). Needs python3. Run: sh test/test_panels.sh
R=$(mktemp -d); f=0; mkdir "$R/bin" "$R/run"; export FAKE="$R" HB_RUN="$R/run" PATH="$R/bin:$PATH"
[ "$(id -u)" != 0 ] || { echo "run it as a user"; exit 1; }
trap 'kill $M 2> /dev/null; rm -rf "$R"' EXIT
t() { [ "$2" = "$3" ] && echo "ok $1" || { echo "FAIL $1: got '$2' want '$3'"; f=1; }; }
printf 'HB_USER=me HB_UID=0 HB_HOME=/tmp PAD_OUTPUT=A PAD_TOUCH="T A" KEYS_OUTPUT=B KEYS_TOUCH="T B"\n' > "$R/user"
sed "s#/usr/lib/hingeboard/hingeboard-user#$R/user#; s#/sys/class/udc#$R/udc#g; s#-le 60#-le 3#; \
s#/sys/class/video4linux#$R/v4l#g" "$(dirname "$0")/../session/hingeboard-panels" > "$R/p.sh"
cat > "$R/bin/hingeboard" <<'END'
#!/bin/sh
echo "$HINGEBOARD_ROLE $* [$HINGEBOARD_TOUCH$HINGEBOARD_KEYS_TOUCH] $WAYLAND_DISPLAY" >> "$FAKE/calls"
echo $$ >> "$FAKE/pids"
exec sleep 60
END
printf '#!/bin/sh\necho "kwin $*" >> "$FAKE/calls"\n' > "$R/bin/hingeboard-kwin"
printf '#!/bin/sh\necho "camera $*" >> "$FAKE/calls"; echo $$ >> "$FAKE/pids"; exec sleep 60\n' > "$R/bin/hingeboard-camera"
mkdir -p "$R/v4l/video0/device/power" "$R/camss"; ln -s "$R/camss" "$R/v4l/video0/device/driver"
CAM=$R/v4l/video0/device/power/runtime_status; echo suspended > "$CAM"
printf '#!/bin/sh\ncat "$FAKE/kwin" 2> /dev/null\n' > "$R/bin/pgrep"
chmod +x "$R"/bin/*
calls() { sort "$R/calls" 2> /dev/null | tr '\n' ';'; : > "$R/calls"; }
alive() { n=0; while read -r p; do kill -0 "$p" 2> /dev/null && n=$((n + 1)); done < "$R/pids"; echo $n; }
BOTH=" --output B --rotate 90 [T B] wayland-0;kwin A T A B T B;trackpad --trackpad --output A --rotate 90 [T A] wayland-0;"

sh "$R/p.sh" desk > "$R/log"; t "no Plasma: an end, not a wait for ever" "$? $(calls)" "1 "
python3 -c 'import socket,sys; socket.socket(socket.AF_UNIX).bind(sys.argv[1])' "$R/run/wayland-0"; echo 11 > "$R/kwin"
sh "$R/p.sh" desk & M=$!
sleep 1.5; t "keyboard and trackpad, each on its panel" "$(calls)" "$BOTH"
kill $M; wait $M; t "stopped: both windows gone" "$? $(alive)" "0 0"
sh "$R/p.sh" desk & M=$!
sleep 1.5; calls > /dev/null; kill "$(tail -1 "$R/pids")"; wait $M; t "one closed by hand: both end" "$? $(alive) $(calls)" "0 0 "
sh "$R/p.sh" desk & M=$!
sleep 1.5; calls > /dev/null; echo 12 > "$R/kwin"; kill "$(tail -1 "$R/pids")"; sleep 4
t "Plasma started anew: they come back" "$(alive) $(calls)" "2 $BOTH"
kill $M; wait $M
sh "$R/p.sh" desk & M=$!
sleep 1.5; calls > /dev/null; echo active > "$CAM"; sleep 1.5
t "a camera runs: its picture on the keyboard's panel" "$(calls)" "camera B;"
kill $M; wait $M; t "stopped: the picture goes too" "$(alive)" 0; echo suspended > "$CAM"
sh "$R/p.sh" pad & M=$!
sleep 1.5; t "one panel as a trackpad" "$(calls)" "trackpad --trackpad --output B --rotate 0 [T B] wayland-0;"
mkdir "$R/run/hingeboard-desk"; wait $M; t "it makes room for the desk" "$? $(alive)" "0 0"
exit $f
