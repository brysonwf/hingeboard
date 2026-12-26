# SPDX-License-Identifier: GPL-2.0-or-later
"""The phone's lenses through libcamera: a live picture, full-size photos, videos with sound, focus and light."""
import gc
import os
import time

import gi

gi.require_version("Gst", "1.0")
from gi.repository import GLib, Gst  # noqa: E402

from . import device, zoom  # noqa: E402
from .files import save  # noqa: E402
from .focus import LONGEST, Focus, window  # noqa: E402

LENSES, FULL, LIGHT = device.read()
LIVE = {"photo": (1920, 1440), "video": (1920, 1080)}
SETTLE = 9                                  # frames of a full-size picture before the one that is kept: noise goes down
BACK_TO_MIDDLE = 6                          # seconds after a tap
DARK = 70                                   # of 255
TURN = "/run/camera-turn"                   # how the phone lies (hingeboard-panels); not there: upright, in the hand


def turned(lens):
    """How far the sensor's picture has to be turned to the right to stand upright on the screen."""
    try:
        with open(TURN) as f:
            phone = int(f.read())
    except (OSError, ValueError):
        phone = 0
    back, stands = LENSES[lens].back, LENSES[lens].stands
    return (stands - phone if back else stands + phone) % 360


def side(back):
    """The lens a side starts with: "main", or the first one there; None if that side has none."""
    names = [n for n, lens in LENSES.items() if lens.back == back]
    return "main" if "main" in names else names[0] if names else None


def zooms(back):
    """The lenses of a side with the numbers on their buttons."""
    return {n: float(lens.text) for n, lens in LENSES.items() if lens.back == back}


def folder():
    path = os.path.join(GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES)
                        or os.path.join(GLib.get_home_dir(), "Pictures"), "Camera")
    os.makedirs(path, exist_ok=True)
    return path


def newest():
    """The last photo or video, or None."""
    files = [os.path.join(folder(), n) for n in os.listdir(folder()) if n.endswith((".jpg", ".mp4"))]
    return max(files, key=os.path.getmtime, default=None)


def named(kind):
    start = os.path.join(folder(), time.strftime(("IMG" if kind == "jpg" else "VID") + "_%Y%m%d_%H%M%S"))
    path, n = f"{start}.{kind}", 1
    while os.path.exists(path):
        path, n = f"{start}_{n}.{kind}", n + 1
    return path


