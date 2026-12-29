"""Synthetic hand landmarks for tests (normalized, aspect 1)."""

from types import SimpleNamespace

MCP_X = {"index": 0.45, "middle": 0.50, "ring": 0.55, "pinky": 0.60}
FIRST = {"index": 5, "middle": 9, "ring": 13, "pinky": 17}


def make_hand(up=(), pinch=None, dx=0.0, dy=0.0):
    """up: fingers extended; pinch: 'index' or 'middle' to touch the thumb tip to that tip."""
    pts = [(0.0, 0.0)] * 21
    pts[0] = (0.5, 0.8)
    pts[1:5] = [(0.42, 0.72), (0.38, 0.65), (0.35, 0.60), (0.33, 0.56)]
    for name, x in MCP_X.items():
        i = FIRST[name]
        if name in up:
            pts[i:i + 4] = [(x, 0.6), (x, 0.5), (x, 0.45), (x, 0.4)]
        else:
            pts[i:i + 4] = [(x, 0.6), (x, 0.55), (x, 0.6), (x, 0.62)]
    if pinch:
        tip = FIRST[pinch] + 3
        pts[4] = (pts[tip][0] - 0.01, pts[tip][1] + 0.01)
    return [SimpleNamespace(x=x + dx, y=y + dy) for x, y in pts]
