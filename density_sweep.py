"""At what fish density does smart search actually start to matter?

Culling programmes drive density down. The first removals are easy; the
endgame is where search time dominates. This finds where our planner earns
its place.
"""
import numpy as np
from reef import Reef
from belief import Belief
import planner, baseline

START, SEEDS = (2, 2), 25
DENSITIES = [1, 2, 5, 10, 25, 50, 100]

print(f"\n  9 ha reef, 40 min dive, capacity 10, detection 15.9%")
print(f"  {SEEDS} reefs per density\n")
print(f"  {'fish/ha':>8} {'n fish':>7} | {'sweep':>7} {'ours':>7} {'ratio':>6} | "
      f"{'sweep t':>8} {'ours t':>7}")

for dens in DENSITIES:
    sw, ou, swt, out = [], [], [], []
    for s in range(SEEDS):
        r = Reef(density_per_ha=dens, seed=s)
        nf = r.n_fish_initial
        res = baseline.run_dive(r, start=START, seed=s)
        sw.append(res["caught"]); swt.append(res["minutes"])
        r = Reef(density_per_ha=dens, seed=s)
        res = planner.run_dive(r, Belief(r, expected_fish=nf), start=START, seed=s)
        ou.append(res["caught"]); out.append(res["minutes"])
    nf = int(round(dens * 9.0))
    print(f"  {dens:>8} {nf:>7} | {np.mean(sw):>7.2f} {np.mean(ou):>7.2f} "
          f"{np.mean(ou)/max(np.mean(sw),1e-9):>6.2f} | "
          f"{np.mean(swt):>8.1f} {np.mean(out):>7.1f}")
print()
