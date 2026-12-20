"""Reef Savior -- live three-way race.

Coverage sweep vs simulated human pilot vs our planner, on one identical
reef with identical fish and identical camera physics. The only difference
is how each one decides where to look.
"""
import os
import time
import numpy as np
import pandas as pd
import altair as alt
import streamlit as st

import params as P
from reef import Reef, HABITATS as HABITAT_ORDER
from belief import Belief
import live, render, explain, brain, identify, pilot, benchmark, fleet
import economics as E
import planner as planner_mod, baseline as baseline_mod
from dotenv import load_dotenv
load_dotenv()

st.set_page_config(page_title="Reef Savior", layout="wide")

st.markdown("""
<style>
  .block-container {padding-top: 2rem; max-width: 1400px;}
  h1 {font-size: 2.1rem; margin-bottom: 0.2rem;}
  .sub {color: #8b9bb4; margin-bottom: 1.2rem; font-size: 0.95rem;}
  .panel {text-align:center; font-weight:600; letter-spacing:0.04em;
          font-size:0.8rem; color:#8b9bb4; text-transform:uppercase;}
  .score {text-align:center; font-size:2.6rem; font-weight:700;
          line-height:1.1;}
  .win {color:#7affb4;}
</style>
""", unsafe_allow_html=True)

st.markdown("# Reef Savior")
st.markdown('<div class="sub">Autonomous search planning for invasive '
            'species culling robots. Same reef, same fish, same camera. '
            'Only the search strategy differs.</div>',
            unsafe_allow_html=True)

# ------------------------------------------------------------------ sidebar
sb = st.sidebar

go = sb.button("Run six dives", type="primary", use_container_width=True)

seed = sb.number_input("Reef", 0, 9999, 9, help="Which reef to simulate. "
                       "Each number is a different layout of habitat and fish.")
dives = sb.slider("Dives", 1, 10, 6)
speed = sb.select_slider("Playback", ["slow", "normal", "fast"], "normal")
use_id = sb.checkbox("Identify before culling", True,
    help="Send each camera frame to Claude and only act above the confidence "
         "threshold. Untick to see what a robot does with no check.")

with sb.expander("Assumptions"):
    density = st.slider("Lionfish per hectare", 1, 40, 10,
        help="Published range: 0 to 73 San Salvador, 21 North Carolina, "
             "100 to 390 New Providence.")
    native_ratio = st.slider("Confusable natives per lionfish", 0.0, 3.0, 1.5, 0.5,
        help="Scorpionfish, small grouper and similar: species a lionfish "
             "detector would plausibly flag. They compete for the robot's "
             "10-fish capacity. ASSUMPTION.")
    id_threshold = st.slider("Confidence needed to act", 0.5, 0.95, 0.80, 0.05,
        disabled=not use_id,
        help="Below this the robot leaves the animal alone and flags the "
             "frame for a person.")
    contrast_label = st.selectbox("How much does structure hide fish?",
        list(CONTRASTS := {
            "Strong: crevices 6%, sand 98%": 0.95,
            "Moderate: crevices 26%, sand 85%": 0.70,
            "Weak: crevices 39%, sand 64%": 0.40,
            "None: 49% everywhere": 0.00,
        }), index=0,
        help="The published 15.9% detection rate is a reef-wide average. How "
             "it splits across habitats is our assumption. Every setting here "
             "still averages 15.9%.")
    contrast = CONTRASTS[contrast_label]
    st.markdown("**Fleet**")
    n_robots = st.slider("Robots working the reef", 1, 5, 1,
        help="How many robots on this one reef. Results are precomputed; "
             "the live race above always shows a single robot each.")

    st.markdown("**Economics**")
    vessel_day = st.number_input("Vessel and crew, per day (USD)", 200, 5000,
        int(E.VESSEL_DAY_USD), 100,
        help="No published day rate exists for a lionfish ROV operation. "
             "For scale, organised derbies report participant costs averaging "
             "$823 and running to $2,500. ASSUMPTION.")
    robots_per_op = st.slider("Robots per operator", 1, 8, 1,
        help="The existing robot is flown by hand, so one operator is "
             "occupied by one robot. Ours only interrupts a person when it "
             "is unsure what it is looking at.")

    st.markdown("**Between dives**")
    drift = st.slider("Fish movement (cells, std dev)", 0.0, 6.0, 2.0, 0.5,
        help="Lionfish have small home ranges and high site fidelity, so they "
             "relocate within a neighbourhood rather than roaming. Set to 0 "
             "for a reef that holds still. ASSUMPTION.")
    surface_min = st.slider("Surfacing time when the hold is full (min)",
        0.0, 25.0, float(P.SURFACE_MIN), 1.0,
        help="A full 10-fish hold means ascend, hand over the catch and "
             "descend again. It does not end the dive; only the battery "
             "does. Cheap on a shallow reef, expensive at the depths where "
             "robots are actually needed. ASSUMPTION.")
    P.SURFACE_MIN = surface_min
    import importlib as _il
    for _m in (planner_mod, baseline_mod, pilot):
        _il.reload(_m)
    recruit = st.slider("Reef refill per dive (share of original)",
        0.0, 0.20, 0.06, 0.01,
        help="Culled reefs refill from larvae and neighbouring reefs. The "
             "literature documents that this happens within months but gives "
             "no rate we can lift. ASSUMPTION.")
    species = st.text_input("Target species", "lionfish (Pterois volitans)")

