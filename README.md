# VirtualMouse

Control your mouse pointer with one hand in front of a webcam.
[MediaPipe Hand Landmarker](https://ai.google.dev/edge/mediapipe/solutions/vision/hand_landmarker)
finds 21 points on your hand every frame, and a small gesture state machine
turns them into pointer moves, clicks, drags and scrolling.

## Gestures

| Gesture | Action |
|---|---|
| Index finger up | Move the pointer |
| Tap thumb to index fingertip | Left click (tap twice fast for a double click) |
| Hold thumb to index fingertip | Drag, release the pinch to drop |
| Tap thumb to middle fingertip | Right click |
| Index + middle up (V), move hand up/down | Scroll |
| Fist, open palm, or no hand | Nothing (reposition your hand freely) |

Keys in the preview window: `p` pause/resume, `q` or `Esc` quit.

## Install and run

Needs Python 3.10+ and a webcam.

```bash
git clone https://github.com/nezakoo/VirtualMouse.git
cd VirtualMouse
python -m venv .venv && source .venv/bin/activate
pip install -e .
virtualmouse
```

The first run downloads the hand model (~8 MB) to `~/.cache/virtualmouse/`.

On macOS, allow your terminal app in System Settings > Privacy & Security
under both **Camera** and **Accessibility**, then restart the terminal.

### Options

```
virtualmouse --camera 1          # pick a camera (default: first one with a picture)
virtualmouse --monitor 1         # drive the second monitor
virtualmouse --margin 0.2        # smaller hand movements cover the whole screen
virtualmouse --smoothing 0.5     # steadier pointer, a bit more lag
virtualmouse --dry-run           # print gestures, don't touch the mouse
virtualmouse --no-preview        # no camera window (quit with Ctrl+C)
```

## How it works

```
webcam frame -> mirror -> MediaPipe HandLandmarker (VIDEO mode)
             -> GestureClassifier  (geometry on landmarks, pinch hysteresis)
             -> GestureMouse       (debounce, click/drag/scroll state machine)
             -> One Euro filter    (smooth pointer without lag)
             -> pynput / Quartz    (OS mouse events)
```

- **Pointer anchor** is the index knuckle, not the fingertip, so the pointer
  stays still while you pinch to click.
- **Finger state** compares fingertip and middle-joint distance to the wrist,
  so it works for either hand and any hand angle.
- **Pinches** are measured relative to hand size (works near or far from the
  camera), use separate on/off thresholds so clicks don't flicker, and only
  count when the finger reaches out, so a thumb resting on a curled finger
  is not a click.
- **Clicks fire on release** of a short pinch; a long pinch becomes a drag.
  On macOS double clicks carry the click count, so Finder and editors see them.
- **The active area** is the middle of the camera frame (`--margin`), so you
  can reach screen corners without your hand leaving the frame.

## Development

```bash
pip install -e '.[dev]'
pytest
ruff check .
```

Tests cover the gesture classifier, the click/drag/scroll state machine and
the filter with synthetic hand landmarks, so they run without a camera.

History: first written in 2021 on the old `mediapipe.solutions` API, rewritten
in 2026 on the MediaPipe Tasks API.
