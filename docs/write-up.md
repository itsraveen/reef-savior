# Reef Savior

Autonomous search planning for invasive species culling robots.

Live demo: https://reef-savior.streamlit.app/
Landing page: https://itsraveen.github.io/reef-savior/
Code: https://github.com/itsraveen/reef-savior

## The problem

Robots that kill invasive lionfish already exist. RSE's Guardian LF1 stuns them
and vacuums them in. But it is a human-piloted ROV: an operator sits on a boat
driving it by joystick through a camera feed for the whole dive. Early testing
produced 15 fish in 48 hours.

The killing was never the bottleneck. Searching is. A reef is hundreds of metres
across, underwater visibility is about ten metres, there is no GPS, and published
surveys show a diver swimming past a sheltering lionfish spots it only about 16%
of the time.

We built the part that decides where to look and what to act on.

## What it does

**1. Habitat priors.** A language model reads the ecology literature and turns it
into an occupancy number for every habitat class: crevices and overhangs high,
open sand near zero. These lay over free satellite habitat maps that already
cover every shallow reef on earth. Worth 29% more fish removed.

**2. A belief map with Bayesian updating.** Every five-metre cell carries a
probability. After each look the robot updates it with the detection probability
for that habitat, around 240 updates per dive. Seeing nothing in a crevice is a
6% look, so the cell barely moves and stays worth revisiting. Seeing nothing over
sand is a 98% look, so the cell goes cold permanently. A conventional robot treats
both identically and never returns.

**3. Decision-theoretic routing.** Candidate destinations are scored by total
expected catch along the route divided by route time, because the robot scans
continuously while travelling.

**4. A confidence-gated kill.** Before acting, Claude reads the camera frame.
Scorpionfish are spiny, mottled and motionless, and look very like a lionfish.
Below 0.80 confidence the robot does nothing and refers the frame to a person,
about 21 times across six dives. Worth 10% more fish and 60 native lives.

No model sits in the control loop. The planner runs with the network down.

## Results

Three searchers on identical reefs with identical fish in identical places. The
only difference is how each decides where to go and whether to act. Six dives,
25 reefs, 90 lionfish on nine hectares.

| Strategy | Removed | Natives killed | Held | Left on reef | Cost per fish |
|---|---|---|---|---|---|
| Coverage sweep | 33.7 | 48.5 | 0.0 | 86 | $95 |
| Human operator | 36.6 | 2.1 | 0.0 | 83 | $87 |
| Ours, no identification | 44.7 | 60.7 | 0.0 | 75 | |
| Ours, uniform prior | 38.0 | 0.4 | 15.9 | 82 | |
| Ours, naive updates | 44.5 | 0.5 | 17.3 | 76 | |
| **Ours, full system** | **49.1** | **0.4** | 20.8 | **71** | **$52** |

Across 40 randomly generated reefs we beat the operator on 88% and the sweep on
98%. Reefs refill at roughly 32 new arrivals over six dives, so the fourth column
matters most: an unguided sweep ends with more fish than it found.

## Identification, blind-tested

28 real CC-licensed field photographs from iNaturalist, 14 lionfish and 14
look-alikes. Files were copied to shuffled opaque names and the mapping withheld
until every verdict was recorded, so folder labels could not leak the answer.

At a 0.80 threshold: 13 lionfish culled, 12 natives spared, 0 natives killed,
0 lionfish missed, 3 frames declined.

Caveat recorded in `data/id_cache.json`: 3 of the 28 had been seen earlier in
development with filenames visible.

## What we got wrong

Every one of these made our own numbers worse.

**We made the human incompetent.** Our first simulated operator killed 32 native
fish. Published culling studies record no non-target bycatch, because lionfish are
unmistakable to a trained diver. Giving the operator 98% accuracy cut our margin
from 2.0x to 1.3x.

**We assumed the thing that made us win.** How detection difficulty splits across
habitats was our invention, not a published figure. Flattening it until detection
was identical everywhere moved the advantage from 1.52x to 1.43x. It survives, but
it is an assumption.

**A bug gave us free battery.** The robot surfaced to empty its hold without the
battery to do it, so dives ran 59 minutes on a 40-minute charge. Caught because
longer surfacing produced more fish, which cannot be true.

**Our fleet hypothesis was backwards.** We expected the advantage to grow with
more robots, since ours share a belief map. It shrinks, 1.51x to 1.11x, because
the reef runs out. The deployment answer is one robot on five reefs, not five on
one.

**Selling the catch does not pay.** A lionfish fetches about five dollars and
takes an hour of boat time to find. The catch covers under a tenth of trip cost.
The customer is a marine park, not a fish wholesaler.

**A simulated operator with perfect recall matches us exactly.** The algorithm is
not smarter than a good diver. It just does not forget.

## What is real and what is simulated

**Real:** the detection rate (Wassermann et al. 2015, Turks and Caicos), habitat
classes and 5 m resolution (Allen Coral Atlas), lionfish densities and fecundity,
the Guardian LF1's capacity and its 15-fish result, market prices and bounty
rates, and all 28 identification photographs.

**Simulated:** the reef itself, fish placement, robot movement, battery and
surfacing. Every constant in `params.py` is marked SOURCE or ASSUMPTION.

**Not built:** there is no strike model, no hit-probability estimate, and nothing
in this project learns or is trained. The only neural network is the vision call.

## Running it

```
pip install -r requirements.txt
streamlit run app.py
```

Works without an API key. Priors fall back to a hardcoded table and
identification reads cached verdicts from `data/id_cache.json`.

Reproduce the headline numbers:

```
python run_compare.py    # the table above
python benchmark.py      # 40 reefs
python fleet.py          # fleet sizes
python identify.py       # blind classification report
```

## Team

Siddharth Bhalla, Michael Huang, Raveen Prabhu.
Built at the Lighthouse x Two Percent hackathon, Boston, 19-20 December 2026.
