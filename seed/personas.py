"""Demo personas (all fictional). Maya Chen (persona 2, intermediate) is scripted in core/demo.py and
seed/history.py; these three join her so the presentation can show four kinds of dancer.

seasons: levels per season, keyed by seasons ago (0 = this season). A level is a name or a pair of
         adjacent levels. Styles listed under `solo_only` are danced only as Solo Proficiency.
comps:   comp keys from seed/generate_data.comp_specs that the couple attended (past comps).
bias:    how strong the couple is per style in the mock tabulator (added to a 0-10 skill scale).
"""

PERSONAS = {
    "ellie": dict(
        first="Ellie", last="Navarro", school="UT Dallas", role="follow", code="EN-2207",
        partner=dict(first="Owen", last="Hartley", role="lead", code="OH-2208"),
        tagline="Beginner: Newcomer and Bronze, strongest in Smooth and Standard, 2 comps",
        seasons={0: {"Smooth": ["Newcomer", "Bronze"], "Standard": ["Newcomer", "Bronze"],
                     "Latin": "Newcomer", "Rhythm": "Newcomer"}},
        comps=["gulf_coast", "hill_country"],
        lone_star={"Smooth": ["Newcomer", "Bronze"], "Standard": ["Newcomer", "Bronze"], "Latin": "Newcomer",
                   "Rhythm": "Newcomer"},
        bias={"Smooth": 3.0, "Standard": 3.0, "Latin": -6.0, "Rhythm": -6.0},
    ),
    "camila": dict(
        first="Camila", last="Ortega", school="Texas A&M", role="follow", code="CO-3141",
        partner=dict(first="Ethan", last="Brooks", role="lead", code="EB-3142"),
        tagline="Experienced: 9 comps over 3 seasons, Bronze to Gold and Novice, now Latin and Rhythm",
        seasons={
            2: {"Latin": ["Bronze", "Silver"], "Smooth": "Bronze", "Rhythm": "Bronze", "Standard": "Bronze"},
            1: {"Latin": ["Silver", "Gold"], "Smooth": "Silver", "Rhythm": ["Silver", "Gold"], "Standard": "Silver"},
            0: {"Latin": ["Gold", "Novice"], "Rhythm": ["Gold", "Novice"]},
        },
        comps=["riverwalk", "rio_grande", "piney", "prairie", "big_bend", "gulf_states", "ozark", "autumn",
               "hill_country"],
        lone_star={"Latin": ["Gold", "Novice"], "Rhythm": ["Gold", "Novice"]},
        bias={"Latin": 2.0, "Rhythm": 2.0, "Smooth": 0.0, "Standard": 0.0},
    ),
    "jasmine": dict(
        first="Jasmine", last="Ruiz", school="University of Houston", role="follow", code="JR-4404",
        partner=dict(first="Tyler", last="Grant", role="lead", code="TG-4405"),
        tagline="Niche: Solo Proficiency plus Country Western and Night Club",
        seasons={
            1: {"Country Western": "Newcomer", "Night Club": "Newcomer", "Latin": "Bronze"},
            0: {"Country Western": "Bronze", "Night Club": "Bronze", "Latin": "Bronze", "Rhythm": "Bronze"},
        },
        solo_only=["Latin", "Rhythm"],
        comps=["big_bend", "ozark", "autumn"],
        lone_star={"Latin": "Bronze", "Rhythm": "Bronze"},  # Lone Star has no Country Western or Night Club
        bias={"Country Western": 1.0, "Night Club": 1.0, "Latin": 0.0, "Rhythm": 0.0},
    ),
}

# Shown first in the "Log in as" picker, in this order.
PICKER_ORDER = ["EN-2207", "MC-4821", "CO-3141", "JR-4404"]
PICKER_TAGS = {
    "MC-4821": "Persona 2 · intermediate",
    "EN-2207": "Persona 1 · beginner",
    "CO-3141": "Persona 3 · experienced",
    "JR-4404": "Persona 4 · niche",
}
