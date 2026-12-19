"""What a culling campaign is worth, in money.

Two separate questions, and they have different answers:

  1. What are the fish worth?        Published. Not very much.
  2. What does removing them cost?   Mostly boat time, and that is where
                                     the difference between search strategies
                                     actually shows up.

Every figure here is either sourced or marked ASSUMPTION.
"""

# ---------------------------------------------------------------- revenue

PRICE_PER_LB_TO_DIVER = 5.25
# SOURCE: divers selling to licensed wholesalers have historically been paid
# roughly $4.00 to $6.50 per pound depending on size (Guy Harvey Magazine,
# via scoobadiveguide 2026). A Pensacola conservation group quoted about
# $5.25/lb (AP, 2018). We use the midpoint.

PRICE_PER_LB_RETAIL = 9.99
# SOURCE: whole Florida-caught lionfish at Whole Foods Market, $9.99/lb.
# Fillets have been listed around $29.99/lb when available.

LB_PER_FISH = 1.0
# SOURCE-ish: "a typical lionfish yields only about a pound of meat"
# (scoobadiveguide 2026). Generous for an average reef fish; treat as an
# upper bound on the revenue side.

BOUNTY_PER_FISH = 7.50
# SOURCE: incentive programmes have paid roughly $5 to $10 per lionfish.
# Some buyers quote per fish rather than per pound: $3.00 a fish in Jamaica,
# up to $16.00 a fish elsewhere (NOAA, USVI market study).

# ------------------------------------------------------------------- cost

VESSEL_DAY_USD = 1200.0
# ASSUMPTION. No published day rate for a lionfish ROV operation exists.
# For scale: organised derbies report participant costs averaging $823 and
# running to $2,500, and tournament expenditures of $5,000 to $60,000
# (Harms-Tuohy et al. 2018; FISHBIO). A small vessel with crew is the right
# order of magnitude. This is a slider, not a finding.

OPERATOR_DAY_USD = 400.0
# ASSUMPTION. One trained pilot, day rate.

DIVES_PER_DAY = 3
# ASSUMPTION. 40 minutes of bottom time each, plus surface intervals,
# transit and battery swaps.

ROBOTS_PER_OPERATOR_PILOTED = 1
# SOURCE: the existing robot is flown by a person watching a video feed,
# so one operator is occupied by one robot for the whole dive.


def campaign_cost(dives, robots_per_operator=1,
                  vessel=VESSEL_DAY_USD, operator=OPERATOR_DAY_USD):
    """Cost of running one campaign, per robot."""
    days = max(1.0, dives / DIVES_PER_DAY)
    return days * (vessel + operator / max(robots_per_operator, 1))


def revenue(fish, price_per_lb=PRICE_PER_LB_TO_DIVER, lb=LB_PER_FISH):
    return fish * lb * price_per_lb


def summary(fish_removed, dives, robots_per_operator=1, **kw):
    cost = campaign_cost(dives, robots_per_operator, **kw)
    rev = revenue(fish_removed)
    return {
        "cost": cost,
        "revenue": rev,
        "net": rev - cost,
        "cost_per_fish": cost / max(fish_removed, 1e-9),
        "net_cost_per_fish": (cost - rev) / max(fish_removed, 1e-9),
        "revenue_covers": rev / cost if cost else 0.0,
    }
