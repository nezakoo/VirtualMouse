"""OS mouse backend on top of pynput."""

from __future__ import annotations

import sys

from pynput.mouse import Button, Controller

_BUTTONS = {"left": Button.left, "right": Button.right}


class PynputMouse:
    def __init__(self) -> None:
        self._m = Controller()

    def move(self, x: int, y: int) -> None:
        self._m.position = (x, y)

    def press(self, button: str) -> None:
        self._m.press(_BUTTONS[button])

    def release(self, button: str) -> None:
        self._m.release(_BUTTONS[button])

    def scroll(self, dy: int) -> None:
        self._m.scroll(0, dy)

    def click(self, button: str, count: int) -> None:
        # macOS only sees a double click if the event carries the click count.
        # Windows and Linux work it out from the timing of two single clicks.
        if sys.platform == "darwin":
            _quartz_click(self._m.position, button, count)
        else:
            self._m.click(_BUTTONS[button], 1)


def _quartz_click(pos: tuple[float, float], button: str, count: int) -> None:
    import Quartz

    if button == "left":
        down, up, btn = Quartz.kCGEventLeftMouseDown, Quartz.kCGEventLeftMouseUp, Quartz.kCGMouseButtonLeft
    else:
        down, up, btn = Quartz.kCGEventRightMouseDown, Quartz.kCGEventRightMouseUp, Quartz.kCGMouseButtonRight
    for kind in (down, up):
        event = Quartz.CGEventCreateMouseEvent(None, kind, pos, btn)
        Quartz.CGEventSetIntegerValueField(event, Quartz.kCGMouseEventClickState, count)
        Quartz.CGEventPost(Quartz.kCGHIDEventTap, event)