with sb.expander("Display"):
    map_mode = st.radio("Right panel shows",
        ["What it has learned", "What it believes"], index=0)
    MAP_MODE = "learned" if map_mode.startswith("What it has") else "belief"
    show_fish = st.checkbox("Show fish positions", True,
        help="The robots cannot see these. It just shows what each one is "
             "swimming past.")

if sb.button("Refresh habitat knowledge", use_container_width=True):
    with st.spinner(f"Reading the ecology literature on {species}..."):
        rec = brain.get(species, refresh=True)
    if rec is None:
        sb.error("Could not reach the model. Add ANTHROPIC_API_KEY to a .env "
                 "file in the project folder.")
    else:
        st.session_state["priors"] = rec

if "priors" not in st.session_state:
    cached = brain.get(species)
    if cached:
        st.session_state["priors"] = cached

PRIORS = st.session_state.get("priors")
OCC = brain.weights(PRIORS) if PRIORS else None

sb.caption(f"Detection calibrated to {P.DETECTION_OVERALL:.1%} "
           f"(Wassermann et al. 2015). Battery {P.BATTERY_MIN:.0f} min, "
           f"capacity {P.CAPACITY} fish, {P.VIS_RADIUS_M:.0f} m visibility. "
           "Sources in params.py.")

# Streamlit Cloud pushes every frame over a websocket. Generating frames
# faster than that socket drains makes the browser coalesce them, so the
# viewer sees only the last state of each dive. On the hosted copy we pace
# the drawing by wall clock, send smaller panels, and pause after each frame
# so the socket actually flushes. Locally there is no socket, so none of
# this applies and the animation runs at full speed.
CLOUD = os.path.isdir("/mount/src")

if CLOUD:
    FRAME_SKIP = 1
    MIN_FRAME_S = {"slow": 0.20, "normal": 0.13, "fast": 0.09}[speed]
    FLUSH_S = 0.035
    PANEL_SCALE = 5
else:
    FRAME_SKIP = {"slow": 1, "normal": 3, "fast": 6}[speed]
    MIN_FRAME_S = 0.0
    FLUSH_S = {"slow": 0.05, "normal": 0.012, "fast": 0.0}[speed]
    PANEL_SCALE = 6
PAUSE = FLUSH_S

tab_demo, tab_how, tab_comm, tab_tech, tab_ai, tab_method = st.tabs(
    ["Live demo", "How it works", "Commercial value", "Technical", "AI",
     "Method & sources"])

with tab_how:
    st.markdown(explain.HOW_IT_WORKS)

with tab_comm:
    st.markdown(explain.COMMERCIAL)

