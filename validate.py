"""Does the simulator reproduce the one real-world data point we have?

RSE reported the Guardian LF1 caught 15 lionfish in 48 hours of initial
testing (CBC / Associated Press, 2017). If our parameters are sane, a
human-piloted coverage sweep should land near that rate.
"""
import numpy as np
import params as P
from reef import Reef
import baseline

DIVES, REEFS = 20, 15

catches, minutes = [], []
for s in range(REEFS):
    r = Reef(seed=s)
    for d in range(DIVES):
        res = baseline.run_dive(r, start=(2, 2), seed=s * 100 + d)
        catches.append(res["caught"]); minutes.append(res["minutes"])

per_dive = np.mean(catches)
per_min = per_dive / np.mean(minutes)
print(f"\n  density {P.DENSITY_PER_HA:.0f}/ha, {P.BATTERY_MIN:.0f} min dives, "
      f"detection calibrated to {P.DETECTION_OVERALL:.1%}\n")
print(f"  simulated coverage sweep:  {per_dive:.2f} fish/dive")
print(f"                             {per_min*60:.2f} fish per hour underwater")
print(f"                             {per_min*60*48:.1f} fish per 48 h underwater")
print(f"\n  reported real-world:       15 fish in 48 h of testing\n")
