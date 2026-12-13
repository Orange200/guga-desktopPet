"""Small local-only input helpers. No key text is stored or transmitted."""
import math


class MouseMotionAccumulator:
    """Recognize slow deliberate movement, while ignoring isolated sensor jitter."""
    def __init__(self, threshold=3.0):
        self.threshold = threshold
        self.distance = 0.0
        self.last_time = None

    def moved(self, dx, dy, now):
        dt = 0 if self.last_time is None else max(0.0, now-self.last_time)
        self.last_time = now
        if dt > 0.20:
            self.distance = 0.0
        self.distance = max(0.0, self.distance-dt*8.0) + math.hypot(dx,dy)
        if self.distance >= self.threshold:
            self.distance = 0.0
            return True
        return False