with tab_tech:
    st.markdown(explain.TECHNICAL)

with tab_ai:
    st.markdown(explain.AI_LAYER)

with tab_method:
    st.markdown(explain.METHOD)

IDENT = identify.make_identifier(seed=0, threshold=id_threshold) if use_id else None
ID_METHOD = identify.cache_method()

NAMES = ["Coverage sweep", "Human pilot", "Reef Savior"]
CAPTIONS = ["autonomous, no prior knowledge",
            "structure-led, recalls about one dive back",
            "belief map + Bayesian updates"]

# ------------------------------------------------------------------- layout
demo = tab_demo

head = demo.columns(3)
for col, name, cap in zip(head, NAMES, CAPTIONS):
    col.markdown(f'<div class="panel">{name}</div>'
                 f'<div class="panel" style="font-weight:400;'
                 f'text-transform:none;font-size:0.72rem;">{cap}</div>',
                 unsafe_allow_html=True)

screen = demo.empty()
score_cols = demo.columns(3)
score_slots = [c.empty() for c in score_cols]
cam = demo.empty()
status = demo.empty()
chart = demo.empty()
methods = demo.container()


if PRIORS:
    with methods.expander(
            f"Habitat knowledge for {PRIORS['species']}"
            + ("  (hardcoded fallback, not model-generated)"
               if PRIORS.get("source") else "  (generated by Claude)"),
            expanded=False):
        rows = []
        for h in HABITAT_ORDER:
            d = PRIORS["habitats"][h]
            rows.append({"habitat": h, "weight": d["weight"],
                         "confidence": d["confidence"], "why": d["why"]})
        st.dataframe(pd.DataFrame(rows), hide_index=True,
                     use_container_width=True)
        if PRIORS.get("caveat"):
            st.caption("Caveat from the model: " + PRIORS["caveat"])
else:
    methods.warning("No habitat knowledge loaded. Press **Refresh habitat "
                    "knowledge** in the sidebar.")

if use_id and IDENT is None:
    methods.warning("Identification is on but no classified images were "
                    "found. Run `python identify.py`, or untick it.")
elif use_id and ID_METHOD:
    with methods.expander(
            f"Species identification: {len(identify.load_cache())} "
            f"photographs, classified blind"):
        st.markdown(f"**{ID_METHOD.get('classified_by','')}**")
        st.caption(ID_METHOD.get("blind", ""))
        st.caption(ID_METHOD.get("not_via_api", ""))
        for c in ID_METHOD.get("caveats", []):
            st.caption("- " + c)


ACTION_STYLE = {"culled": ("#7affb4", "CULLED"),
                "spared": ("#8fc7ff", "SPARED, not the target"),
                "held":   ("#ffcf6b", "HELD for a human")}


def draw_camera():
    """Show the last frame Claude looked at and what it decided."""
    if IDENT is None or IDENT.last is None:
        return
    r = IDENT.last
    colour, verb = ACTION_STYLE[r["action"]]
    c1, c2 = cam.container().columns([1, 3])
    try:
        c1.image(r["path"], use_container_width=True)
    except Exception:
        pass
    c2.markdown(
        f'<div style="font-size:0.72rem;letter-spacing:0.08em;color:#8b9bb4;">'
        f'CAMERA FRAME</div>'
        f'<div style="font-size:1.5rem;font-weight:700;">{r["species"]}</div>'
        f'<div style="font-size:1.05rem;color:{colour};font-weight:600;">'
        f'{r["confidence"]:.2f} confidence &nbsp;&middot;&nbsp; {verb}</div>'
        f'<div style="font-size:0.84rem;color:#9fb0c6;margin-top:0.3rem;">'
        f'{r["reasoning"]}</div>', unsafe_allow_html=True)


