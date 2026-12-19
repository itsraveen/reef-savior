"""Plain-English explanation panels for the four tabs.

No jargon in HOW_IT_WORKS or AI_LAYER. TECHNICAL may assume an engineer.
METHOD is where every assumption is written down and argued with.
"""

HOW_IT_WORKS = """
## The problem we are solving

Invasive lionfish have taken over the Western Atlantic, the Caribbean and the
Gulf of Mexico. Someone released a few aquarium pets in the 1980s. They have
almost no predators here, a single female releases up to 30,000 eggs every few
days, and they eat the juvenile fish that keep a reef functioning. In parts of
the Bahamas there are now more than **390 lionfish per hectare**, roughly
eighteen times the density found anywhere in their native range.

Divers with spears work, but only down to about 40 metres. **Lionfish live as
deep as 300 metres.** Most of the population sits somewhere a human cannot go.

## Why this is a problem that stays unsolved

A robot that kills lionfish already exists. It corners a fish, stuns it between
two electrodes and vacuums it in. It holds ten before it has to surface. The
hard engineering was done in 2017.

**But a person has to drive it.** An operator sits on a boat with a controller,
watching a video feed, for the entire dive. In its first trials the robot took
**15 fish in 48 hours.**

The killing is not the bottleneck. **Finding them is.** Underwater you can see
about 10 metres. A reef is hundreds of metres across. There is no GPS. The fish
shelter inside crevices and under ledges, and research shows a diver swimming
past one spots it **only about 16% of the time.**

So the operator is searching a space the size of twenty football fields through
a porthole, mostly blind, paying for a boat and crew the whole time. And the
reef refills while they work.

## What we built

We do not build robots. **We build the part that decides where to look and
what to act on.**

Four things, none of which a human operator can do:

**1. It starts out knowing where fish live.**
Decades of published ecology say lionfish shelter in crevices and under ledges
and avoid open sand. We turn that into a number for every five-metre square of
reef, using free satellite habitat maps that already cover every shallow reef
on earth. The robot begins its first dive already knowing which tenth of the
reef is worth its time.

**2. It knows the difference between "empty" and "I could not see."**
When the robot looks into a dark crevice and sees nothing, it knows it only had
a 6% chance of spotting a fish in there, so it keeps that spot on the list.
When it looks across open sand and sees nothing, that was a 98% look and the
spot is genuinely clear. A conventional robot treats both the same and never
goes back.

**3. It does not forget.**
Across weeks of diving it remembers every square metre it has searched, how
well it searched it, and where it found fish. A human operator cannot hold
3,600 locations in their head.

**4. It checks what it is about to kill.**
A reef is full of fish and several of them look like lionfish. Scorpionfish in
particular are spiny, mottled and sit motionless on the bottom. Before the
robot acts, Claude looks at the camera frame and says what it sees and how sure
it is. Below a confidence threshold the robot does nothing and flags the frame
for a person.

This matters more than it sounds. The robot holds ten fish before it must
surface, so every scorpionfish it grabs is a slot it cannot spend on a
lionfish.

### Why this beats what exists today

| | Today | Reef Savior |
|---|---|---|
| Who decides where to look | a person on a joystick | the robot |
| What it knows before diving | nothing | published habitat ecology |
| Memory between dives | one person's recollection | every square metre, scored |
| Before it kills | no check | species checked, uncertain cases held |
| Operator load | one person per robot | one person per fleet |

## How we measure success

Three searchers run on **an identical reef, with identical fish in identical
places, and an identical camera.** The only thing that differs is how each one
decides where to go and whether to act. Anything you see is the strategy, not
luck.

We count three things over a six-dive campaign:

- **Lionfish removed.** The obvious one.
- **Native fish killed.** The cost nobody else counts. A dead grouper is a
  permanent loss and it also wastes a capacity slot.
- **How many lionfish are still on the reef at the end.** This is the one that
  actually matters, because the reef refills while you work.

## Why it matters commercially

Killing the first half of the lionfish on a reef is easy, because they are
everywhere. The second half is what breaks culling programmes, because the
robot spends its battery swimming over empty reef. **Our advantage grows
exactly as the problem gets harder.**

Across 25 simulated reefs and six dives each, we remove **nearly twice as many
lionfish as a skilled operator and kill no native fish at all**, where the
operator kills 32.

But the number to hold on to is this. Every reef starts with 90 lionfish. After
six dives, with the reef refilling as real reefs do, a skilled operator leaves
**94**. The population grew despite the culling. Ours leaves **73**.

**Only one of those is a business.** The other is a boat, a crew and a day rate
spent treading water.

And because the robot asks a person only when it is unsure, one operator can
supervise several robots rather than driving one. In those runs it asked for
help about 21 times out of roughly 190 sightings.

## Beyond lionfish

Nothing in the engine is specific to lionfish. Swap the species and the habitat
knowledge and the same system hunts purple sea urchins, which have destroyed
**more than 95% of Northern California's kelp forests** and closed a $44
million fishery. Any slow-moving invasive species where the cost is search
time rather than killing.
"""

