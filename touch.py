"""Turn a finger (or mouse) drag into Tetris actions.

Feed it press / move / release positions in game coordinates and times in ms;
each call returns a list of actions: "left", "right", "soft", "hard", "rotate".

    tap                      -> rotate
    drag left / right        -> move one cell per STEP px dragged
    drag down                -> soft drop one cell per STEP px dragged
    quick flick down         -> hard drop

A drag picks its direction (sideways or down) once the finger has moved
SLOP px, so a sideways swipe never drops the piece by accident and vice versa.
"""

STEP       = 30    # px of drag per cell (one board cell is 30 px)
SLOP       = 12    # px a finger may wobble and still count as a tap
TAP_MS     = 250   # longest press that still counts as a tap
FLICK_PX   = 60    # a hard drop needs at least this much downward travel...
FLICK_MS   = 250   # ...within this many ms of touching down


class TouchControls:

    def __init__(self):
        self.active = False

    def press(self, pos, t):
        self.active = True
        self.start  = pos
        self.t0     = t
        self.anchor = pos     # where the last whole-cell step was counted from
        self.axis   = None    # "x" or "y" once the drag has picked a direction
        return []

    def move(self, pos):
        if not self.active:
            return []
        dx = pos[0] - self.start[0]
        dy = pos[1] - self.start[1]
        if self.axis is None:
            if max(abs(dx), abs(dy)) < SLOP:
                return []
            self.axis = "x" if abs(dx) >= abs(dy) else "y"

        actions = []
        if self.axis == "x":
            ax, ay = self.anchor
            while pos[0] - ax >= STEP:
                ax += STEP
                actions.append("right")
            while ax - pos[0] >= STEP:
                ax -= STEP
                actions.append("left")
            self.anchor = (ax, ay)
        else:
            ax, ay = self.anchor
            while pos[1] - ay >= STEP:
                ay += STEP
                actions.append("soft")
            self.anchor = (ax, ay)
        return actions

    def release(self, pos, t):
        if not self.active:
            return []
        actions = self.move(pos)
        self.active = False
        held = t - self.t0
        dy   = pos[1] - self.start[1]
        if self.axis is None and held <= TAP_MS:
            actions.append("rotate")
        elif self.axis == "y" and dy >= FLICK_PX and held <= FLICK_MS:
            actions.append("hard")
        return actions

    def cancel(self):
        self.active = False
