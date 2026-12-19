"""The robot's belief about where fish are, and how it updates.

This is the Bayesian core. No machine learning, no model calls -- just
Bayes' rule applied after every look.
"""
import numpy as np
from reef import HABITATS

# Relative occupancy likelihood per habitat class.
# THIS is the table Claude produces from lionfish habitat ecology.
# Deliberately close to the simulator's truth but not identical -- the robot
# starts with good knowledge, not perfect knowledge.
CLAUDE_PRIORS = {
    "crevice": 9.0,
    "overhang": 7.0,
    "coral_head": 4.5,
    "rubble": 2.5,
    "seagrass": 1.2,
    "sand": 0.5,
}

# Lionfish aggregate: finding one raises the odds nearby.
AGGREGATION_BOOST = 1.8
AGGREGATION_RADIUS = 3


class Belief:
    def __init__(self, reef, expected_fish=60, priors=None, flat=False,
                 naive=False):
        # naive=True: treat "scanned and saw nothing" as "empty" -- what a
        # coverage-based searcher assumes. Used as an ablation.
        self.naive = naive
        self.n = reef.n
        self.habitat = reef.habitat
        priors = priors or CLAUDE_PRIORS

        if flat:
            # ablation: no habitat knowledge, every cell equally likely
            w = np.ones((self.n, self.n), dtype=float)
        else:
            table = np.array([priors[HABITATS[i]] for i in range(6)])
            w = table[self.habitat].astype(float)

        # scale so the map's total expected fish matches what we think is there
        self.p = w / w.sum() * expected_fish
        self.p = np.clip(self.p, 1e-4, 0.85)
        self.prior = self.p.copy()

    def on_miss(self, cell, p_detect):
        """Scanned and saw nothing. Lower the odds -- but only as much as the
        quality of the look justifies. A bad look barely moves it."""
        if self.naive:
            self.p[cell] = 1e-4
            return
        p = self.p[cell]
        d = p_detect
        self.p[cell] = p * (1 - d) / (p * (1 - d) + (1 - p) + 1e-12)

    def on_detect(self, cell):
        """Found and culled one. Reset this cell, and raise similar habitat
        nearby, because lionfish aggregate."""
        self.p[cell] = self.prior[cell] * 0.5
        r0, c0 = cell
        R = AGGREGATION_RADIUS
        for dr in range(-R, R + 1):
            for dc in range(-R, R + 1):
                r, c = r0 + dr, c0 + dc
                if 0 <= r < self.n and 0 <= c < self.n and (dr or dc):
                    dist = np.hypot(dr, dc)
                    if dist <= R:
                        boost = 1 + (AGGREGATION_BOOST - 1) * (1 - dist / R)
                        self.p[r, c] = min(0.9, self.p[r, c] * boost)
