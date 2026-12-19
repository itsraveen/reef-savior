"""Does our advantage survive if the camera is more even across habitats?

The published 15.9% is a reef-wide average. How it splits between easy
habitat (sand) and hard habitat (crevices) is our assumption. This varies
that assumption. Every setting still averages 15.9%.
"""
import numpy as np
from reef import Reef, visibility_for, HABITATS
from belief import Belief
import planner, baseline, pilot

START, DENSITY, SEEDS, DIVES, RECALL = (2, 2), 10.0, 20, 6, 240

print(f"\n  {SEEDS} reefs, {DIVES} dives. All settings average 15.9% detection.\n")
print(f"  {'setting':<24} {'crevice':>8} {'sand':>7} | "
      f"{'sweep':>6} {'pilot':>6} {'ours':>6} | {'x sweep':>8} {'x pilot':>8}")

for contrast, label in [(0.95, "strong (our default)"), (0.70, "moderate"),
                        (0.40, "weak"), (0.00, "none - all equal")]:
    v = visibility_for(contrast)
    sw = pl = ou = 0
    for s in range(SEEDS):
        r = Reef(density_per_ha=DENSITY, seed=s, contrast=contrast)
        bel = Belief(r, expected_fish=r.n_fish_initial)
        ou += sum(planner.run_dive(r, bel, start=START, seed=s*10+d)["caught"]
                  for d in range(DIVES))
        r = Reef(density_per_ha=DENSITY, seed=s, contrast=contrast)
        sw += sum(baseline.run_dive(r, start=START, seed=s*10+d)["caught"]
                  for d in range(DIVES))
        r = Reef(density_per_ha=DENSITY, seed=s, contrast=contrast); mem = []
        for d in range(DIVES):
            res = pilot.run_dive(r, start=START, seed=s*10+d, prior_memory=mem)
            pl += res["caught"]; mem = res["path"][-RECALL:]
    sw, pl, ou = sw/SEEDS, pl/SEEDS, ou/SEEDS
    print(f"  {label:<24} {v[0]:>7.1%} {v[5]:>7.1%} | "
          f"{sw:>6.1f} {pl:>6.1f} {ou:>6.1f} | "
          f"{ou/sw:>8.2f} {ou/pl:>8.2f}")
print()