class Camera:
    def __init__(self, show, failed):
        """show(paintable): a new live picture; failed(text): it does not run."""
        self.show, self.failed = show, failed
        self.lens, self.mode, self.pipe, self.light, self.video = side(True) or side(False), "photo", None, False, None
        self.taps, self.sharp, self.asked, self.run = 0, Focus(), False, 0        # run: which picture this is
        self.times = 1                                                      # of the lens's own picture: pinched

    # live picture

    def start(self, lens=None, mode=None, more=""):
        self.stop()
        if lens or mode:
            self.times = 1
        self.lens, self.mode = lens or self.lens, mode or self.mode
        width, height = LIVE[self.mode]
        self.pipe = self._launch(width, height, "tee name=t ! queue leaky=downstream max-size-buffers=1 "
                                                "! gtk4paintablesink name=sink sync=false " + more)
        self.show(self.pipe.get_by_name("sink").get_property("paintable"))
        self.pipe.set_state(Gst.State.PLAYING)
        if LENSES[self.lens].focus:
            self.sharp.anew()
            GLib.timeout_add(60, self._watch, self.run)

    def _watch(self, run):
        """Follows the lens while this live picture runs."""
        if not self.pipe or self.run != run:
            return False
        self.sharp.see(self.pipe.get_by_name("lens").get_property("lens-position"))
        return True

    def _launch(self, width, height, rest):
        # the still role offers every size of the sensor, the default one only those of its fastest mode
        pipe = Gst.parse_launch(f"libcamerasrc name=lens src::stream-role=still-capture ! video/x-raw,format=RGBx,"
                                f"width={width},height={height},framerate=30/1 ! {rest}")
        if LENSES[self.lens].camera:
            pipe.get_by_name("lens").set_property("camera-name", LENSES[self.lens].camera)
        bus = pipe.get_bus()
        bus.add_signal_watch()
        bus.connect("message::error", self._error)
        return pipe

    def _error(self, bus, message):
        if self.pipe and bus == self.pipe.get_bus():
            error, about = message.parse_error()
            print("camera:", error.message, about)
            self.stop()
            self.failed("Another program has the camera")

    def stop(self):
        self.run += 1
        if self.video:                                                      # closed in the middle of a video: it is kept
            self.video = None
            self.pipe.send_event(Gst.Event.new_eos())
            self.pipe.get_bus().timed_pop_filtered(4 * Gst.SECOND, Gst.MessageType.EOS)
        if self.pipe:
            bus = self.pipe.get_bus()
            bus.remove_signal_watch()
            bus.disconnect_by_func(self._error)
            self.pipe.set_state(Gst.State.NULL)
            # The old picture has to be gone before a new one starts: libcamera's GStreamer part goes on listening to the
            # camera until then, and falls over the new one's frames.
            self.pipe = None
            gc.collect()

    # zoom

    def number(self):
        """What the picture shows now, as on the buttons."""
        return float(LENSES[self.lens].text) * self.times

    def zoom_to(self, number):
        """While the fingers pinch: only this lens's picture; it cannot show more than all of it."""
        self.times = min(max(number / float(LENSES[self.lens].text), 1), zoom.MOST)

    def zoom_end(self, number):
        """The fingers are off: the best lens for it takes over. True if that is another one."""
        side = zooms(LENSES[self.lens].back)
        least, most = zoom.limits(float(LENSES[self.lens].text), side.values())
        number = min(max(number, least), most)
        best = zoom.lens_for(number, side)
        other = best != self.lens
        if other:
            self.start(lens=best)
        self.zoom_to(number)
        return other

    # focus and light

    def focus(self, spot):
        """Look for the focus at this spot of the picture; some seconds later the middle counts again, for the next change."""
        if self.pipe and LENSES[self.lens].focus:
            self.sharp.anew()
            self.taps += 1
            x, y, width, height = window(zoom.on_whole(spot, self.times), *LIVE[self.mode])
            lens = self.pipe.get_by_name("lens")
            # the driver looks anew only for a window it does not have yet: the same spot twice is one pixel less wide
            Gst.util_set_object_arg(lens, "af-windows", f"<<{x},{y},{width - self.taps % 2},{height}>>")
            lens.set_property("af-metering", 1)
            GLib.timeout_add_seconds(BACK_TO_MIDDLE, self._middle, self.run, self.taps)

    def _middle(self, run, taps):
        if self.pipe and (run, taps) == (self.run, self.taps):
            self.pipe.get_by_name("lens").set_property("af-metering", 0)
        return False

    def torch(self, on):
        self.light = on
        if not LIGHT:
            return
        try:
            with open(LIGHT, "w") as f:
                f.write("255" if on and LENSES[self.lens].back else "0")
        except OSError as problem:
            print("camera: no light:", problem)

    def dark(self):
        """The live picture is dark although the camera brightens it as far as it can: the automatic flash is for that."""
        sample = self.pipe and self.pipe.get_by_name("sink").get_property("last-sample")
        if not sample:
            return False
        buffer = sample.get_buffer()
        some = buffer.extract_dup(0, buffer.get_size())[1::4 * 997]         # green, of every 997th pixel
        return sum(some) / len(some) < DARK

    # photos

    def when_sharp(self, act):
        """act(), as soon as the lens has found the focus. A second press while it looks changes nothing."""
        if self.asked:
            return
        run, until = self.run, time.monotonic() + LONGEST

        def look():
            same = self.pipe and self.run == run
            if same and LENSES[self.lens].focus and not self.sharp.found() and time.monotonic() < until:
                return True
            self.asked = False
            if same:
                act()
            return False

        self.asked = True
        if look():
            GLib.timeout_add(60, look)

    def photo(self, light, done):
        """A full-size photo: the live picture stands still for a moment. done(path or None)"""
        place = self.sharp.at if LENSES[self.lens].focus else None
        self.stop()
        if light:
            self.torch(True)
        turn, frames, path, times = turned(self.lens), [0], named("jpg"), self.times
        pipe = self.pipe = self._launch(*FULL, "queue leaky=downstream max-size-buffers=1 ! videoconvert n-threads=4 "
                                               "! video/x-raw,format=RGB ! appsink name=out emit-signals=true sync=false "
                                               "max-buffers=1 drop=true")

        def sample(sink):
            taken = sink.emit("pull-sample")
            frames[0] += 1
            if frames[0] == SETTLE + (12 if light else 0):
                GLib.idle_add(finish, taken)
            return Gst.FlowReturn.OK

        def finish(taken):
            nonlocal pipe
            ours, pipe = self.pipe is pipe, None                            # or it would keep itself alive, see stop()
            if not ours:
                return
            self.stop()
            if light:
                self.torch(False)
            self.start()
            GLib.Thread.new("photo", lambda: GLib.idle_add(done, save(taken, turn, path, times)))

        if place is not None:                                               # the lens goes straight to where it was
            pipe.get_by_name("lens").set_property("af-mode", 0)
            pipe.get_by_name("lens").set_property("lens-position", place)
        pipe.get_by_name("out").connect("new-sample", sample)
        pipe.set_state(Gst.State.PLAYING)

    # videos

    def record(self):
        """The picture starts anew with a recorder on it: the hardware encodes, the turn is a note in the file."""
        path, (width, height) = named("mp4"), LIVE[self.mode]
        left, top, w, h = zoom.part(self.times, width, height)
        crop = f"! videocrop left={left} right={width - w - left} top={top} bottom={height - h - top} " if self.times > 1 else ""
        self.start(more="t. ! queue max-size-buffers=10 max-size-time=0 max-size-bytes=0 " + crop + "! videoconvert n-threads=4 "
                   "! video/x-raw,format=NV12 ! v4l2h264enc extra-controls=c,video_bitrate=12000000 "
                   "! video/x-h264,level=(string)4.1 ! h264parse ! queue max-size-time=3000000000 ! mux. "
                   "pulsesrc ! queue ! audioconvert ! audioresample ! audio/x-raw,rate=48000,channels=1 "
                   "! voaacenc bitrate=96000 ! aacparse ! queue max-size-time=3000000000 ! mux. "
                   f"mp4mux name=mux ! filesink location=\"{path}\" async=false")
        tags = Gst.TagList.new_empty()
        tags.add_value(Gst.TagMergeMode.REPLACE, Gst.TAG_IMAGE_ORIENTATION, f"rotate-{turned(self.lens)}")
        self.pipe.get_by_name("mux").merge_tags(tags, Gst.TagMergeMode.REPLACE)
        self.video = path

    def record_end(self, done=lambda _path: None):
        """Ends the file properly, then the picture goes on without the recorder."""
        path, self.video = self.video, None
        self.pipe.send_event(Gst.Event.new_eos())
        ended = self.pipe.get_bus().timed_pop_filtered(4 * Gst.SECOND, Gst.MessageType.EOS | Gst.MessageType.ERROR)
        good = ended and ended.type == Gst.MessageType.EOS
        self.start()
        done(path if good else None)
