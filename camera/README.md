# The Camera app

`hingeboard-photo` (GTK 4, libcamera through GStreamer), laid out like a phone's camera: upright with the shutter at the
bottom, sideways on the desk with it at the right. Opens from the app menu, on the phone's own panel next to its lens.

- 0.6 / 1 / 2: the wide, normal and zoom lens on the back; one button turns to the front one and back.
- Photos are full size (4000 x 3000), upright, in `Pictures/Camera`; videos 1080p at 30 with sound, encoded by the chip.
- Flash off, by itself (dark) or on; for a video it stays on. Self-timer 3 or 10 s. A tap focuses on that spot (needs our libcamera patches 0018 and 0019).
- The shutter waits until the live picture is sharp (2.5 s at most), and the photo keeps that focus.
- Shutter also with the volume keys, Space or Return. The round picture opens the last photo or video.

| File | What |
|---|---|
| `hbphoto/camera.py` | the lenses, live picture, photo, video, focus, light |
| `hbphoto/window.py`, `picture.py` | the screen; the live picture and the focus ring |
| `hbphoto/focus.py` | when the live picture is sharp, and where its lens stands |
| `hbphoto/zoom.py` | pinch to zoom: which lens, how much of its picture |
| `hbphoto/files.py` | saving, and the little pictures |
| `hbphoto/device.py` | reads the device file |
| `hbphoto/drawings.py` | the icons and colors |

The lenses, the light and the photo size come from the phone's device file (`device/README.md`). Not there yet: portrait and night modes. The 0.6 and 1 lens need libcamera's
`simple-largest-size-of-merged-ranges` fix for photos above 2 megapixels on the wide one.
Tests without a camera: `python3 camera/test/test_camera.py`.
