# Reef Savior

Autonomous search planning for invasive species culling robots.

## The problem

Robots that kill invasive lionfish already exist — RSE's Guardian LF1 stuns them
with electrodes and vacuums them in. But it's a **human-piloted ROV**. An operator
drives it by joystick through a camera feed. Early testing: **15 fish in 48 hours**.

The killing works. The bottleneck is **search** — hunting across a reef hundreds of
metres wide through a 10-metre window of underwater visibility, with no GPS.

## What this does

Gives the robot a brain that decides where to look.

1. **Probability map** of the reef, built from habitat type
2. **Planner** that maximises expected catch per minute of battery
3. **Bayesian updating** after every scan — "glanced into a dark crevice and saw
   nothing" is weak evidence, so that cell stays worth revisiting
4. **Confidence-gated kills** — below threshold, it asks a human. One operator
   supervises ten robots instead of driving one

## Why it isn't an LLM wrapper

| Component | What it is |
|---|---|
| Belief updates | Bayes' rule |
| Path selection | Decision theory under budget constraints |
| Habitat priors | Claude, turning ecology literature into numbers |
| Species ID | Vision model with a confidence threshold |

The planner runs with the API switched off. It just doesn't know anything about
fish until Claude tells it.

## Data

- **GBIF / USGS NAS** — 45,000+ georeferenced *Pterois volitans* sightings
- **Allen Coral Atlas** — global benthic and geomorphic reef habitat, 5m resolution

Fish placement is simulated for evaluation.

## Setup

```bash
uv venv --python 3.12
source .venv/bin/activate
uv pip install numpy pandas matplotlib streamlit requests anthropic python-dotenv
python fetch_sightings.py
streamlit run app.py
```

Put your key in `.env` as `ANTHROPIC_API_KEY=...`

## Built at

Lighthouse × Two Percent hackathon, Boston, Dec 19–20 2026.
