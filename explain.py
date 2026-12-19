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
3,600 locations in their head.

**4. It checks what it is about to kill.**
A reef is full of fish, and several of them look like lionfish. Scorpionfish
in particular are spiny, mottled and sit motionless on the bottom. Before the
robot acts, Claude looks at the camera frame and says what it sees and how
sure it is. Below a confidence threshold the robot does nothing and flags the
frame for a person.

This matters more than it sounds. The robot can only hold ten fish before it
has to surface, so every scorpionfish it grabs is a slot it cannot spend on a
lionfish. A robot that searches brilliantly but cannot tell the species apart
simply fills its tank faster with the wrong animal.

## Why it matters commercially

Killing the first half of the lionfish on a reef is easy, because they're
everywhere. The second half is what breaks culling programmes, because the
robot spends its battery swimming over empty reef.

**Our advantage grows exactly as the problem gets harder.** On a crowded
reef we are no better than anyone else. On a reef that has been worked for a
season, across 25 simulated reefs and six dives each, we remove **nearly
twice as many lionfish as a skilled operator and kill no native fish at
all**, where the operator kills 32.

And because reefs refill, this is not a one-off clearance job. Starting from
90 lionfish, a skilled operator leaves 94 after six dives: the population
grows despite the culling. Ours leaves 73. **Only one of those is a
business.**

And because the robot asks a person only when it is not sure what it is
looking at, **one person can supervise several robots instead of driving
one.** In those runs it asked for help on about 23 frames out of roughly 190.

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

Across 25 simulated reefs and 6 dives each:

Fish drift about 10 m between dives and the reef refills at 6% of its
original population per dive interval, so the reef does not hold still.

| | lionfish removed | native fish killed | held for a person | still on the reef |
|---|---|---|---|---|
| Coverage sweep | 24.8 | 34.8 | 0 | 95 |
| Human operator | 25.6 | 32.1 | 0 | 94 |
| Ours, with the check turned off | 25.6 | 34.4 | 0 | 94 |
| **Ours, full system** | **46.8** | **0.0** | 21.0 | **73** |

Read the last column before the first. Every reef started with 90 lionfish.
After six dives the sweep and the operator leave more fish than they found,
because they remove them more slowly than the reef refills. **Only ours
drives the population down.** That is the difference between a culling
programme that works and one that merely looks busy.

Note the third row. Searching better but acting without checking is barely
an improvement, because the gain is spent grabbing the wrong fish. The two
halves only work together.

## How the species identification was tested

The camera frames are 28 real field photographs from iNaturalist, all CC
licensed, half lionfish and half species a lionfish detector would plausibly
flag: scorpionfish, Nassau grouper, schoolmaster snapper, squirrelfish.

They were copied to shuffled, meaningless filenames and the mapping was
withheld until every verdict had been recorded, so folder and file names
could not give the answer away.

Acting only above 80% confidence:

| | |
|---|---|
| lionfish correctly culled | 13 |
| native fish correctly spared | 12 |
| native fish killed | 0 |
| lionfish missed | 0 |
| held for a person | 3 |

The three it refused to act on were two scorpionfish so well camouflaged
they could not be located in the frame at all, and one lionfish silhouetted
in shadow. It did not guess at any of them.

**Caveats:** 28 photographs is a small test set. The confidence values are
the model's own and are not calibrated. The lionfish photographs are mostly
clear while several of the others are genuinely cryptic, so the set is not
balanced for difficulty. Full detail is in `data/id_cache.json`.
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
| Species ID | Claude vision, thresholded at 0.80 confidence, verdicts cached |
| Narration | LLM |

**No neural network is in the control loop.** The planner runs with the API
unavailable; it simply starts from a uniform prior, which we measure as worth
1.18x.

## Evaluation

Three searchers run against byte-identical `Reef` instances: same habitat
field, same fish positions, same RNG stream for detection rolls. Only the
policy differs.

Ablations (25 reefs × 6 dives, 10 lionfish/ha plus 1.5× confusable natives):

σ_drift = 2 cells and 6% recruitment per dive interval.

| Configuration | lionfish | natives killed | held | left on reef |
|---|---|---|---|---|
| Coverage sweep (boustrophedon, randomised offset) | 24.8 | 34.8 | 0 | 95 |
| Simulated operator (habitat-greedy, 1-dive memory) | 25.6 | 32.1 | 0 | 94 |
| Ours, identification disabled | 25.6 | 34.4 | 0 | 94 |
| Ours, uniform prior | 38.3 | 0.0 | 15.7 | 82 |
| Ours, naive updates (miss ⇒ empty) | 42.6 | 0.0 | 19.1 | 77 |
| **Ours, full** | **46.8** | **0.0** | 21.0 | **73** |

Component contributions: identification ×1.8, habitat priors ×1.22,
Bayesian updating ×1.10. Starting population 90: only the full system ends
below it.

Sensitivity to the dynamics (`dynamics_test.py`), as ×sweep: static reef
2.11, drift only 1.95, recruitment only 2.06, both 1.85, heavy drift with
fast recruitment 1.89. Movement erodes the memory advantage by roughly a
tenth and does not reverse it. The identification gate dominates, because the
10-fish capacity is the binding constraint and a non-target consumes a slot
exactly as a target does. Search quality alone is worth little once
non-targets are present: ours with the gate disabled beats the sweep by only
×1.1 and loses to it outright on 28% of reefs.

## Identification

Frames are 28 CC-licensed iNaturalist photographs, 14 *Pterois* and 14
confusable non-targets (Scorpaenidae, *Epinephelus striatus*, *Lutjanus
apodus*, Holocentridae). Verdicts were produced by Claude Opus 5 in a Claude
Code session, not through the API; `identify.py` reproduces the same call
against the Messages API given a key.

Protocol: images were copied to shuffled opaque filenames with the mapping
withheld until every verdict was recorded. At τ = 0.80: 13 TP, 12 TN, 0 FP,
0 FN, 3 abstentions. The abstentions were two scorpionfish not locatable in
frame (0.40, 0.45) and one silhouetted lionfish (0.72).

The asymmetric loss is stated in the prompt: a missed lionfish can be taken
on a later dive, a dead native cannot be undone. Abstention is the designed
behaviour, not a failure mode.

n = 28 is small and self-reported confidence is uncalibrated; treat the
figures as indicative. The pairing of simulator ground truth to photograph
is ours, the verdict is the model's.

Sensitivity: varying habitat-detection contrast from 0.95 to 0.0 moves the
advantage only from 1.52x to 1.43x. The result is not an artefact of that
assumption.

## Known limitations

- Individual fish positions are sampled, not observed. No census exists.
- Drift and recruitment are modelled between dives, not within one. Both
  rates are assumptions; the literature documents that recolonisation
  happens but gives no rate we could lift.
- No hydrodynamics, no navigation drift, no obstacle avoidance.
- The aggregation boost after a catch is hand-tuned and contributes little
  (measured at under 5%).
- Identification verdicts are cached per photograph, so the same frame always
  yields the same call. A live classifier would vary run to run.
- The confusable-native ratio of 1.5 per target is an assumption and it
  drives the headline result. It is exposed as a slider.
- The pilot model is our construction. Its memory horizon is the single most
  consequential assumption in the comparison. See `pilot_sensitivity.py`.

## Repository

```
params.py     every constant, with source or ASSUMPTION marked
identify.py   species identification, cache, blind scoring report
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
