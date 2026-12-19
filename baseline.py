"""What culling robots do today: a human flies a lawnmower pattern."""
import numpy as np
import params as P
from params import (BATTERY_MIN, CAPACITY, MOVE_MIN_PER_CELL, SCAN_MIN,
                    VIS_RADIUS)


def run_dive(reef, start=None, battery=BATTERY_MIN, capacity=CAPACITY,
             seed=None, band=None):
    """seed shifts the sweep offset, so repeat dives cover fresh ground --
    otherwise the baseline would just re-run an identical path."""
    n = reef.n
    spacing = 2 * VIS_RADIUS + 1
    rng = np.random.default_rng(seed)
    offset = int(rng.integers(0, spacing)) if seed is not None else 0
    caught, natives, t = 0, 0, 0.0
    hold, trips = 0, 0
    pos = start or (VIS_RADIUS, VIS_RADIUS)
    path = [pos]

    lo, hi = band if band else (0, n)
    rows = list(range(max(lo, VIS_RADIUS) + offset, min(hi, n - VIS_RADIUS),
                      spacing))
    if seed is not None and rng.random() < 0.5:
        rows.reverse()
    for i, r in enumerate(rows):
        cols = range(VIS_RADIUS, n - VIS_RADIUS)
        if i % 2:
            cols = reversed(list(cols))
        for c in cols:
            if t >= battery:
                return {"caught": caught, "natives": natives, "held": 0,
                        "trips": trips, "minutes": round(t, 1), "path": path}
            if hold >= capacity:
                if t + P.SURFACE_MIN >= battery:
                    return {"caught": caught, "natives": natives, "held": 0,
                            "trips": trips, "minutes": round(battery, 1),
                            "path": path}
                t += P.SURFACE_MIN; hold = 0; trips += 1
            t += MOVE_MIN_PER_CELL + SCAN_MIN
            pos = (r, c)
            path.append(pos)
            for cell, kind, pd in reef.scan(pos, VIS_RADIUS):
                if kind and hold < capacity:
                    # no identification step: whatever it sees, it takes
                    if kind == "target":
                        caught += 1; reef.remove(cell)
                    else:
                        natives += 1; reef.remove_native(cell)
                    hold += 1
    return {"caught": caught, "natives": natives, "held": 0, "trips": trips,
            "minutes": round(t, 1), "path": path}
