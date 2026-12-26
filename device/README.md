# What belongs where

| Layer | Where | Holds |
|---|---|---|
| Drivers | OpenDuo (kernel, libcamera, duo-wc) | everything that talks to a chip; works without Hingeboard |
| The phone described | `device/<phone>/` here | names and paths only, no code |
| Desktop and apps | the rest of this repo | no chip, driver or bus names; works without knowing the phone, with fewer features |

They meet at: `device.ini` (which lens is which, the light, how "no picture" shows), `/run/camera-turn` (Hingeboard says
how the phone lies, libcamera reads it), duo-wc's `duoctl`, and `/etc/hingeboard.conf` (which panel is which).
A driver fix never goes into this repo, and a look or a button never into OpenDuo. `test/test_layers.sh` checks the first.
