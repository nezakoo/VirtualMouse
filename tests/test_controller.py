from hands import make_hand
from virtualmouse.controller import GestureMouse, Screen, Settings
from virtualmouse.gestures import GestureClassifier, to_points


class FakeMouse:
    def __init__(self):
        self.events = []
        self.pos = None

    def move(self, x, y):
        self.pos = (x, y)

    def click(self, button, count):
        self.events.append(("click", button, count))

    def press(self, button):
        self.events.append(("press", button))

    def release(self, button):
        self.events.append(("release", button))

    def scroll(self, dy):
        self.events.append(("scroll", dy))


def run(frames, dt=1 / 30, **settings):
    """frames: list of make_hand kwargs, or None for 'no hand'."""
    mouse = FakeMouse()
    gm = GestureMouse(mouse, Screen(0, 0, 1000, 500), Settings(aspect=1.0, **settings))
    c = GestureClassifier()
    t = 0.0
    for kw in frames:
        pose = c.classify(to_points(make_hand(**kw), 1.0)) if kw is not None else None
        gm.update(pose, t)
        t += dt
    return mouse


POINT = {"up": ("index",)}
PINCH = {"up": ("index",), "pinch": "index"}
RPINCH = {"up": ("index", "middle"), "pinch": "middle"}


def test_move_maps_into_screen():
    m = run([POINT] * 5)
    assert m.pos is not None
    assert 0 <= m.pos[0] < 1000 and 0 <= m.pos[1] < 500


def test_margin_clamps_to_screen_edges():
    gm = GestureMouse(FakeMouse(), Screen(100, 0, 1000, 500), Settings(aspect=1.0, margin=0.1))
    assert gm.to_screen((0.0, 0.0)) == (100, 0)
    assert gm.to_screen((1.0, 1.0)) == (1099, 499)
    assert gm.to_screen((0.5, 0.5)) == (100 + 499.5, 249.5)


def test_quick_pinch_is_one_left_click_on_release():
    m = run([POINT] * 3 + [PINCH] * 4 + [POINT] * 3)
    assert m.events == [("click", "left", 1)]


def test_two_quick_pinches_double_click():
    m = run([POINT] * 3 + [PINCH] * 3 + [POINT] * 3 + [PINCH] * 3 + [POINT] * 3)
    assert m.events == [("click", "left", 1), ("click", "left", 2)]


def test_long_pinch_drags():
    m = run([POINT] * 3 + [PINCH] * 20 + [POINT] * 3)
    assert m.events == [("press", "left"), ("release", "left")]


def test_right_pinch_right_clicks():
    m = run([POINT] * 3 + [RPINCH] * 4 + [POINT] * 3)
    assert m.events == [("click", "right", 1)]


def test_single_frame_glitch_does_not_click():
    m = run([POINT] * 3 + [PINCH] + [POINT] * 3)
    assert m.events == []


def test_losing_the_hand_mid_pinch_does_not_click():
    m = run([POINT] * 3 + [PINCH] * 4 + [None] * 3)
    assert m.events == []


def test_losing_the_hand_mid_drag_releases():
    m = run([POINT] * 3 + [PINCH] * 20 + [None] * 3)
    assert m.events == [("press", "left"), ("release", "left")]


def test_scroll_follows_hand_direction():
    up = [{"up": ("index", "middle"), "dy": -0.01 * i} for i in range(10)]
    m = run(up)
    steps = [e[1] for e in m.events if e[0] == "scroll"]
    assert steps and all(s > 0 for s in steps)
    down = [{"up": ("index", "middle"), "dy": 0.01 * i} for i in range(10)]
    steps = [e[1] for e in run(down).events if e[0] == "scroll"]
    assert steps and all(s < 0 for s in steps)
