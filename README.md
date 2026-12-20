# Reef Savior

Autonomous search planning for invasive species culling robots.

**Theme: Physical AI.** A robot senses a reef through a camera, decides where to
go next and what to act on, and updates what it believes from what it sees.
Built and demonstrated in a simulator we wrote ourselves.

**Team:** Siddharth Bhalla, Michael Huang, Raveen Prabhu.
Built at the Lighthouse x Two Percent hackathon, Boston, 19-20 December 2026.

Live demo: https://reef-savior.streamlit.app/
Landing page: https://itsraveen.github.io/reef-savior/

## The problem

Robots that kill invasive lionfish already exist. RSE's Guardian LF1 stuns them
with electrodes and vacuums them in. But it is a human-piloted ROV: an operator
sits on a boat driving it by joystick through a camera feed for the whole dive.
Early testing produced 15 fish in 48 hours.

The killing was never the bottleneck. Searching is. A reef is hundreds of metres
across, underwater visibility is about ten metres, there is no GPS, and published
surveys show a diver swimming past a sheltering lionfish spots it only about 16%
of the time.

We built the part that decides where to look and what to act on.

## What this does

1. **Habitat priors.** A language model reads the ecology literature and turns it
   into an occupancy number for every habitat class: crevices and overhangs high,
   open sand near zero. Worth 29% more fish removed.
2. **A belief map with Bayesian updating.** Every 5 m cell carries a probability,
   updated after each look with the detection probability for that habitat, around
   240 updates per dive. Seeing nothing in a crevice is a 6% look, so the cell
   barely moves and stays worth revisiting. Seeing nothing over sand is a 98% look,
   so the cell goes cold for good.
3. **Decision-theoretic routing.** Destinations are scored by expected catch along
   the whole route divided by route time, because the robot scans while travelling.
4. **A confidence-gated kill.** Claude reads the camera frame before the robot
   acts. Below 0.80 confidence it does nothing and refers to a human. Worth 10%
   more fish and 60 native lives.

No model sits in the control loop. The planner runs with the network down.

## Results

Three searchers, identical reefs, identical fish in identical places. Six dives,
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
98%. Identification was blind-tested on 28 real field photographs with the
filename mapping withheld: 13 lionfish culled, 12 natives spared, 0 natives
killed, 0 lionfish missed, 3 declined.

`docs/write-up.md` has the full method, the ablations, and the five things we got
wrong during the build.

## Running it on a laptop

```bash
uv venv --python 3.12 && source .venv/bin/activate
uv pip install -r requirements.txt
streamlit run app.py
```

No API key needed. Everything runs from cached data: priors fall back to a
hardcoded table and identification reads cached verdicts from
`data/id_cache.json`. With a key in `.env` (see `.env.example`), `brain.py`
fetches priors live and `identify.py` classifies images through the API.

Reproduce the numbers:

```
python run_compare.py          the headline comparison and ablations
python benchmark.py            all 40 reefs
python fleet.py                how the advantage changes with fleet size
python identify.py --report    blind classification scorecard
python dynamics_test.py        does the advantage survive fish movement
python contrast_test.py        does it survive a flatter detection model
python surface_test.py         how surfacing cost changes identification value
python pilot_sensitivity.py    how much the operator's memory matters
python seeds.py                which reefs are representative
```

Random seeds are fixed, so every number above reproduces exactly.

## Built before the event

Nothing. Every file here was written between 9:00 AM and midnight on Saturday
19 December 2026, and the commit history in `.git/` shows the whole build. We
reused no earlier code of our own.

Third-party libraries, all standard and installed from PyPI: numpy, pandas,
matplotlib, altair, streamlit, requests, anthropic, python-dotenv.

## AI tools used

Claude was used as a coding assistant throughout the build, and is part of the
product itself: `brain.py` queries it for habitat priors, `identify.py` queries
it for species identification. Every author can explain how the code works.

## Data and licences

- Detection probability: Wassermann et al. 2015, Turks and Caicos
- Habitat classes and 5 m resolution: Allen Coral Atlas
- Lionfish occurrence records: GBIF and USGS NAS
- Human culler bycatch: Anderson et al. 2017, Belize
- Robot capacity and field result: RSE Guardian LF1 published figures
- Prices and bounty rates: public derby and retail listings
- The 28 camera frames: iNaturalist contributors, 19 CC BY, 4 CC BY-SA, 5 with
  no rights reserved. Per-photo credit in `data/images/photo-credits.csv`.

The reef, fish placement, robot movement and battery are simulated. Every numeric
constant in `params.py` is marked SOURCE or ASSUMPTION.

## Safety

The robot never acts on its own judgement when unsure. Below 0.80 identification
confidence it takes no action and refers the frame to a human, about 21 times
across six dives. Battery is a hard constraint: a surfacing trip that will not
fit in the remaining charge is not attempted and the dive ends instead.