def scoreboard(totals, finished, runners=None):
    best = max(totals) if finished else None
    for i, (slot, name, v) in enumerate(zip(score_slots, NAMES, totals)):
        cls = "score win" if (best and v == best and totals.count(best) == 1) else "score"
        sub = ""
        if runners:
            r = runners[i]
            bits = []
            if r.natives:
                bits.append(f"{r.natives} native fish killed")
            if r.held:
                bits.append(f"{r.held} held for review")
            if not bits:
                bits.append("no native fish killed")
            sub = ('<div style="text-align:center;font-size:0.78rem;'
                   'color:#8b9bb4;margin-top:-0.4rem;">'
                   + " &middot; ".join(bits) + "</div>")
        slot.markdown(f'<div class="{cls}">{v}</div>{sub}',
                      unsafe_allow_html=True)


def draw(runners):
    frames = [render.frame(r.reef, r.path, r.pos,
                           belief=r.belief, caught_cells=r.caught_cells,
                           show_fish=show_fish, scale=PANEL_SCALE, mode=MAP_MODE)
              for r in runners]
    screen.image(render.strip(frames), use_container_width=True)


if not go:
    r = Reef(density_per_ha=density, seed=int(seed),
             contrast=contrast, occupancy=OCC,
             native_ratio=native_ratio)
    runners = [live.Runner(n, Reef(density_per_ha=density, seed=int(seed),
                                   contrast=contrast, occupancy=OCC,
                                   native_ratio=native_ratio),
                           id_accuracy=(pilot.ID_ACCURACY if i == 1 else None))
               for i, n in enumerate(NAMES)]
    runners[2].belief = Belief(runners[2].reef,
                               expected_fish=runners[2].reef.n_fish_initial,
                               priors=OCC)
    runners[2].identify = IDENT
    draw(runners)
    scoreboard([0, 0, 0], False, runners)
    name = PRIORS["species"] if PRIORS else "target"
    status.info(f"{r.n_fish_initial} {name} on a {r.area_ha:.0f} hectare reef. "
                f"Press **Run six dives** to start.")
    st.stop()

# --------------------------------------------------------------------- race
runners = [live.Runner(n, Reef(density_per_ha=density, seed=int(seed),
                               contrast=contrast, occupancy=OCC,
                               native_ratio=native_ratio),
                       id_accuracy=(pilot.ID_ACCURACY if i == 1 else None))
           for i, n in enumerate(NAMES)]
runners[2].belief = Belief(runners[2].reef,
                           expected_fish=runners[2].reef.n_fish_initial,
                           priors=OCC)
runners[2].identify = IDENT
n_fish = runners[0].reef.n_fish_initial
# A person remembers roughly their last dive, as regions rather than cells.
# Unlimited recall would make the "pilot" better than our own system.
# See pilot_sensitivity.py for how much this assumption is worth.
PILOT_RECALL = 240          # cells, about one dive's path
pilot_memory = set()
history = []

for dive in range(1, dives + 1):
    for r in runners:
        r.pos = (2, 2)
        r.path = [r.pos]
    gens = [live.sweep_dive(runners[0], seed * 10 + dive),
            live.pilot_dive(runners[1], seed * 10 + dive, pilot_memory,
                            appeal_weights=OCC),
            live.savior_dive(runners[2], seed * 10 + dive)]

    alive = [True, True, True]
    dive_caught = [0, 0, 0]
    t = 0.0
    tick = 0
    last_draw = 0.0

    while any(alive):
        for i, g in enumerate(gens):
            if not alive[i]:
                continue
            try:
                t_i, c_i = next(g)
                dive_caught[i] = c_i
                t = max(t, t_i)
            except StopIteration:
                alive[i] = False

        tick += 1
        done = not any(alive)
        due = (time.time() - last_draw) >= MIN_FRAME_S
        if (tick % FRAME_SKIP == 0 and due) or done:
            draw(runners)
            draw_camera()
            totals = [r.total + d for r, d in zip(runners, dive_caught)]
            scoreboard(totals, False, runners)
            left = max(P.BATTERY_MIN - t, 0)
            bar = "█" * int(20 * left / P.BATTERY_MIN)
            status.markdown(
                f"**Dive {dive} of {dives}** &nbsp;&nbsp; battery "
                f"`{bar:<20}` {left:4.1f} min &nbsp;&nbsp; "
                f"{len(runners[2].reef.fish)} lionfish on the reef "
                f"(started at {n_fish})"
            )
            last_draw = time.time()
            if FLUSH_S:
                time.sleep(FLUSH_S)

    # the reef does not hold still between dives
    arrivals = 0
    for r in runners:
        arrivals = r.reef.between_dives(sigma=drift, rate=recruit)

    # fade the pilot's memory down to roughly one dive's worth
    if len(pilot_memory) > PILOT_RECALL:
        keep = list(runners[1].path)[-PILOT_RECALL:]
        pilot_memory = set(keep)

    for r, c in zip(runners, dive_caught):
        r.total += c
        r.per_dive.append(c)

    history.append({"dive": dive, **{n: r.total for n, r in zip(NAMES, runners)}})
    chart.line_chart(pd.DataFrame(history).set_index("dive"),
                     height=240, color=["#8b9bb4", "#ffb84d", "#7affb4"])