# ----------------------------------------------------------------- technical

TECHNICAL = r"""
## What we start with

Before the first dive the robot has three things, and no observations at all.

**A habitat map.** The reef as a 60x60 grid of 5 m cells, each classified into
one of six classes: crevice, overhang, coral head, rubble, seagrass, sand. In
production this comes from the Allen Coral Atlas, which maps every shallow reef
on earth at exactly 5 m resolution. Here it is generated as smoothed noise cut
into those classes at realistic area shares.

**A habitat preference table.** One number per class: how likely a cell of that
type is to shelter the target species, relative to the others. Crevice 9.0,
sand 0.5, and so on.

**A sensor model.** How likely the camera is to spot a fish, as a function of
the cell's habitat and its distance from the robot.

That is all. No map of where fish are, because no such map exists.

## What a belief is, and how it changes

The belief is a single array, `P`, of shape `(60, 60)`. `P[r][c]` is the
robot's probability that a fish is in that cell. **The orange heat map on the
right panel is literally this array drawn as colour.**

It starts as the habitat table spread across the grid and scaled so the total
expected count matches how many fish we think are present. Then every scan
changes it.

```
scan -> update P -> score every cell -> move -> scan -> ...
```

about 240 times per dive. There is no separate planning phase; the path is an
output of this loop, not a route decided in advance.

## Seeing nothing is not the same as nothing being there

This is the idea the whole system turns on.

At 16% detection, a robot that swims past a lionfish misses it five times out
of six. So "I looked and saw nothing" is weak evidence, and **how weak depends
entirely on how good the look was.**

The robot therefore records, for every cell it scans, the probability `d` that
it *would* have seen a fish had one been there. `d` depends on the habitat and
the range:

```
d = visibility[habitat] * exp(-distance / SIGHT_DECAY)
```

A clear look across open sand gives `d = 0.95`. A glance into a dark crevice
from 8 m gives `d = 0.06`. Then:

| | prior | d | posterior |
|---|---|---|---|
| clear look at open sand | 0.08 | 0.95 | **0.004** |
| glance into a dark crevice | 0.08 | 0.06 | **0.075** |

Same observation. The sand cell is ruled out. The crevice has barely moved, so
the robot will come back to it.

A coverage sweep has no way to express this. It marks both cells searched and
never returns, and in the second case the fish is still sitting there.

## Bayesian updating, concretely

Bayes' rule is a recipe for changing a belief when evidence arrives, in
proportion to how strong that evidence is. For a scan that found nothing:

```
P(fish | no detection) = P(fish)(1 - d) / [ P(fish)(1 - d) + (1 - P(fish)) ]
```

Three operations. `belief.py`, line 57. Read it as: the odds of a fish being
present get multiplied by `(1 - d)`, the chance it would have hidden from that
particular look. A thorough look multiplies by 0.05. A poor look multiplies by
0.94.

On a detection the cell resets to half its prior and neighbours within three
cells are boosted, because lionfish aggregate. That part is a modelling choice,
not derived, and it is measured as contributing under 5%.

Over a campaign the belief map stops resembling the habitat map. Cells that
were searched carefully go cold even though they are still crevices; cells near
a catch glow brighter than their habitat alone would justify. That divergence
is the robot's accumulated knowledge, and it is what the "What it has learned"
view draws.

## What is learned and what is not

| Component | Implementation |
|---|---|
| Belief update | Bayes' rule, closed form. Nothing is trained. |
| Path selection | Decision-theoretic argmax over sampled destinations |
| Habitat priors | Produced by a language model from ecology literature |
| Species identification | Claude vision, thresholded at 0.80 confidence |

**No neural network sits in the control loop.** The planner runs with the
network unavailable; it simply starts from a uniform prior, which we measure as
costing a factor of 1.22.

The planner scores a destination by the catch expected along the whole route
divided by the time that route takes, because the robot scans continuously
while travelling, so transit is not dead time. The expected-gain map is a
convolution of the belief with the sensor kernel, about 90k float operations
per replan.

## Evaluation, and what counts as success

All searchers run against byte-identical reefs: same habitat field, same fish
positions, same random stream for detection rolls. Only the policy differs.

σ_drift = 2 cells and 6% recruitment per dive interval.

| Configuration | lionfish | natives killed | held | left on reef |
|---|---|---|---|---|
| Coverage sweep (boustrophedon, randomised offset) | 24.8 | 34.8 | 0 | 95 |
| Simulated operator (habitat-greedy, 1-dive memory) | 25.6 | 32.1 | 0 | 94 |
| Ours, identification disabled | 25.6 | 34.4 | 0 | 94 |
| Ours, uniform prior | 38.3 | 0.0 | 15.7 | 82 |
| Ours, naive updates (miss implies empty) | 42.6 | 0.0 | 19.1 | 77 |
| **Ours, full** | **46.8** | **0.0** | 21.0 | **73** |

**lionfish** is target individuals removed over six dives. Higher is better,
but on its own it is a misleading number, which is why we report the rest.

**natives killed** is non-target individuals destroyed. Zero is the only
acceptable value in a conservation context, and it is also an efficiency
measure: every one of them consumed a capacity slot.

**held** is frames where the model's confidence fell below 0.80 and the robot
declined to act, passing the frame to a person. This is not a failure count. It
is the size of the human workload, and it is what makes one operator per fleet
possible instead of one per robot.

**left on reef** is the standing population after six dives, starting from 90.
**This is the success criterion.** Removing fish is only useful if you remove
them faster than they arrive. The sweep and the operator do not, so their
reefs end up with more lionfish than they started with. Ours ends at 73.

Component contributions: identification x1.8, habitat priors x1.22, Bayesian
updating x1.10.

Row three is the result worth staring at. Searching better while acting
blindly is worth almost nothing, because the extra finds are spent on
non-targets. The two halves only work together.

### Sensitivity

Movement erodes the memory advantage and does not reverse it (`dynamics_test.py`,
as x sweep): static reef 2.11, drift only 1.95, recruitment only 2.06, both
1.85, heavy drift with fast recruitment 1.89.

Varying how strongly habitat suppresses detection, from our default down to
"detection is identical everywhere", moves the advantage only from 1.52 to 1.43
(`contrast_test.py`). The result is not an artefact of that assumption.

Giving the simulated operator perfect recall of every location across all
dives makes them match us exactly. That is the honest version of the claim:
**the algorithm is not smarter than a good diver, it just does not forget.**

## Known limitations

- Individual fish positions are sampled, not observed. No census exists.
- Drift and recruitment are modelled between dives, not within one, and both
  rates are assumptions.
- No hydrodynamics, no navigation drift, no obstacle avoidance.
- Identification verdicts are cached per photograph, so the same frame always
  returns the same call. A live classifier would vary run to run.
- The confusable-native ratio of 1.5 per target drives the headline result and
  is an assumption. It is exposed as a slider.
- The operator model is our construction. Its memory horizon is the single most
  consequential assumption in the comparison (`pilot_sensitivity.py`).

## Repository

```
params.py     every constant, with source or ASSUMPTION marked
reef.py       habitat, fish, natives, sensor model, drift and recruitment
belief.py     habitat priors and Bayesian updates
planner.py    expected-gain map, route scoring, identification gate
baseline.py   coverage sweep
pilot.py      simulated human operator
identify.py   species identification, cache, blind scoring report
brain.py      habitat priors from the ecology literature
live.py       generator variants for the interface
render.py     numpy to RGB, about 1.3 ms per panel
app.py        this interface
run_compare.py  dynamics_test.py  contrast_test.py  pilot_sensitivity.py
density_sweep.py  seeds.py  risk3.py  validate.py
```
"""

