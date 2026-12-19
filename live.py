"""Generator versions of the three searchers, for the live demo.

Same logic as run_dive in each module, but yields after every move so the
screen can be drawn mid-dive. The run_dive functions are left untouched,
so the numbers in run_compare.py and threeway.py are unaffected.
"""
import numpy as np
from params import (BATTERY_MIN, CAPACITY, MOVE_MIN_PER_CELL, SCAN_MIN,
                    VIS_RADIUS)
import planner as PL
import pilot as PI
from planner import ID_THRESHOLD
from reef import HABITATS
import params as P

STEP = MOVE_MIN_PER_CELL + SCAN_MIN


class Runner:
    """Common bookkeeping for one searcher across a run of dives."""

    def __init__(self, name, reef, identify=None, id_accuracy=None):
        """identify: a model-backed Identifier (ours).
        id_accuracy: a plain accuracy for a human looking at the feed, used
        for the operator. People are good at this: Anderson et al. 2017
        recorded no non-target bycatch across every cull in their study."""
        self.name = name
        self.reef = reef
        self.pos = (2, 2)
        self.path = [self.pos]
        self.caught_cells = []
        self.total = 0           # target species removed
        self.natives = 0         # non-target fish killed
        self.held = 0            # flagged for a human instead of acting
        self.trips = 0           # surfacing trips to empty a full hold
        self.surfacing = False
        self.per_dive = []
        self.belief = None
        self._dive_taken = 0
        self._hold = 0
        self.identify = identify
        self.id_accuracy = id_accuracy
        self.last_verdict = None
        self._rng = np.random.default_rng(12345)

    def _take(self, held_count):
        """Scan from here. Returns (targets, natives, held) taken this step."""
        got = nat = hold = 0
        for c, kind, pd in self.reef.scan(self.pos, VIS_RADIUS):
            if kind and held_count + 0 >= 0 and self._space():
                if self.id_accuracy is not None:
                    # a person judging the video feed
                    if self._rng.random() >= self.id_accuracy:
                        wrong = True
                    else:
                        wrong = False
                    if kind == "target" and wrong:
                        continue            # mistaken for a native, spared
                    if kind == "native" and not wrong:
                        continue            # correctly identified, spared
                elif self.identify is not None:
                    label, conf = self.identify(kind)
                    self.last_verdict = (kind, label, conf)
                    if conf < ID_THRESHOLD:
                        hold += 1
                        continue
                    if label != "target":
                        continue          # correctly left alone
                if kind == "target":
                    got += 1
                    self.reef.remove(c)
                    self.caught_cells.append(c)
                    if self.belief is not None:
                        self.belief.on_detect(c)
                else:
                    nat += 1
                    self.reef.remove_native(c)
                    if self.belief is not None:
                        self.belief.on_detect(c)
            elif self.belief is not None:
                self.belief.on_miss(c, pd)
        self.natives += nat
        self.held += hold
        return got, nat, hold

    def _space(self):
        return self._hold < CAPACITY

    def _maybe_surface(self, t):
        """Full hold: ascend, hand over the catch, descend. Costs time but
        does not end the dive; only the battery does. If the round trip will
        not fit in the battery, the dive is simply over."""
        if self._hold < CAPACITY:
            return t, False
        if t + P.SURFACE_MIN >= BATTERY_MIN:
            return BATTERY_MIN, True
        self._hold = 0
        self.trips += 1
        return t + P.SURFACE_MIN, True


def sweep_dive(R, seed):
    n = R.reef.n
    rng = np.random.default_rng(seed)
    spacing = 2 * VIS_RADIUS + 1
    offset = int(rng.integers(0, spacing))
    rows = list(range(VIS_RADIUS + offset, n - VIS_RADIUS, spacing))
    if rng.random() < 0.5:
        rows.reverse()

    t, caught = 0.0, 0
    R._dive_taken = 0
    R._hold = 0
    for i, r in enumerate(rows):
        cols = list(range(VIS_RADIUS, n - VIS_RADIUS))
        if i % 2:
            cols.reverse()
        for c in cols:
            if t >= BATTERY_MIN:
                return
            t, surfaced = R._maybe_surface(t)
            if surfaced and t >= BATTERY_MIN:
                return
            t += STEP
            R.pos = (r, c)
            R.path.append(R.pos)
            got, nat, _ = R._take(0)
            caught += got
            R._hold += got + nat
            yield t, caught


def pilot_dive(R, seed, recent, appeal_weights=None):
    n = R.reef.n
    rng = np.random.default_rng(seed)
    table = appeal_weights or PI.PILOT_INTUITION
    appeal = np.array([table[h] for h in HABITATS])[R.reef.habitat].astype(float)
    t, caught = 0.0, 0
    R._dive_taken = 0
    R._hold = 0

    while t < BATTERY_MIN:
        best, best_score = None, -1.0
        r0, c0 = R.pos
        H = PI.SIGHT_HORIZON
        for dr in range(-H, H + 1):
            for dc in range(-H, H + 1):
                r, c = r0 + dr, c0 + dc
                if not (0 <= r < n and 0 <= c < n) or (dr == 0 and dc == 0):
                    continue
                d = np.hypot(dr, dc)
                if d > H or (r, c) in recent:
                    continue
                sc = appeal[r, c] * rng.uniform(0.75, 1.25) / (1.0 + 0.25 * d)
                if sc > best_score:
                    best, best_score = (r, c), sc
        if best is None:
            best = (int(rng.integers(0, n)), int(rng.integers(0, n)))

        steps = max(abs(best[0] - R.pos[0]), abs(best[1] - R.pos[1]))
        start = R.pos
        for i in range(1, steps + 1):
            if t >= BATTERY_MIN:
                return
            t, surfaced = R._maybe_surface(t)
            if surfaced and t >= BATTERY_MIN:
                return
            r = round(start[0] + (best[0] - start[0]) * i / steps)
            c = round(start[1] + (best[1] - start[1]) * i / steps)
            t += STEP
            R.pos = (r, c)
            R.path.append(R.pos)
            recent.add(R.pos)
            got, nat, _ = R._take(0)
            caught += got
            R._hold += got + nat
            yield t, caught


def savior_dive(R, seed):
    rng = np.random.default_rng(seed)
    vis = R.reef.visibility_map()
    kernel = PL._view_kernel()
    t, caught = 0.0, 0
    R._dive_taken = 0
    R._hold = 0

    while t < BATTERY_MIN:
        gain = PL.expected_gain_map(R.belief.p, vis, kernel)
        target = PL.choose_target(gain, R.pos, rng)
        route = PL._line(R.pos, target)
        if not route:
            return
        for cell in route:
            if t >= BATTERY_MIN:
                return
            t, surfaced = R._maybe_surface(t)
            if surfaced and t >= BATTERY_MIN:
                return
            t += STEP
            R.pos = cell
            R.path.append(R.pos)
            got, nat, _ = R._take(0)
            caught += got
            R._hold += got + nat
            yield t, caught
            if got:
                break    # a catch changes the map, replan