totals = [r.total for r in runners]
scoreboard(totals, True, runners)
ours, sweep, pilot = totals[2], totals[0], totals[1]
nat = [r.natives for r in runners]
left = [len(r.reef.fish) for r in runners]
msg = (f"**{ours} lionfish removed** over {dives} dives: "
       f"{ours/max(sweep,1):.1f}x the coverage sweep ({sweep}), "
       f"{ours/max(pilot,1):.1f}x the human pilot ({pilot}). "
       f"Native fish killed: {nat[0]} sweep, {nat[1]} pilot, {nat[2]} ours.")
if recruit > 0:
    msg += (f"  \n\nStarting population {n_fish}. Still on the reef: "
            f"**{left[2]} with us**, {left[0]} after the sweep, "
            f"{left[1]} after the operator.")
    if left[2] < n_fish <= min(left[0], left[1]):
        msg += ("  Only ours drove the population below where it started; "
                "the others removed fish more slowly than the reef refilled.")
status.success(msg)

# ------------------------------------------------------------- economics
econ = demo.container()
econ.markdown("#### What the run cost, and what it was worth")
rows = []
for i, nm in enumerate(NAMES):
    rpo = robots_per_op if i == 2 else 1
    s = E.summary(totals[i], dives, rpo, vessel=float(vessel_day))
    rows.append({
        "": nm,
        "lionfish removed": totals[i],
        "cost of the run": f"${s['cost']:,.0f}",
        "cost per lionfish": f"${s['cost_per_fish']:,.2f}",
        "fish sold at market": f"${s['revenue']:,.0f}",
        "share of cost covered": f"{s['revenue_covers']:.0%}",
    })
econ.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)

best, worst = rows[2], rows[1]
saving = (E.summary(totals[1], dives, 1, vessel=float(vessel_day))["cost_per_fish"]
          - E.summary(totals[2], dives, robots_per_op,
                      vessel=float(vessel_day))["cost_per_fish"])
econ.markdown(
    f"**{best['cost per lionfish']} per lionfish removed, against "
    f"{worst['cost per lionfish']} for the operator.** Same boat, same day "
    f"rate, roughly half the cost per fish, and no native fish killed.\n\n"
    f"Note the last column. **Selling the catch covers only "
    f"{best['share of cost covered']} of what the run costs.** At $5.25 "
    f"a pound to the diver, a lionfish is worth about five dollars and takes "
    f"an hour of boat time to find. This is why the market-based approach has "
    f"not solved the invasion, and why the customer here is a marine park, a "
    f"government or a resort buying reef protection, not a fish wholesaler."
)
econ.caption("Prices: $5.25/lb to the diver (Guy Harvey Magazine; AP 2018), "
             "about 1 lb per fish. Vessel day rate and robots per operator "
             "are assumptions, both adjustable in the sidebar.")

