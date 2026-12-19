"""A simulated human operator flying the ROV.

This is the real competition: the Guardian LF1 is piloted, not autonomous.
A person is much smarter than a coverage sweep -- any diver knows lionfish
shelter in crevices and under ledges, and steers toward structure.

What a person CANNOT do, and what separates them from our system:
  * hold a calibrated probability for 3,600 cells
  * remember, dive after dive, which structure was already searched
  * reason about HOW GOOD a look was -- at 16% detection, "I swam past
    that ledge and saw nothing" is almost no evidence at all

So this pilot has habitat intuition, short-term memory within a dive, and
near-perfect species identification, but no belief map and no memory between
dives.

ON IDENTIFICATION: an operator watching a video feed is excellent at telling a
lionfish from a grouper. Anderson et al. 2017 report that no non-target fish
were caught as bycatch during any cull in their Belize study, and lionfish are
considered suitable for citizen-science culling precisely because their
morphology is unique among Atlantic reef fish, so misidentification is rare.
We therefore give the operator 98% identification accuracy. The native fish
caught in the trap literature were taken by traps, which are indiscriminate,
not by people.

This removes most of our advantage on the native-fish column, which is
correct. What the human cannot do is be absent.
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
RECENT_MEMORY = 240     # cells they remember, about one dive's worth
ID_ACCURACY = 0.98      # source-backed assumption, see the note above
RELOCATE_AFTER = 12     # poor moves before they drive to fresh reef


def run_dive(reef, start=None, battery=BATTERY_MIN, capacity=CAPACITY,
             seed=0, prior_memory=None):
    n = reef.n
    rng = np.random.default_rng(seed)
    pos = start or (n // 2, n // 2)

    appeal = np.array([PILOT_INTUITION[h] for h in HABITATS])[reef.habitat]
    appeal = appeal.astype(float)

    caught, natives, t = 0, 0, 0.0
    hold, trips = 0, 0
    path = [pos]
    recent = list(prior_memory) if prior_memory else []
    median_appeal = float(np.median(appeal))
    poor_streak = 0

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

        # A real operator does not grind over ground they have just covered.
        # When the neighbourhood is picked clean they reposition the boat and
        # drive to fresh structure.
        if best is None or best_score < median_appeal * 0.6:
            poor_streak += 1
        else:
            poor_streak = 0

        if best is None or poor_streak >= RELOCATE_AFTER:
            poor_streak = 0
            cand = [(int(rng.integers(0, n)), int(rng.integers(0, n)))
                    for _ in range(25)]
            cand = [c for c in cand if c not in recent] or cand
            best = max(cand, key=lambda c: appeal[c])

        steps = max(abs(best[0] - pos[0]), abs(best[1] - pos[1]))
        for i in range(1, steps + 1):
            if t >= battery:
                break
            if hold >= capacity:            # full: surface, empty, descend
                if t + P.SURFACE_MIN >= battery:
                    t = battery
                    break
                t += P.SURFACE_MIN
                hold = 0
                trips += 1
            r = round(pos[0] + (best[0] - pos[0]) * i / steps)
            c = round(pos[1] + (best[1] - pos[1]) * i / steps)
            t += MOVE_MIN_PER_CELL + SCAN_MIN
            pos = (r, c)
            path.append(pos)
            recent.append(pos)
            if len(recent) > RECENT_MEMORY:
                recent.pop(0)
            for cell, kind, pd in reef.scan(pos, VIS_RADIUS):
                if kind and hold < capacity:
                    # the operator looks at the feed before taking the shot
                    correct = rng.random() < ID_ACCURACY
                    if kind == "target":
                        if correct:
                            caught += 1; reef.remove(cell); hold += 1
                        # else: mistaken for a native, left alone
                    else:
                        if not correct:
                            natives += 1; reef.remove_native(cell); hold += 1
                        # else: correctly identified and spared

    return {"caught": caught, "natives": natives, "held": 0, "trips": trips,
            "minutes": round(t, 1), "path": path}
