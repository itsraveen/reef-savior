"""Where should the robot look next?

Scores candidate destinations by the total expected catch along the route
divided by the time that route takes, under battery and capacity limits.
Pure decision theory -- this runs with the API switched off.
"""
import numpy as np
import params as P
from params import (BATTERY_MIN, CAPACITY, MOVE_MIN_PER_CELL, SCAN_MIN,
                    VIS_RADIUS, SIGHT_DECAY)

N_CANDIDATES = 60       # destinations considered each time it replans
ID_THRESHOLD = 0.80     # below this the robot does not act, it asks a human


def _view_kernel(radius=VIS_RADIUS, decay=SIGHT_DECAY):
    k = np.zeros((2 * radius + 1, 2 * radius + 1))
    for dr in range(-radius, radius + 1):
        for dc in range(-radius, radius + 1):
            d = np.hypot(dr, dc)
            if d <= radius:
                k[dr + radius, dc + radius] = np.exp(-d / decay)
    return k


def expected_gain_map(belief_p, visibility, kernel=None):
    """For every cell, expected fish detected if the robot scans from there.

    A convolution, because how detectable a cell is depends on that cell's
    habitat and its distance from the robot -- not on where the robot started.
    """
    k = _view_kernel() if kernel is None else kernel
    weighted = belief_p * visibility
    out = np.zeros_like(weighted)
    R = k.shape[0] // 2
    for dr in range(-R, R + 1):
        for dc in range(-R, R + 1):
            w = k[dr + R, dc + R]
            if w > 0:
                out += w * np.roll(np.roll(weighted, -dr, 0), -dc, 1)
    return out


def _line(a, b):
    """Cells stepped through going from a to b, one at a time."""
    (r0, c0), (r1, c1) = a, b
    steps = max(abs(r1 - r0), abs(c1 - c0))
    if steps == 0:
        return []
    return [(round(r0 + (r1 - r0) * i / steps),
             round(c0 + (c1 - c0) * i / steps)) for i in range(1, steps + 1)]


def choose_target(gain, pos, rng, n_candidates=N_CANDIDATES):
    """Pick where to head next.

    The robot scans continuously as it travels, so a long move is not wasted
    time -- it collects whatever it passes over. We therefore score a
    destination by the catch expected along the whole route, divided by how
    long that route takes. Samples are taken every 2*VIS_RADIUS+1 cells so
    overlapping views aren't counted twice.
    """
    n = gain.shape[0]
    flat = gain.ravel()
    top = np.argpartition(flat, -n_candidates)[-n_candidates:]
    extra = rng.integers(0, n * n, size=n_candidates // 2)
    cands = np.unique(np.concatenate([top, extra]))

    stride = 2 * VIS_RADIUS + 1
    best, best_score = pos, -1.0
    for idx in cands:
        t = (int(idx // n), int(idx % n))
        path = _line(pos, t)
        if not path:
            continue
        total = sum(gain[path[i]] for i in range(0, len(path), stride))
        total += gain[path[-1]]
        score = total / (len(path) * (MOVE_MIN_PER_CELL + SCAN_MIN))
        if score > best_score:
            best, best_score = t, score
    return best


HUMAN_ID_ACCURACY = 0.98   # the person the robot refers to; see pilot.py


def run_dive(reef, belief, start=None, battery=BATTERY_MIN, capacity=CAPACITY,
             seed=0, identify=None, review=True):
    """identify: optional callable(kind) -> (label, confidence). When given,
    the robot checks what it is looking at before culling, and holds anything
    it is not confident about for a human. When None there is no check, which
    is what the other two searchers do."""
    n = reef.n
    rng = np.random.default_rng(seed)
    pos = start or (n // 2, n // 2)
    vis = reef.visibility_map()
    kernel = _view_kernel()

    caught, natives, held, t = 0, 0, 0, 0.0
    hold, trips = 0, 0          # fish aboard, and surfacing trips made
    path, log = [pos], []

    while t < battery:
        gain = expected_gain_map(belief.p, vis, kernel)
        target = choose_target(gain, pos, rng)
        route = _line(pos, target)
        if not route:
            break

        for cell in route:
            if t >= battery:
                break
            if hold >= capacity:            # full: surface, empty, go back down
                if t + P.SURFACE_MIN >= battery:
                    t = battery           # no battery left for the round trip
                    break
                t += P.SURFACE_MIN
                hold = 0
                trips += 1
            t += MOVE_MIN_PER_CELL + SCAN_MIN
            pos = cell
            path.append(pos)
            found = False
            for c, kind, pd in reef.scan(pos, VIS_RADIUS):
                if kind and hold < capacity:
                    verdict = identify(kind) if identify else ("target", 1.0)
                    label, conf = verdict
                    if conf < ID_THRESHOLD:
                        held += 1
                        log.append((round(t, 1), c, "referred"))
                        if not review:
                            continue      # no one to ask: leave it
                        # pause and ask the surface; a person answers in
                        # seconds over the tether
                        t += P.REVIEW_MIN
                        if rng.random() < HUMAN_ID_ACCURACY:
                            label = "target" if kind == "target" else "other"
                        else:
                            label = "other" if kind == "target" else "target"
                    if label == "target":
                        if kind == "target":
                            caught += 1; reef.remove(c)
                        else:
                            natives += 1; reef.remove_native(c)
                        hold += 1
                        belief.on_detect(c)
                        log.append((round(t, 1), c, "culled"))
                        found = True
                    else:
                        log.append((round(t, 1), c, "spared"))
                else:
                    belief.on_miss(c, pd)
            if found:
                break   # a catch changes the map, replan now

    return {"caught": caught, "natives": natives, "held": held,
            "trips": trips, "minutes": round(t, 1), "path": path, "log": log}