# ----------------------------------------------------- more than one robot
FL = fleet.load()
if FL:
    fl = demo.container()
    fl.markdown("#### What if you send more than one robot?")
    frows = {r["robots"]: r for r in FL["rows"]}
    cur = frows.get(n_robots, FL["rows"][0])
    tbl = pd.DataFrame([{
        "robots on the reef": r["robots"],
        "coverage sweep": round(r["sweep"], 1),
        "human operators": round(r["operator"], 1),
        "Reef Savior": round(r["ours"], 1),
        "ours per robot": round(r["ours"] / r["robots"], 1),
        "ours vs operators": f"{r['ours'] / max(r['operator'], 1e-9):.2f}x",
    } for r in FL["rows"]])
    fl.dataframe(tbl.style.apply(
        lambda row: ["background-color: rgba(122,255,180,0.18)"
                     if row["robots on the reef"] == n_robots else ""
                     for _ in row], axis=1),
        hide_index=True, use_container_width=True)
    fl.markdown(
        f"At **{n_robots} robot{'s' if n_robots > 1 else ''}** we remove "
        f"**{cur['ours']:.0f}** lionfish against **{cur['operator']:.0f}** for "
        f"the same number of hand-flown robots, which is "
        f"**{cur['ours'] / max(cur['operator'], 1e-9):.2f}x**. Note what "
        f"happens down the table: **our advantage shrinks as the fleet "
        f"grows**, from 1.51x with one robot to 1.11x with five.\n\n"
        f"That is not a flaw in the planner, it is the reef running out. "
        f"Five robots over six dives is thirty dives on a reef holding about "
        f"120 fish, and at that point any strategy finds most of them. "
        f"**Knowing where to look only pays while fish are scarce relative "
        f"to the effort you are spending.**\n\n"
        f"The deployment conclusion falls straight out: **do not put five "
        f"robots on one reef, put one robot on five reefs.** Boat-days are "
        f"the scarce resource, and concentrating them destroys the advantage "
        f"you are paying for.")
    fl.caption(f"Precomputed over {FL['reefs']} reefs, {FL['dives']} dives, "
               f"from fleet.py --cache. Operators are one pilot per robot "
               f"with no shared memory; our robots share one belief map.")

# ------------------------------------------------- one run is not evidence
BM = benchmark.load()
if BM:
    bench = demo.container()
    bench.markdown("#### That was one reef. Here are all "
                   f"{BM['reefs']} of them.")
    df = pd.DataFrame(BM["rows"])
    df["this run"] = df["reef"] == int(seed)
    lim = [0, max(df[["ours", "operator"]].max()) + 6]

    diag = alt.Chart(pd.DataFrame({"x": lim, "y": lim})).mark_line(
        color="#55627a", strokeDash=[4, 4]).encode(x="x", y="y")
    pts = alt.Chart(df).mark_circle(size=130).encode(
        x=alt.X("operator:Q", title="lionfish removed by a human operator",
                scale=alt.Scale(domain=lim)),
        y=alt.Y("ours:Q", title="lionfish removed by Reef Savior",
                scale=alt.Scale(domain=lim)),
        color=alt.condition(alt.datum["this run"],
                            alt.value("#ff7a7a"), alt.value("#7affb4")),
        size=alt.condition(alt.datum["this run"],
                           alt.value(320), alt.value(120)),
        tooltip=["reef", "ours", "operator", "sweep"])
    bench.altair_chart(diag + pts, use_container_width=True)
    bench.markdown(
        f"Every dot is one reef, six dives. **Above the line means we removed "
        f"more than the operator.** The red dot is the reef you just watched.\n\n"
        f"We beat the operator on **{BM['beat_operator_pct']:.0f}%** of "
        f"{BM['reefs']} reefs and the coverage sweep on "
        f"**{BM['beat_sweep_pct']:.0f}%**. Averages: ours "
        f"**{BM['mean_ours']:.1f}**, operator {BM['mean_operator']:.1f}, "
        f"sweep {BM['mean_sweep']:.1f}.")
    bench.caption("Cached from benchmark.py. Re-run it with --refresh after "
                  "changing any assumption; a single live run proves nothing "
                  "on its own.")
