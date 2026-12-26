#!/bin/sh
# The desktop and the apps name no chip, bus or driver: that belongs into device/ or to OpenDuo (device/README.md).
cd "$(dirname "$0")/.." || exit 1
found=$(grep -rnE 'cci@|i2c-|imx[0-9]|/sys/module/|/dev/(i2c|spi|v4l-subdev)|/sys/kernel/debug|white:flash|video4linux/v4l-subdev' \
	camera dock desktop src session/hingeboard-camera session/hingeboard-notice session/hingeboard-panels \
	session/hingeboard-monitor session/hingeboard-mate session/hingeboard-dark session/hingeboard-user packaging \
	--include='*' --exclude-dir=__pycache__ --exclude='*.patch' 2>/dev/null)
[ -z "$found" ] || { echo "hardware outside device/:"; echo "$found"; exit 1; }
echo "ok: layers are separate"
