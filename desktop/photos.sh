#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-or-later
# The photos for the desktop and the screensaver: too big for this repository, so they come from Wikimedia Commons (all CC0).
#   desktop/photos.sh FOLDER   ->  FOLDER/NAME.jpg, 3840x2160 each. Needs curl, ImageMagick and an sRGB profile (Debian: libgs-common).
set -e
to=${1:?folder}; here=$(dirname "$0"); srgb=${SRGB:-/usr/share/color/icc/ghostscript/srgb.icc}
mkdir -p "$to"; tmp=$(mktemp -d); trap 'rm -r "$tmp"' EXIT
tab=$(printf '\t')
grep -v '^#' "$here/photos.tsv" | while IFS="$tab" read -r name part _title url; do
	[ -e "$to/$name.jpg" ] && continue
	curl -fsS -A hingeboard-photos/1.0 -o "$tmp/$name.jpg" "$url"
	# some are in a wide colour space: to sRGB before the profile goes, or they turn gray
	convert "$tmp/$name.jpg" -profile "$srgb" -resize '3840x2160^' -gravity "$part" -extent 3840x2160 -strip -quality 90 "$to/$name.jpg"
	sleep 1 # the server asks for a gentle pace
done
