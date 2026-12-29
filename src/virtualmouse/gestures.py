"""Turn 21 MediaPipe hand landmarks into a gesture.

Everything here is pure geometry on normalized landmarks, so it works for
either hand, at any distance from the camera, and is easy to unit test.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum

WRIST = 0
THUMB_TIP = 4
INDEX_MCP, INDEX_PIP, INDEX_TIP = 5, 6, 8
MIDDLE_MCP, MIDDLE_PIP, MIDDLE_TIP = 9, 10, 12
RING_PIP, RING_TIP = 14, 16
PINKY_PIP, PINKY_TIP = 18, 20

Point = tuple[float, float]


class Gesture(Enum):
    NONE = "none"  # no hand, or a pose we ignore (fist, open palm)
    MOVE = "move"  # index finger up: move the pointer
    PINCH_LEFT = "pinch_left"  # thumb + index tips touch: left click / drag
    PINCH_RIGHT = "pinch_right"  # thumb + middle tips touch: right click
    SCROLL = "scroll"  # index + middle up, others down: scroll


@dataclass(frozen=True)
class HandPose:
    gesture: Gesture
    anchor: Point  # point that drives the cursor (index knuckle, stable while pinching)


def _dist(a: Point, b: Point) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def to_points(landmarks: Sequence, aspect: float) -> list[Point]:
    """Landmarks with .x/.y in [0, 1] -> points in a square space (x scaled by width/height)."""
    return [(lm.x * aspect, lm.y) for lm in landmarks]


def finger_up(pts: Sequence[Point], tip: int, pip: int) -> bool:
    # Rotation-independent: an extended finger's tip is further from the wrist than its middle joint.
    return _dist(pts[tip], pts[WRIST]) > _dist(pts[pip], pts[WRIST]) * 1.15


def _reaching(pts: Sequence[Point], tip: int, mcp: int) -> bool:
    # Curled fingertips sit about as close to the wrist as the knuckle (ratio 0.65-0.85 measured).
    return _dist(pts[tip], pts[WRIST]) > _dist(pts[mcp], pts[WRIST]) * 1.1


class GestureClassifier:
    """Classifies a pose, with hysteresis on pinches so clicks don't flicker."""

    def __init__(self, pinch_on: float = 0.28, pinch_off: float = 0.40):
        self.pinch_on = pinch_on
        self.pinch_off = pinch_off
        self._pinching: Gesture | None = None

    def reset(self) -> None:
        self._pinching = None

    def classify(self, pts: Sequence[Point]) -> HandPose:
        hand = _dist(pts[WRIST], pts[MIDDLE_MCP]) or 1e-6
        left = _dist(pts[THUMB_TIP], pts[INDEX_TIP]) / hand
        right = _dist(pts[THUMB_TIP], pts[MIDDLE_TIP]) / hand
        anchor = pts[INDEX_MCP]

        if self._pinching is Gesture.PINCH_LEFT and left < self.pinch_off:
            return HandPose(Gesture.PINCH_LEFT, anchor)
        if self._pinching is Gesture.PINCH_RIGHT and right < self.pinch_off:
            return HandPose(Gesture.PINCH_RIGHT, anchor)
        self._pinching = None

        # A thumb resting on a curled finger (fist, plain pointing) is not a pinch:
        # the pinched finger has to reach out from the palm.
        if left < self.pinch_on and left <= right and _reaching(pts, INDEX_TIP, INDEX_MCP):
            self._pinching = Gesture.PINCH_LEFT
            return HandPose(self._pinching, anchor)
        if right < self.pinch_on and _reaching(pts, MIDDLE_TIP, MIDDLE_MCP):
            self._pinching = Gesture.PINCH_RIGHT
            return HandPose(self._pinching, anchor)

        index = finger_up(pts, INDEX_TIP, INDEX_PIP)
        middle = finger_up(pts, MIDDLE_TIP, MIDDLE_PIP)
        ring = finger_up(pts, RING_TIP, RING_PIP)
        pinky = finger_up(pts, PINKY_TIP, PINKY_PIP)

        if index and middle and not ring and not pinky:
            return HandPose(Gesture.SCROLL, anchor)
        if index and not middle:
            return HandPose(Gesture.MOVE, anchor)
        return HandPose(Gesture.NONE, anchor)
