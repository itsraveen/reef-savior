"""Reef environment: habitat grid, hidden fish, imperfect underwater camera.

Ground truth the robot cannot see. It learns only through scan() results.
All numbers come from params.py, where each one is sourced or flagged.
"""
import numpy as np
import params as P

HABITATS = ["crevice", "overhang", "coral_head", "rubble", "seagrass", "sand"]

# Share of reef area per habitat class. ASSUMPTION -- would come from the
# Allen Coral Atlas benthic raster for a real site.
AREA_SHARE = np.array([0.06, 0.09, 0.15, 0.20, 0.15, 0.35])

# Non-target fish that a lionfish detector would plausibly flag: scorpionfish,
# small grouper, hogfish and similar. We do NOT model every reef fish, only
# ones that could be confused for the target. They shelter in structure too,
# but are less tied to it than lionfish.
NATIVE_OCCUPANCY = {
    "crevice": 4.0, "overhang": 3.5, "coral_head": 4.0,
    "rubble": 2.5, "seagrass": 2.0, "sand": 1.0,
}
NATIVE_RATIO = 1.5      # confusable natives per target fish. ASSUMPTION.

# Between dives the reef does not hold still.
#
# MOVEMENT: lionfish have small home ranges and high site fidelity, so they
# shift within a neighbourhood rather than roaming. DRIFT_CELLS is the
# standard deviation of that shift, in 5 m cells, per dive. ASSUMPTION.
#
# RECRUITMENT: culled reefs refill. New individuals arrive as larvae and from
# neighbouring reefs, settling by the same habitat preference as the
# residents. RECRUIT_RATE is the fraction of the ORIGINAL population that
# arrives per dive interval. ASSUMPTION; the literature documents that
# recolonisation happens within months but gives no rate we can lift.
DRIFT_CELLS = 2.0
RECRUIT_RATE = 0.06


def _smooth(a, passes=3):
    for _ in range(passes):
        a = (a + np.roll(a, 1, 0) + np.roll(a, -1, 0)
             + np.roll(a, 1, 1) + np.roll(a, -1, 1)) / 5.0
    return a


# How strongly habitat complexity suppresses detection.
# 0.95 = strong effect (our default), 0.0 = detection identical everywhere.
# The published figure is the reef-wide AVERAGE (15.9%); how it splits
# across habitats is our assumption, so it is exposed as a setting.
DEFAULT_CONTRAST = 0.95


def _raw_visibility(contrast=DEFAULT_CONTRAST):
    """How detectable a fish is in each habitat, before calibration.
    Falls with structural complexity (Green et al. 2013)."""
    return np.array([1.0 - contrast * P.RUGOSITY[h] for h in HABITATS])


def _calibration_scale(contrast=DEFAULT_CONTRAST):
    """Scale the detection curve so the population-weighted mean detection
    probability equals the published 15.9% (Wassermann et al. 2015).

    Averaged over where fish actually are (habitat-weighted by occupancy)
    and over distance within the camera's range.
    """
    occ = np.array([P.OCCUPANCY[h] for h in HABITATS]) * AREA_SHARE
    occ = occ / occ.sum()                      # where fish are, by habitat
    dists = np.arange(0, P.VIS_RADIUS + 1)
    weights = np.maximum(dists, 0.5)           # more cells lie further out
    weights = weights / weights.sum()
    falloff = float((np.exp(-dists / P.SIGHT_DECAY) * weights).sum())
    mean_raw = float((_raw_visibility(contrast) * occ).sum()) * falloff
    return P.DETECTION_OVERALL / mean_raw


def visibility_for(contrast=DEFAULT_CONTRAST):
    """Per-habitat detection probability, always averaging to 15.9%."""
    return np.clip(_raw_visibility(contrast) * _calibration_scale(contrast),
                   0.0, 0.98)


SCALE = _calibration_scale()
VISIBILITY = visibility_for()