# ------------------------------------------------------------------ ai layer

AI_LAYER = """
## Where the AI actually is

Two places, and neither of them is the search algorithm.

**1. Turning ecology into numbers.** The planner needs one number per habitat
class: how likely is a crevice to hold a lionfish, compared with open sand?
That knowledge exists, but it exists as prose, scattered across decades of
published ecology. A language model reads it and produces the table. Measured
worth: a factor of **1.22**.

**2. Deciding what the camera is looking at.** Before the robot culls anything,
Claude looks at the frame and says what species it sees and how confident it
is. Below 0.80 the robot does not act and the frame goes to a person. Measured
worth: a factor of **1.8**, and the difference between killing 32 native fish
and killing none.

Everything else is classical: Bayes' rule for the belief map, decision theory
for the route. **The planner runs with no network at all.** That is deliberate.
A culling robot 300 metres down should not depend on an API call to decide
where to swim.

## What is NOT connected in this demo

**This demo makes no live AI calls. Nothing here is talking to a model right
now.** Everything runs from cached files, and here is exactly what is in them.

### Species identification: real Claude verdicts, cached

The 28 camera frames are real CC-licensed field photographs from iNaturalist,
14 lionfish and 14 species a lionfish detector would plausibly flag.

**Claude classified every one of them.** Those verdicts, the species, the
confidence and the one-line reasoning, are what you see on the camera panel.
They are genuine model output, not invented numbers.

Two honest details:

- They were produced by Claude in a development session rather than through the
  Anthropic API, because we had no API credits. Same model, same images, same
  prompt. `identify.py` makes the identical call through the API given a key.
- They are **cached**, so the same photograph always produces the same verdict.
  A live classifier would vary slightly between runs.

To be precise about a phrase people often reach for: **we did not train
anything.** There is no training, no fine-tuning, no dataset of ours. We asked
a general-purpose model to look at photographs, and recorded what it said.

### Habitat priors: currently a hand-written fallback

This one we have to be blunt about. `brain.py` is written and works, but it
needs an API key we do not have, so **the habitat numbers currently in the
system were written by hand**, not generated by a model.

The interface labels them "hardcoded fallback, not model-generated" wherever
they appear. Press **Refresh habitat knowledge** with a key in a `.env` file
and they are replaced by live model output, with a justification and a
confidence for each class.

So of the two AI components, one is running on real model output and one is
standing in for it. We would rather say that than blur it.

### The simulation itself

The reef, the fish, the camera and the robot are all simulated. There is no
ocean, no hardware and no field trial. The Physical AI track is
simulation-based, and every number in Method and sources is marked as either
published or assumed.

## How the identification was tested

Honest evaluation needs the answer hidden. The photographs sit in folders named
`lionfish/` and `others/`, and the filenames say things like
`spotted-scorpionfish-388616600.jpg`, so any evaluator reading the path knows
the answer before looking.

So they were copied to shuffled, meaningless names, `frame-01` to `frame-28`,
and the mapping was withheld until every verdict had been recorded.

At a 0.80 confidence threshold:

| | |
|---|---|
| lionfish correctly culled | 13 |
| native fish correctly spared | 12 |
| native fish killed | **0** |
| lionfish missed | **0** |
| held for a person | 3 |

The three it refused to act on were two scorpionfish so well camouflaged they
could not be located in the frame at all, and one lionfish silhouetted in
shadow. It did not guess at any of them.

**That is the behaviour we care about more than the accuracy.** The prompt
tells the model that a missed lionfish can be taken on a later dive while a
dead native cannot be brought back, and asks it to say so rather than guess
when the frame is unclear. It did.

28 photographs is a small test set, the confidence values are the model's own
and are not calibrated, and the lionfish photographs are mostly clearer than
the others. All of that is recorded in `data/id_cache.json`.
"""

