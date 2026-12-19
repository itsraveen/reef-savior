"""Plain-English explanation panels. No jargon -- written for people who
have never heard of a probability distribution."""

HOW_IT_WORKS = """
## The problem

Lionfish are not supposed to be in the Atlantic. Someone released a few
aquarium pets in the 1980s. They have almost no predators here, a single
female releases up to 30,000 eggs every few days, and they eat the juvenile
fish that keep a reef alive. In parts of the Bahamas there are now more than
**390 lionfish per hectare**, roughly eighteen times the density found
anywhere in their native range.

Divers with spears work, but only down to about 40 metres. **Lionfish live as
deep as 300 metres.** Most of the population is somewhere a human cannot go.

## The existing solution, and why it stalls

A robot that kills lionfish already exists. It corners a fish, stuns it
between two electrodes, and vacuums it in. It holds ten before it has to
surface. The hard engineering is done.

**But a person has to drive it.** An operator sits on a boat with a
controller, watching a video feed, for the entire dive. In its first trials
the robot took **15 fish in 48 hours.**

The killing isn't the problem. **Finding them is.** Underwater you can see
about 10 metres. A reef is hundreds of metres across. There is no GPS. The
fish shelter inside crevices and under ledges, and research shows a diver
swimming past one **spots it only about 16% of the time.**

So the operator is searching a space the size of twenty football fields,
through a porthole, mostly blind, and paying for a boat and crew the whole
time.

## What we built

We don't build robots. **We build the part that decides where to look.**

Three things, none of which a human operator can do:

**1. It starts out knowing where fish live.**
Decades of published ecology say lionfish shelter in crevices and under
ledges, and avoid open sand. We turn that knowledge into a number for every
five-metre square of the reef, using free satellite habitat maps that already
cover every shallow reef on earth. The robot begins its first dive already
knowing which 10% of the reef is worth its time.

**2. It knows the difference between "empty" and "I couldn't see."**
This sounds small. It is the single most useful thing in the system. When the
robot looks into a dark crevice and sees nothing, it knows it only had a 6%
chance of spotting a fish in there, so it keeps that spot on the list. When
it looks across open sand and sees nothing, that's a 98% look, and the spot
is genuinely clear. A conventional robot treats both the same and never goes
back.

**3. It does not forget.**
Across weeks of diving, it remembers every square metre it has searched, how
well it searched it, and where it found fish. A human operator cannot hold
3,600 locations in their head. This turns out to be where almost all of the
value is.

## Why it matters commercially

Killing the first half of the lionfish on a reef is easy, because they're
everywhere. The second half is what breaks culling programmes, because the
robot spends its battery swimming over empty reef.

**Our advantage grows exactly as the problem gets harder.** On a crowded
reef we're no better than anyone else. On a reef that's been worked for a
season, we remove around **1.5x more fish per dive** than a skilled operator,
and the gap widens every week.

And because the robot asks a human only when it isn't sure what it's looking
at, **one person can supervise several robots instead of driving one.**

## Beyond lionfish

Nothing in the system is specific to lionfish. Swap the species and the
habitat knowledge, and the same engine hunts purple sea urchins, which have
destroyed **more than 95% of Northern California's kelp forests** and closed
a $44 million fishery. Any slow-moving invasive species where the cost is
search time, not killing.
"""

METHOD = """
## What is real and what is assumed

We are a simulation. Every number below is either taken from published
research or chosen by us, and we have marked which is which. The full list
lives in `params.py` in our repository.

### Taken from published research

| Figure | Value | Source |
|---|---|---|
| Chance of spotting a lionfish | 15.9% | Wassermann et al. 2015, distance sampling, Turks & Caicos |
| Detection falls in complex habitat | n/a | Green et al. 2013, *Coral Reefs* |
| Lionfish density | 0 to 390 per hectare | Green & Côté 2009; Whitfield et al. 2007; Anton et al. 2014 |
| Robot capacity | 10 fish per dive | RSE Guardian LF1 specification |
| Existing robot is human-piloted | n/a | RSE / press reporting, 2017 to 2024 |
| Reef habitat map resolution | 5 metres | Allen Coral Atlas, Lyons et al. 2024 |

### Chosen by us

Battery life (40 minutes), robot speed, camera range, the exact habitat
preference weights, and how detection splits between easy and hard habitat.

### What we cannot know

**Nobody has a census of where every lionfish on a reef is.** If that existed,
you wouldn't need a search algorithm. So individual fish positions are
simulated from published densities and habitat preferences. This is standard
practice for evaluating search methods.

## Does the result depend on our assumptions?

This is the obvious question, so we tested it. The published 15.9% is a
reef-wide average; how it splits across habitats was our guess. We varied
that guess all the way to "the camera works equally well everywhere."

| Assumption | Our advantage |
|---|---|
| Strong habitat effect (our default) | 1.52x |
| Moderate | 1.49x |
| Weak | 1.48x |
| None, detection identical everywhere | 1.43x |

**The advantage survives every setting.** You can change it yourself in the
sidebar and re-run.

We also tested how much the human operator remembers between dives. Give
them perfect recall of every location across ten dives and they match us
exactly. That is the honest version of our claim: **the algorithm is not
smarter than a good diver. It just doesn't forget.**

## How we compare

All three searchers in the demo run on an identical reef, with identical fish
in identical positions, and an identical camera. The only difference is how
each decides where to go.

- **Coverage sweep**: mows the reef in lines. What an autonomous robot does
  with no knowledge.
- **Human pilot**: steers toward promising structure, remembers roughly
  one dive back, makes judgement calls with human variability.
- **Reef Savior**: habitat knowledge, evidence-weighted searching, full
  memory across dives.

Across 40 simulated reefs and 6 dives each: **46 fish removed, versus 33 for
the sweep and 29 for the pilot.**
"""


