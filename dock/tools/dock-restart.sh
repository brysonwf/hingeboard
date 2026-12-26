#!/bin/sh
# root on the phone: start the dock again as the desktop's user, with the desktop's environment, in the desktop's own
# service. For after a kill: the dock ends cleanly on SIGTERM, and hingeboard-mate's loop only restarts one that failed.
M=$(pgrep -u duo -x marco | head -1); [ -n "$M" ] || { echo "no desktop"; exit 1; }
pgrep -u duo -f "hingeboard-doc[k]" > /dev/null && { echo "already running"; exit 0; }
KEEP='^(DISPLAY|XAUTHORITY|DBUS_SESSION_BUS_ADDRESS|XDG_[A-Z_]+|HOME|USER|LOGNAME|PATH|LANG|LC_[A-Z_]+'
KEEP="$KEEP|GTK_[A-Z_0-9]+|GDK_[A-Z_]+|QT_[A-Z_]+|WAYLAND_DISPLAY|HINGEBOARD_[A-Z_]+)="
env -i $(tr '\0' '\n' < /proc/"$M"/environ | grep -E "$KEEP" | grep -v ' ') \
	setsid setpriv --reuid duo --regid duo --init-groups nohup /usr/bin/hingeboard-dock > /dev/null 2>&1 &
sleep 2
P=$(pgrep -u duo -f "hingeboard-doc[k]" | head -1); [ -n "$P" ] || { echo "did not start"; exit 1; }
echo "$P" > /sys/fs/cgroup/system.slice/hingeboard-mate.service/cgroup.procs
echo "dock pid $P in $(cut -d: -f3 /proc/"$P"/cgroup)"