# -------------------------------------------------------------------- method

METHOD = """
## What is real and what we chose

We are a simulation. Every number below is either taken from published research
or chosen by us, and we have marked which. The full list with citations is in
`params.py`.

### Taken from published research

| Figure | Value | Source |
|---|---|---|
| Chance of spotting a lionfish | 15.9% | Wassermann et al. 2015, distance sampling, Turks and Caicos |
| Detection falls in complex habitat | n/a | Green et al. 2013, *Coral Reefs* |
| Lionfish density | 0 to 390 per hectare | Green and Cote 2009; Whitfield et al. 2007; Anton et al. 2014 |
| Robot capacity | 10 fish per dive | RSE Guardian LF1 specification |
| Existing robot is human-piloted | n/a | RSE and press reporting, 2017 to 2024 |
| Reef habitat map resolution | 5 metres | Allen Coral Atlas, Lyons et al. 2024 |
| Camera frames | 28 photographs | iNaturalist, CC licensed, credits in data/images |

### Chosen by us

Battery life (40 minutes), robot speed, camera range, the habitat preference
weights, how detection splits between easy and hard habitat, how many
confusable native fish share the reef, how far fish drift between dives, and
how fast the reef refills.

### What nobody can know

**There is no census of where every lionfish on a reef is.** If one existed you
would not need a search algorithm. So individual fish positions are sampled
from published densities and habitat preferences. This is standard practice for
evaluating search methods, and it is the one thing in here that could not be
fixed with more time or money.

## The assumptions that worry us, and why we shipped anyway

Being able to list your own weak points is worth more than pretending you have
none. These are ours, in order of how much they matter.

### 1. Confusable natives per lionfish (we used 1.5)

**Why it matters more than anything else.** The identification step is worth a
factor of 1.8, and that entire factor comes from not wasting capacity on
non-targets. Set this to zero and identification becomes pointless. Set it to
3 and it becomes overwhelming.

**Why we went ahead.** Real reefs hold far more non-target fish than
lionfish, so 1.5 is conservative if anything. We also only count species a
lionfish detector would plausibly flag, not every fish on the reef. And it is
a slider, so the effect can be seen rather than argued about.

### 2. Recruitment rate (we used 6% of the original population per dive)

**Why it matters.** It determines our best claim, that only our system drives
the population below where it started.

**Why we went ahead.** The literature documents clearly that culled reefs
refill within months, but gives no rate we could lift and apply to a 40-minute
dive interval. We picked a figure that produces plausible behaviour, exposed it
as a slider, and tested from 0 to 12%. The advantage holds across that whole
range. What changes is the standing-population claim, which only applies when
recruitment is non-zero, and we say so on the slide.

### 3. How strongly habitat hides fish (crevices 6%, sand 98%)

**Why it worries us.** The published 15.9% is a reef-wide average. The split
across habitats is ours, and that split is what makes "how good was that look"
meaningful. We may have assumed the thing that makes our method work.

**Why we went ahead.** We tested it. Flattening the split all the way to
"detection is identical everywhere" moves the advantage only from 1.52 to 1.43.
The result does not depend on it. This was the single most useful test we ran,
and we ran it because we expected it to go the other way.

### 4. The operator model

**Why it worries us.** We built the thing we are beating. Make the simulated
operator dim and we win by a mile.

**Why we went ahead.** We deliberately made them good: they read habitat by
eye, steer toward structure, avoid ground they covered this dive, and have
human-like variability. Then we tested their memory, the one assumption that
drives the comparison, from zero recall up to perfect recall across ten dives.
At perfect recall they match us exactly, and we report that rather than hiding
it, because it is the honest statement of what we built: not a cleverer diver,
a diver who does not forget.

### 5. Battery, speed and camera range

**Why it worries us.** No published endurance figure exists for the Guardian,
so three numbers that shape every dive are guesses.

**Why we went ahead.** They are the same for all three searchers. A wrong
battery life changes how many fish everyone catches; it does not change who
catches more. The comparison is robust to them in a way the absolute numbers
are not, so we report ratios and standing population rather than leaning on
raw counts.

## What we would do with another week

Plug in a real Allen Coral Atlas raster for a named reef instead of generated
habitat. Pull the GBIF sighting history for that reef into the prior. Get an
API key and run the habitat priors live. Build a photo set for a second species
and show the whole pipeline retarget. Replace cached identification with live
calls so the verdicts vary as they would in the field.
"""
