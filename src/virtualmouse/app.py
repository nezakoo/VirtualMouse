"""Webcam loop: camera -> MediaPipe hand landmarks -> gestures -> mouse."""

from __future__ import annotations

import argparse
import os
import sys
import time
import urllib.request
from pathlib import Path

MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/latest/hand_landmarker.task"
)

GESTURE_COLORS = {
    "none": (160, 160, 160),
    "move": (80, 200, 80),
    "pinch_left": (40, 120, 255),
    "pinch_right": (255, 120, 40),
    "scroll": (220, 60, 220),
}


def model_path() -> Path:
    cache = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "virtualmouse"
    path = cache / "hand_landmarker.task"
    if not path.exists():
        cache.mkdir(parents=True, exist_ok=True)
        print(f"Downloading the hand model to {path} ...", file=sys.stderr)
        tmp = path.with_suffix(".part")
        urllib.request.urlretrieve(MODEL_URL, tmp)
        tmp.replace(path)
    return path


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="virtualmouse", description=__doc__)
    p.add_argument("--camera", type=int, default=None,
                   help="camera index (default: first camera that shows a picture)")
    p.add_argument("--monitor", type=int, default=None, help="monitor index (default: primary)")
    p.add_argument("--margin", type=float, default=0.15, help="frame edge to ignore, 0-0.4 (default 0.15)")
    p.add_argument("--smoothing", type=float, default=1.0,
                   help="lower = smoother but laggier pointer (One Euro min cutoff, default 1.0)")
    p.add_argument("--scroll-speed", type=float, default=60.0)
    p.add_argument("--no-preview", action="store_true", help="don't show the camera window")
    p.add_argument("--dry-run", action="store_true", help="track and print gestures, don't touch the mouse")
    return p.parse_args(argv)


def open_camera(index: int | None):
    """Open the given camera, or the first one that sends a real (not black) picture.

    Macs often list an iPhone Continuity Camera or a virtual camera first, and
    those can open fine but send only black frames.
    """
    import cv2

    candidates = [index] if index is not None else range(5)
    for i in candidates:
        cap = cv2.VideoCapture(i)
        if not cap.isOpened():
            continue
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        for _ in range(30):  # cameras need a few frames to warm up
            ok, frame = cap.read()
            if ok and frame is not None and frame.mean() > 3:
                print(f"Using camera {i} ({frame.shape[1]}x{frame.shape[0]})", file=sys.stderr)
                return cap
        if index is not None:
            print(f"Camera {i} only sends black frames; using it anyway.", file=sys.stderr)
            return cap
        cap.release()
    return None


def pick_screen(index: int | None):
    from screeninfo import get_monitors

    from virtualmouse.controller import Screen

    monitors = get_monitors()
    if index is not None:
        m = monitors[index]
    else:
        m = next((m for m in monitors if m.is_primary), monitors[0])
    return Screen(m.x, m.y, m.width, m.height)


class PrintMouse:
    def move(self, x, y): pass
    def click(self, button, count): print(f"click {button} x{count}")
    def press(self, button): print(f"press {button}")
    def release(self, button): print(f"release {button}")
    def scroll(self, dy): print(f"scroll {dy}")


def draw(frame, landmarks, gesture, fps, margin):
    import cv2
    from mediapipe.tasks.python import vision

    h, w = frame.shape[:2]
    color = GESTURE_COLORS[gesture.value]
    x0, y0 = int(w * margin), int(h * margin)
    cv2.rectangle(frame, (x0, y0), (w - x0, h - y0), (90, 90, 90), 1)
    if landmarks:
        pts = [(int(lm.x * w), int(lm.y * h)) for lm in landmarks]
        for c in vision.HandLandmarksConnections.HAND_CONNECTIONS:
            cv2.line(frame, pts[c.start], pts[c.end], color, 2)
        for pt in pts:
            cv2.circle(frame, pt, 3, (255, 255, 255), -1)
    cv2.putText(frame, f"{gesture.value}  {fps:.0f} fps", (10, 30),
                cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)
    cv2.putText(frame, "q / Esc: quit   p: pause", (10, h - 12),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (220, 220, 220), 1)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    import cv2
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions, vision

    from virtualmouse.controller import GestureMouse, Settings
    from virtualmouse.gestures import Gesture, GestureClassifier, to_points

    cap = open_camera(args.camera)
    if cap is None:
        print("No camera with a picture found. On macOS, allow Camera access for your terminal "
              "in System Settings > Privacy & Security > Camera, or pass --camera N.", file=sys.stderr)
        return 1

    landmarker = vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=str(model_path())),
        running_mode=vision.RunningMode.VIDEO,
        num_hands=1,
        min_hand_detection_confidence=0.6,
        min_hand_presence_confidence=0.6,
        min_tracking_confidence=0.6,
    ))

    if args.dry_run:
        mouse = PrintMouse()
    else:
        from virtualmouse.mouse import PynputMouse
        mouse = PynputMouse()
    settings = Settings(margin=args.margin, min_cutoff=args.smoothing, scroll_speed=args.scroll_speed)
    gm = GestureMouse(mouse, pick_screen(args.monitor), settings)
    classifier = GestureClassifier()

    paused = False
    start = time.monotonic()
    last_ts = -1
    prev = start
    fps = 0.0
    last_printed = None
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                print("Camera stopped sending frames.", file=sys.stderr)
                return 1
            frame = cv2.flip(frame, 1)  # mirror, so moving right moves the pointer right
            h, w = frame.shape[:2]
            settings.aspect = w / h

            now = time.monotonic()
            ts = max(int((now - start) * 1000), last_ts + 1)  # VIDEO mode needs rising timestamps
            last_ts = ts
            rgb = mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            result = landmarker.detect_for_video(rgb, ts)
            landmarks = result.hand_landmarks[0] if result.hand_landmarks else None

            if paused:
                gesture = Gesture.NONE
            else:
                pose = classifier.classify(to_points(landmarks, settings.aspect)) if landmarks else None
                if pose is None:
                    classifier.reset()
                gesture = gm.update(pose, now)
            if args.dry_run and gesture != last_printed:
                print(gesture.value)
                last_printed = gesture

            fps = 0.9 * fps + 0.1 / max(now - prev, 1e-3)
            prev = now
            if not args.no_preview:
                draw(frame, landmarks, gesture, fps, args.margin)
                if paused:
                    cv2.putText(frame, "PAUSED", (w // 2 - 70, h // 2), cv2.FONT_HERSHEY_SIMPLEX,
                                1.4, (0, 0, 255), 3)
                cv2.imshow("VirtualMouse", frame)
                key = cv2.waitKey(1) & 0xFF
                if key in (ord("q"), 27):
                    break
                if key == ord("p"):
                    paused = not paused
                    gm.release_all()
    except KeyboardInterrupt:
        pass
    finally:
        gm.release_all()
        landmarker.close()
        cap.release()
        cv2.destroyAllWindows()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
