#!/bin/sh
# The keyboard and trackpad name no chip, bus or driver: that belongs to the phone's drivers. Its panels: session/hingeboard-user.
cd "$(dirname "$0")/.." || exit 1
found=$(grep -rnE 'cci@|i2c-|imx[0-9]|/sys/module/|/dev/(i2c|spi|v4l-subdev)|/sys/kernel/debug|white:flash|video4linux/v4l-subdev' \
	src session/hingeboard-kwin session/hingeboard-warp session/hingeboard-panels session/hingeboard-camera \
	session/hingeboard-user packaging \
	--include='*' --exclude-dir=__pycache__ --exclude='*.patch' 2>/dev/null)
[ -z "$found" ] || { echo "hardware named:"; echo "$found"; exit 1; }
echo "ok: layers are separate"
