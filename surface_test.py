"""How much does the cost of surfacing change the picture?

When the hold is full the robot must ascend, hand over the catch and go back
down. On a shallow reef that is quick. The Guardian is rated to 700 feet, and
the whole argument for robots is reaching depths divers cannot, where a round
trip is expensive.

If surfacing is cheap, grabbing the wrong fish only wastes a trip. If it is
expensive, every wasted slot is minutes of battery, and identifying before
you grab becomes worth far more.
"""
import params as P
from reef import Reef
from belief import Belief
import planner, baseline, pilot, identify

REEFS, DIVES, DENSITY, RECALL = 12, 6, 10.0, 240
START = (2, 2)


def run(which, ident=True):
    t = n = 0.0
    for s in range(REEFS):
        r = Reef(density_per_ha=DENSITY, seed=s)
        b = Belief(r, expected_fish=r.n_fish_initial)
        ii = identify.make_identifier(seed=s, threshold=0.80) if ident else None
        mem = []
        for d in range(DIVES):
            if which == "sweep":
                res = baseline.run_dive(r, start=START, seed=s * 10 + d)
            elif which == "operator":
                res = pilot.run_dive(r, start=START, seed=s * 10 + d,
                                     prior_memory=mem)
                mem = res["path"][-RECALL:]
            else:
                res = planner.run_dive(r, b, start=START, seed=s * 10 + d,
                                       identify=ii)
            t += res["caught"]; n += res["natives"]
            r.between_dives(sigma=2.0, rate=0.06)
    return t / REEFS, n / REEFS


print(f"\n  {REEFS} reefs, {DIVES} dives. Surfacing time is the round trip to "
      f"empty a full hold.\n")
print(f"  {'surfacing':>10} | {'sweep':>7} | {'operator':>9} | "
      f"{'ours no ID':>11} | {'ours':>7} | {'ID worth':>9}")
for mins, label in [(2.0, "2 min"), (6.0, "6 min"), (12.0, "12 min"),
                    (20.0, "20 min")]:
    P.SURFACE_MIN = mins
    import importlib
    for m in (planner, baseline, pilot):
        importlib.reload(m)
    sw, _ = run("sweep")
    op, _ = run("operator")
    no, non = run("ours", ident=False)
    ou, _ = run("ours")
    print(f"  {label:>10} | {sw:>7.1f} | {op:>9.1f} | "
          f"{no:>5.1f} +{non:>4.0f}nat | {ou:>7.1f} | {ou/max(no,1e-9):>8.2f}x")
print("\n  'ours no ID' shows lionfish removed plus native fish killed.\n")