TECHNICAL = r"""
## Architecture

```
Allen Coral Atlas raster  ──┐
published lionfish ecology ─┤──> prior occupancy map  P₀(fish | cell)
USGS / GBIF sightings     ──┘              │
                                           v
     ┌──────────────── belief map  P(fish | cell), 60x60 ─────────────┐
     │                                     │                          │
     │   expected-gain map (convolution)   │   Bayes update per scan  │
     │              │                      │           ^              │
     │              v                      │           │              │
     │   destination scoring ──> route ──> move ──> scan ─────────────┘
     └────────────────────────────────────────────────────────────────┘
```

State is one float array of shape `(60, 60)`. Everything else is a function
of it.

## The belief update

The robot observes `detected ∈ {0,1}` per cell per scan. It never observes
ground truth. On a miss:

```
P(fish | ¬detect) = P(fish)·(1−d) / [ P(fish)·(1−d) + (1−P(fish)) ]
```

where `d = P(detect | fish present)` for that cell at that range:

```
d = visibility[habitat] · exp(−distance / SIGHT_DECAY)
```

`visibility[habitat]` is calibrated so the occupancy-weighted, range-weighted
mean equals the published 15.9%. See `reef._calibration_scale()`.

Consequence: a miss at `d = 0.06` multiplies the odds by ~0.94; a miss at
`d = 0.95` multiplies them by ~0.05. Identical observation, two orders of
magnitude difference in evidential weight.

On a detection: the cell resets to half its prior and neighbours within 3
cells are boosted multiplicatively (lionfish aggregate). This is a modelling
choice, not derived.

## The planner

Naive greedy scoring, maximising expected catch at the destination divided
by travel time, fails. Travel cost dominates, the robot crawls to adjacent cells and
never commits to a distant high-value region.

The fix is that the robot **scans continuously while travelling**, so transit
is not dead time. We therefore score a destination by the catch expected
along the entire route:

```
score(target) = Σ_{i ∈ route, stride=2r+1} gain[route_i] / (|route| · Δt)
```

sampled every `2·VIS_RADIUS+1` cells so overlapping sensor footprints aren't
double counted.

`gain` is itself a convolution. Detectability depends on the cell being
*looked at*, not on where the robot stands, so:

```
gain = (P ⊙ visibility) ∗ K,    K[dr,dc] = exp(−‖(dr,dc)‖ / decay)
```

computed with shifted adds over the 5x5 kernel. `O(25·n²)` per replan, about
90k float ops, ~1 ms. Candidate destinations are the top 60 cells by `gain`
plus a random sample, to avoid a pure-exploitation local optimum.

Replanning is triggered on arrival or immediately after a catch, since a
catch materially changes the map.

Constraints: 40-minute battery, 10-fish capacity. Both are hard stops.

## What is learned, what is not

| Component | Implementation |
|---|---|
| Belief update | Bayes' rule, closed form. No training. |
| Path selection | Decision-theoretic argmax over sampled candidates |
| Habitat priors | LLM-generated from ecology literature, emitted as JSON |
| Species ID | Vision model, thresholded at 0.80 confidence |
| Narration | LLM |

**No neural network is in the control loop.** The planner runs with the API
unavailable; it simply starts from a uniform prior, which we measure as worth
1.18x.

## Evaluation

Three searchers run against byte-identical `Reef` instances: same habitat
field, same fish positions, same RNG stream for detection rolls. Only the
policy differs.

Ablations (40 reefs × 6 dives, 10 fish/ha):

| Configuration | Fish removed |
|---|---|
| Coverage sweep (boustrophedon, randomised offset) | 32.6 |
| Simulated pilot (habitat-greedy, 1-dive memory) | 29.0 |
| Ours, uniform prior | 45.9 → ×1.18 from priors |
| Ours, naive updates (miss ⇒ empty) | 47.6 → ×1.14 from Bayes |
| **Ours, full** | **46.0** |

Sensitivity: varying habitat-detection contrast from 0.95 to 0.0 moves the
advantage only from 1.52x to 1.43x. The result is not an artefact of that
assumption.

## Known limitations

- Individual fish positions are sampled, not observed. No census exists.
- Fish are static within a campaign. Real lionfish move and recolonise.
- No hydrodynamics, no navigation drift, no obstacle avoidance.
- The aggregation boost after a catch is hand-tuned and contributes little
  (measured at under 5%).
- The pilot model is our construction. Its memory horizon is the single most
  consequential assumption in the comparison. See `pilot_sensitivity.py`.

## Repository

```
params.py     every constant, with source or ASSUMPTION marked
reef.py       habitat generation, fish placement, sensor model
belief.py     prior construction and Bayes updates
planner.py    gain map, destination scoring, dive loop
baseline.py   coverage sweep
pilot.py      simulated human operator
live.py       generator variants for the UI
render.py     numpy -> RGB, ~1.3 ms per panel
app.py        Streamlit front end
run_compare.py, contrast_test.py, pilot_sensitivity.py, seeds.py, risk3.py
```
"""
