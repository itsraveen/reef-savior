"""Every number the simulation uses, with its source.

Anything marked ASSUMPTION is our choice, not a published value. Keep this
file honest -- it is what we put on the methods slide.
"""

# ---------------------------------------------------------------- geometry
CELL_M = 5.0
# SOURCE: Allen Coral Atlas benthic/geomorphic maps are 5 m pixel resolution.
# Lyons et al. 2024, Cell Reports Sustainability.

# ------------------------------------------------------------------ robot
CAPACITY = 10
# SOURCE: RSE Guardian LF1 holds up to 10 lionfish before resurfacing.
# IEEE Spectrum, "Latest generation of lionfish-hunting robot".

BATTERY_MIN = 40.0
# ASSUMPTION. No published endurance figure for the Guardian.

REVIEW_MIN = 0.5
# ASSUMPTION. When the robot is not confident enough to act it pauses and
# asks the surface. The Guardian is a tethered ROV with live video, so a
# person can answer in seconds. We charge 30 seconds per referral: the robot
# waits, a human looks at the frame and says yes or no, and the robot acts on
# that answer. This is the whole point of the design. The robot does not have
# to be right about everything, it has to know when to ask.

SURFACE_MIN = 6.0
# ASSUMPTION. Time to ascend, hand over the catch and descend again once the
# 10-fish hold is full. Filling up does NOT end the dive: the robot empties
# and carries on until the battery is gone. Reef depths here run 8 to 55 m.

SPEED_MS = 0.5
# ASSUMPTION. Typical small observation-class ROV survey speed.

VIS_RADIUS_M = 10.0
# ASSUMPTION, but consistent with the ~10 m search width used in Bahamian
# lionfish transect surveys (Green & Côté 2009).

# -------------------------------------------------------------- detection
DETECTION_OVERALL = 0.159
# SOURCE: Wassermann et al. 2015, Aquatic Conservation. Lionfish detected
# with 15.9% probability (95% CI 12.2-20.6%) in distance-sampling transects,
# Turks & Caicos.

# Habitat complexity reduces detection.
# SOURCE: Green et al. 2013, Coral Reefs -- detection varies with rugosity;
# UVC methods detect <30% of lionfish present, and fail to detect any in
# >50% of cases where one or more are present.
# The SHAPE of this curve is ours; it is scaled so the population-weighted
# mean detection matches DETECTION_OVERALL above.
RUGOSITY = {            # 1.0 = maximum structural complexity
    "crevice": 1.00,
    "overhang": 0.85,
    "coral_head": 0.55,
    "rubble": 0.35,
    "seagrass": 0.45,
    "sand": 0.05,
}

SIGHT_DECAY_M = 5.0
# ASSUMPTION. Light attenuation underwater; detection falls off with range.

# ---------------------------------------------------------------- density
DENSITY_PER_HA = 25.0
# SOURCE RANGE: 0-73/ha, mean 13 (San Salvador, Anton et al. 2014);
# 21.2 +/- 5.1 /ha (North Carolina, Whitfield et al. 2007);
# 100-390/ha (New Providence, Green & Cote 2009; Darling et al. 2011).
# We model a moderately invaded reef. Sparse densities are the regime that
# matters: culling drives density down, and that is when search gets hard.

# ----------------------------------------------------- habitat occupancy
# Relative likelihood a cell of each habitat holds a lionfish.
# This is the table Claude produces from the ecology literature.
# Grounded in: lionfish associate with high-relief structure and shelter;
# USGS (2014) documents use of diverse habitats incl. seagrass and soft
# bottom. Exact weights are ASSUMPTION.
OCCUPANCY = {
    "crevice": 9.0,
    "overhang": 7.0,
    "coral_head": 4.5,
    "rubble": 2.5,
    "seagrass": 1.2,
    "sand": 0.5,
}

# --------------------------------------------------------------- derived
MOVE_MIN_PER_CELL = (CELL_M / SPEED_MS) / 60.0
VIS_RADIUS = int(round(VIS_RADIUS_M / CELL_M))
SIGHT_DECAY = SIGHT_DECAY_M / CELL_M
SCAN_MIN = 0.0   # scanning is continuous while moving; no separate cost
