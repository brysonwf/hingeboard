# SPDX-License-Identifier: GPL-2.0-or-later
"""Photos and videos as files, and little pictures of them."""
import gi

gi.require_version("Gst", "1.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf, GLib, Gst  # noqa: E402

from .zoom import part  # noqa: E402


def pixbuf(sample):
    caps, buffer = sample.get_caps().get_structure(0), sample.get_buffer()
    width, height = caps.get_value("width"), caps.get_value("height")
    data = GLib.Bytes.new(buffer.extract_dup(0, buffer.get_size()))
    row = data.get_size() // height
    return GdkPixbuf.Pixbuf.new_from_bytes(data, GdkPixbuf.Colorspace.RGB, False, 8, width, height, row)


def save(sample, turn, path, times=1):
    """The frame, or its middle when zoomed in, as a JPEG, upright. The path, or None."""
    picture = pixbuf(sample)
    if times > 1:
        picture = picture.new_subpixbuf(*part(times, picture.get_width(), picture.get_height()))
    picture = picture.rotate_simple({0: 0, 90: 270, 180: 180, 270: 90}[turn])          # it counts to the left
    try:
        picture.savev(path, "jpeg", ["quality"], ["93"])
    except GLib.Error as problem:
        print("camera: not saved:", problem.message)
        return None
    return path


def first_frame(path):
    """A video's first frame, upright, as a picture; or None."""
    pipe = Gst.parse_launch("uridecodebin name=file force-sw-decoders=true ! videoflip video-direction=auto "
                            "! videoconvert ! videoscale ! video/x-raw,format=RGB,width=[1,640],pixel-aspect-ratio=1/1 "
                            "! appsink name=out sync=false")
    pipe.get_by_name("file").set_property("uri", GLib.filename_to_uri(path))
    pipe.set_state(Gst.State.PAUSED)
    sample = pipe.get_by_name("out").emit("try-pull-preroll", 5 * Gst.SECOND)
    picture = pixbuf(sample).copy() if sample else None
    pipe.set_state(Gst.State.NULL)
    return picture


def thumbnail(path, size):
    """A square little picture of a photo or of a video's first frame, or None."""
    try:
        picture = first_frame(path) if path.endswith(".mp4") \
            else GdkPixbuf.Pixbuf.new_from_file_at_scale(path, size * 2, size * 2, True)
    except GLib.Error:
        return None
    if not picture:
        return None
    side = min(picture.get_width(), picture.get_height())
    square = picture.new_subpixbuf((picture.get_width() - side) // 2, (picture.get_height() - side) // 2, side, side)
    return square.scale_simple(size, size, GdkPixbuf.InterpType.BILINEAR)
