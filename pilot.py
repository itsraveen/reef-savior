"""A simulated human operator flying the ROV.

This is the real competition: the Guardian LF1 is piloted, not autonomous.
A person is much smarter than a coverage sweep -- any diver knows lionfish
shelter in crevices and under ledges, and steers toward structure.

What a person CANNOT do, and what separates them from our system:
  * hold a calibrated probability for 3,600 cells
  * remember, dive after dive, which structure was already searched
  * reason about HOW GOOD a look was -- at 16% detection, "I swam past
    that ledge and saw nothing" is almost no evidence at all

So this pilot has habitat intuition and short-term memory within a dive,
but no belief map and no memory between dives.
"""
import numpy as np
from params import (BATTERY_MIN, CAPACITY, MOVE_MIN_PER_CELL, SCAN_MIN,
                    VIS_RADIUS)
from reef import HABITATS
import params as P

# What a pilot can judge by eye from the camera. Structure is big and
# obvious, so they read it well -- this is deliberately generous.
PILOT_INTUITION = {h: P.OCCUPANCY[h] for h in HABITATS}

SIGHT_HORIZON = 8       # cells of reef structure visible to steer by
RECENT_MEMORY = 240     # cells they remember searching this dive


def run_dive(reef, start=None, battery=BATTERY_MIN, capacity=CAPACITY,
             seed=0, prior_memory=None):
    n = reef.n
    rng = np.random.default_rng(seed)
    pos = start or (n // 2, n // 2)

    appeal = np.array([PILOT_INTUITION[h] for h in HABITATS])[reef.habitat]
    appeal = appeal.astype(float)

    caught, natives, t = 0, 0, 0.0
    path = [pos]
    recent = list(prior_memory) if prior_memory else []

    while t < battery and caught + natives < capacity:
        # look around for the most promising structure they haven't just done
        best, best_score = None, -1.0
        r0, c0 = pos
        for dr in range(-SIGHT_HORIZON, SIGHT_HORIZON + 1):
            for dc in range(-SIGHT_HORIZON, SIGHT_HORIZON + 1):
                r, c = r0 + dr, c0 + dc
                if not (0 <= r < n and 0 <= c < n) or (dr == 0 and dc == 0):
                    continue
                d = np.hypot(dr, dc)
                if d > SIGHT_HORIZON:
                    continue
                if (r, c) in recent:
                    continue
                # judgement by eye, with human noise
                score = appeal[r, c] * rng.uniform(0.75, 1.25) / (1.0 + 0.25 * d)
                if score > best_score:
                    best, best_score = (r, c), score

        if best is None:                      # everything nearby searched
            best = (int(rng.integers(0, n)), int(rng.integers(0, n)))

        steps = max(abs(best[0] - pos[0]), abs(best[1] - pos[1]))
        for i in range(1, steps + 1):
            if t >= battery or caught + natives >= capacity:
                break
            r = round(pos[0] + (best[0] - pos[0]) * i / steps)
            c = round(pos[1] + (best[1] - pos[1]) * i / steps)
            t += MOVE_MIN_PER_CELL + SCAN_MIN
            pos = (r, c)
            path.append(pos)
            recent.append(pos)
            if len(recent) > RECENT_MEMORY:
                recent.pop(0)
            for cell, kind, pd in reef.scan(pos, VIS_RADIUS):
                if kind and caught + natives < capacity:
                    if kind == "target":
                        caught += 1; reef.remove(cell)
                    else:
                        natives += 1; reef.remove_native(cell)

    return {"caught": caught, "natives": natives, "held": 0,
            "minutes": round(t, 1), "path": path}
