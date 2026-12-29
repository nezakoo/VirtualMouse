import pytest

from hands import make_hand
from virtualmouse.gestures import Gesture, GestureClassifier, to_points


def classify(**kw):
    return GestureClassifier().classify(to_points(make_hand(**kw), 1.0)).gesture


@pytest.mark.parametrize(
    ("kw", "expected"),
    [
        ({"up": ("index",)}, Gesture.MOVE),
        ({"up": ("index", "middle")}, Gesture.SCROLL),
        ({"up": ()}, Gesture.NONE),
        ({"up": ("index", "middle", "ring", "pinky")}, Gesture.NONE),
        ({"up": ("middle",)}, Gesture.NONE),
        ({"up": ("index", "middle"), "pinch": "index"}, Gesture.PINCH_LEFT),
        ({"up": ("index", "middle"), "pinch": "middle"}, Gesture.PINCH_RIGHT),
    ],
)
def test_classify(kw, expected):
    assert classify(**kw) is expected


def test_thumb_on_curled_finger_is_not_a_pinch():
    # Natural pointing pose: thumb rests on the curled middle finger.
    assert classify(up=("index",), pinch="middle") is Gesture.MOVE
    # Fist with the thumb over the curled index finger.
    assert classify(up=(), pinch="index") is Gesture.NONE


def test_works_for_mirrored_hand():
    lms = make_hand(up=("index",))
    for lm in lms:
        lm.x = 1 - lm.x
    assert GestureClassifier().classify(to_points(lms, 1.0)).gesture is Gesture.MOVE


def test_pinch_hysteresis():
    c = GestureClassifier(pinch_on=0.28, pinch_off=0.40)
    pinched = make_hand(up=("index",), pinch="index")
    assert c.classify(to_points(pinched, 1.0)).gesture is Gesture.PINCH_LEFT
    # Open the pinch slightly: still between on and off thresholds, so it holds.
    pinched[4].x -= 0.05  # ~0.3 of hand size
    assert c.classify(to_points(pinched, 1.0)).gesture is Gesture.PINCH_LEFT
    assert GestureClassifier().classify(to_points(pinched, 1.0)).gesture is not Gesture.PINCH_LEFT


def test_anchor_is_index_knuckle_and_ignores_pinch():
    a = GestureClassifier().classify(to_points(make_hand(up=("index",)), 1.0)).anchor
    b = GestureClassifier().classify(to_points(make_hand(up=("index",), pinch="index"), 1.0)).anchor
    assert a == b
