"""State machine from gestures to mouse actions. No camera or OS calls here."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from virtualmouse.filters import OneEuroFilter
from virtualmouse.gestures import Gesture, HandPose, Point


class Mouse(Protocol):
    def move(self, x: int, y: int) -> None: ...
    def click(self, button: str, count: int) -> None: ...
    def press(self, button: str) -> None: ...
    def release(self, button: str) -> None: ...
    def scroll(self, dy: int) -> None: ...


@dataclass
class Screen:
    x: int
    y: int
    width: int
    height: int


@dataclass
class Settings:
    margin: float = 0.15  # ignore this share of the camera frame on each side
    aspect: float = 16 / 9  # camera width / height, set from the real frame
    min_cutoff: float = 1.0
    beta: float = 0.02
    drag_after: float = 0.35  # hold a left pinch this long (s) to start dragging
    double_click_window: float = 0.4
    scroll_speed: float = 60.0  # scroll steps per full frame height of hand travel
    stable_frames: int = 2  # a gesture must last this many frames before it acts


@dataclass
class GestureMouse:
    mouse: Mouse
    screen: Screen
    settings: Settings = field(default_factory=Settings)

    def __post_init__(self) -> None:
        s = self.settings
        self._fx = OneEuroFilter(s.min_cutoff, s.beta)
        self._fy = OneEuroFilter(s.min_cutoff, s.beta)
        self._active = Gesture.NONE
        self._candidate = Gesture.NONE
        self._candidate_frames = 0
        self._pinch_start = 0.0
        self._dragging = False
        self._last_click_t = -1e9
        self._click_count = 0
        self._scroll_y: float | None = None
        self._scroll_acc = 0.0

    def to_screen(self, p: Point) -> tuple[float, float]:
        s = self.settings
        nx = p[0] / s.aspect  # back to [0, 1]
        ny = p[1]
        m = s.margin
        u = min(max((nx - m) / (1 - 2 * m), 0.0), 1.0)
        v = min(max((ny - m) / (1 - 2 * m), 0.0), 1.0)
        return (
            self.screen.x + u * (self.screen.width - 1),
            self.screen.y + v * (self.screen.height - 1),
        )

    def update(self, pose: HandPose | None, t: float) -> Gesture:
        """Feed one frame (pose is None when no hand is seen). Returns the active gesture."""
        g = pose.gesture if pose else Gesture.NONE
        if g == self._candidate:
            self._candidate_frames += 1
        else:
            self._candidate, self._candidate_frames = g, 1
        # Leaving a pinch acts at once so a click is never lost; entering one is debounced.
        if g != self._active and (
            self._candidate_frames >= self.settings.stable_frames
            or self._active in (Gesture.PINCH_LEFT, Gesture.PINCH_RIGHT)
        ):
            self._switch(g, t, cancel=pose is None)

        if pose is None:
            self._fx.reset()
            self._fy.reset()
            return self._active

        if self._active is Gesture.MOVE or self._dragging:
            sx, sy = self.to_screen(pose.anchor)
            self.mouse.move(round(self._fx(sx, t)), round(self._fy(sy, t)))
        elif self._active is Gesture.PINCH_LEFT and t - self._pinch_start >= self.settings.drag_after:
            self._dragging = True
            self.mouse.press("left")
        elif self._active is Gesture.SCROLL:
            self._scroll(pose.anchor[1])
        return self._active

    def _switch(self, new: Gesture, t: float, cancel: bool = False) -> None:
        # cancel: the hand left the frame, so finish a drag but don't click.
        old = self._active
        if old is Gesture.PINCH_LEFT:
            if self._dragging:
                self.mouse.release("left")
                self._dragging = False
            elif not cancel:
                self._left_click(t)
        elif old is Gesture.PINCH_RIGHT and not cancel:
            self.mouse.click("right", 1)
        if new in (Gesture.PINCH_LEFT, Gesture.PINCH_RIGHT):
            self._pinch_start = t
        if new is Gesture.SCROLL:
            self._scroll_y, self._scroll_acc = None, 0.0
        self._active = new

    def _left_click(self, t: float) -> None:
        if t - self._last_click_t <= self.settings.double_click_window:
            self._click_count += 1
        else:
            self._click_count = 1
        self._last_click_t = t
        self.mouse.click("left", self._click_count)

    def _scroll(self, y: float) -> None:
        if self._scroll_y is not None:
            # Hand up (y shrinks) scrolls up (positive).
            self._scroll_acc += (self._scroll_y - y) * self.settings.scroll_speed
            steps = int(self._scroll_acc)
            if steps:
                self.mouse.scroll(steps)
                self._scroll_acc -= steps
        self._scroll_y = y

    def release_all(self) -> None:
        if self._dragging:
            self.mouse.release("left")
            self._dragging = False