class Reef:
    def __init__(self, n=60, density_per_ha=None, n_fish=None, seed=0,
                 contrast=DEFAULT_CONTRAST, occupancy=None,
                 knowledge_error=0.25, native_ratio=NATIVE_RATIO):
        """occupancy: habitat -> relative likelihood of sheltering the target.
        Defaults to params.OCCUPANCY. The robot is given these same numbers as
        its prior, so we perturb the simulator's truth by knowledge_error
        (lognormal sigma) to avoid handing it perfect knowledge."""
        self.n = n
        self.contrast = contrast
        self.visibility = visibility_for(contrast)
        self.rng = np.random.default_rng(seed)

        field = _smooth(self.rng.random((n, n)), passes=4)
        field = (field - field.min()) / (np.ptp(field) + 1e-12)
        q = np.quantile(field, np.cumsum(AREA_SHARE)[:-1])
        self.habitat = np.digitize(field, q)

        rows = np.linspace(8, 55, n).reshape(-1, 1)
        self.depth = rows + _smooth(self.rng.random((n, n)), 3) * 20 - 10

        self.area_ha = (n * P.CELL_M) ** 2 / 10_000.0
        if n_fish is None:
            dens = P.DENSITY_PER_HA if density_per_ha is None else density_per_ha
            n_fish = max(1, int(round(dens * self.area_ha)))

        occ_src = dict(occupancy or P.OCCUPANCY)
        err = np.random.default_rng(seed + 77).lognormal(
            0.0, knowledge_error, size=len(HABITATS))
        self.occupancy = {h: occ_src[h] * e for h, e in zip(HABITATS, err)}
        w = np.array([self.occupancy[h] for h in HABITATS])[self.habitat].astype(float)
        w /= w.sum()
        idx = self.rng.choice(n * n, size=min(n_fish, n * n), replace=False,
                              p=w.ravel())
        self.fish = set(map(tuple, np.array(np.unravel_index(idx, (n, n))).T))
        self.n_fish_initial = len(self.fish)

        # confusable native fish, placed on their own habitat preference
        nw = np.array([NATIVE_OCCUPANCY[h] for h in HABITATS])[self.habitat].astype(float)
        nw /= nw.sum()
        n_nat = int(round(len(self.fish) * native_ratio))
        free = np.ones(n * n, dtype=bool)
        for (r, c) in self.fish:
            free[r * n + c] = False
        p = nw.ravel() * free
        p = p / p.sum()
        nidx = self.rng.choice(n * n, size=min(n_nat, int(free.sum())),
                               replace=False, p=p)
        self.natives = set(map(tuple, np.array(np.unravel_index(nidx, (n, n))).T))
        self.n_natives_initial = len(self.natives)

    def visibility_map(self):
        return self.visibility[self.habitat]

    def p_detect(self, cell, dist_cells):
        return (self.visibility[self.habitat[cell]]
                * np.exp(-dist_cells / P.SIGHT_DECAY))

    def cells_in_view(self, pos, radius=P.VIS_RADIUS):
        r0, c0 = pos
        out = []
        for dr in range(-radius, radius + 1):
            for dc in range(-radius, radius + 1):
                r, c = r0 + dr, c0 + dc
                if 0 <= r < self.n and 0 <= c < self.n:
                    d = np.hypot(dr, dc)
                    if d <= radius:
                        out.append(((r, c), d))
        return out

    def scan(self, pos, radius=P.VIS_RADIUS):
        """Look around. Returns (cell, kind, p_detect) where kind is
        'target', 'native' or None.

        kind=None means 'saw nothing', which at ~16% detection is very weak
        evidence that nothing is there. kind='native' means the camera picked
        up something fish-shaped that is NOT the target: whether that gets
        killed depends on whether the searcher checks before acting.
        """
        res = []
        for cell, d in self.cells_in_view(pos, radius):
            pd = self.p_detect(cell, d)
            kind = None
            if cell in self.fish and self.rng.random() < pd:
                kind = "target"
            elif cell in self.natives and self.rng.random() < pd:
                kind = "native"
            res.append((cell, kind, pd))
        return res

    def remove(self, cell):
        self.fish.discard(cell)

    def remove_native(self, cell):
        self.natives.discard(cell)

    # ---------- between dives ----------

    def _habitat_weights(self):
        w = np.array([self.occupancy[h] for h in HABITATS])[self.habitat]
        return w.astype(float)

    def drift(self, sigma=DRIFT_CELLS):
        """Fish shift within their home range between dives.

        A move is biased toward better habitat: of a few candidate offsets we
        keep the one with the best occupancy weight. Lionfish do not wander
        at random, they relocate to another piece of shelter.
        """
        if sigma <= 0:
            return
        w = self._habitat_weights()
        for pop, setter in ((self.fish, "fish"), (self.natives, "natives")):
            moved = set()
            for (r, c) in pop:
                best, best_w = (r, c), -1.0
                for _ in range(3):
                    dr = int(round(self.rng.normal(0, sigma)))
                    dc = int(round(self.rng.normal(0, sigma)))
                    nr = min(max(r + dr, 0), self.n - 1)
                    nc = min(max(c + dc, 0), self.n - 1)
                    if (nr, nc) in moved:
                        continue
                    if w[nr, nc] > best_w:
                        best, best_w = (nr, nc), w[nr, nc]
                moved.add(best)
            setattr(self, setter, moved)

    def recruit(self, rate=RECRUIT_RATE):
        """New arrivals settle by habitat preference, as larvae do."""
        if rate <= 0:
            return 0
        n_new = int(round(self.n_fish_initial * rate))
        if n_new <= 0:
            return 0
        w = self._habitat_weights().ravel().copy()
        occupied = self.fish | self.natives
        for (r, c) in occupied:
            w[r * self.n + c] = 0.0
        if w.sum() <= 0:
            return 0
        w /= w.sum()
        idx = self.rng.choice(self.n * self.n,
                              size=min(n_new, int((w > 0).sum())),
                              replace=False, p=w)
        for cell in map(tuple, np.array(np.unravel_index(idx, (self.n, self.n))).T):
            self.fish.add(cell)
        return len(idx)

    def between_dives(self, sigma=DRIFT_CELLS, rate=RECRUIT_RATE):
        self.drift(sigma)
        return self.recruit(rate)
