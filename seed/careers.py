"""Background dancers' careers, so profiles and past results look like real collegiate dancers.

- Each dancer starts competing 0-3 seasons ago, mostly at Newcomer or Bronze (a few transfers start
  higher), dances 3-4 core styles (some add Country Western or Night Club) and moves up over time at
  their own pace, up to Championship (social styles top out at Gold).
- Couples form each season, mostly within a school, matched by level; most keep last season's partner.
  A couple dances a style at the higher partner's level, and some couples also dance one adjacent level.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

LEVELS = ["Newcomer", "Bronze", "Silver", "Gold", "Novice", "Pre-Champ", "Championship"]
CORE = ["Latin", "Smooth", "Rhythm", "Standard"]
SOCIAL = ["Country Western", "Night Club"]
SOCIAL_TOP = 4          # social styles: Newcomer..Gold
SEASONS_BACK = 3        # careers can start up to 3 seasons before this one
KEEP_PARTNER = 0.85
SECOND_LEVEL = 0.25


@dataclass
class Career:
    pid: int
    role: str
    school_id: int
    start_ago: int
    styles: list[str]
    base: dict[str, int]
    rate: float
    bump: dict[str, float] = field(default_factory=dict)
    fixed: dict[int, dict] | None = None     # scripted careers: {seasons_ago: {style: level or [levels]}}

    def active(self, ago: int) -> bool:
        return (ago in self.fixed) if self.fixed is not None else ago <= self.start_ago

    def rank(self, style: str, ago: int) -> int | None:
        if self.fixed is not None:
            v = self.fixed.get(ago, {}).get(style)
            if not v:
                return None
            return max(LEVELS.index(x) + 1 for x in ([v] if isinstance(v, str) else v))
        if not self.active(ago) or style not in self.styles:
            return None
        years = self.start_ago - ago
        top = SOCIAL_TOP if style in SOCIAL else len(LEVELS)
        return min(top, self.base[style] + int(years * self.rate + self.bump.get(style, 0)))


def build_careers(people: list[tuple[int, str, int]], rnd: random.Random) -> dict[int, Career]:
    """people: (profile_id, role_pref, school_id) of background dancers."""
    out = {}
    for pid, role, school in people:
        start = rnd.choices([0, 1, 2, 3], weights=[28, 28, 26, 18])[0]
        styles = CORE[:] if rnd.random() < 0.88 else rnd.sample(CORE, 3)  # couples dance the styles both do
        if rnd.random() < 0.12:
            styles.append("Country Western")
        if rnd.random() < 0.10:
            styles.append("Night Club")
        start_rank = rnd.choices([1, 2, 3], weights=[58, 36, 6])[0]
        base = {s: max(1, min(start_rank + rnd.choice([0, 0, 0, 1, -1]), 3)) for s in styles}
        out[pid] = Career(pid, role, school, start, styles, base, rate=rnd.uniform(0.55, 1.3),
                          bump={s: rnd.uniform(0, 0.9) for s in styles})
    return out


@dataclass
class Couple:
    lead: int
    follow: int
    levels: dict           # style -> level name, or [lower, upper]
    school_id: int
    cross_school: bool = False


def _couple_levels(a: Career, b: Career, ago: int, rnd: random.Random) -> dict:
    styles = [s for s in CORE + SOCIAL if a.rank(s, ago) and b.rank(s, ago)]
    levels = {}
    for s in styles:
        r = max(a.rank(s, ago), b.rank(s, ago))
        levels[s] = LEVELS[r - 1]
    if levels and rnd.random() < SECOND_LEVEL:
        s = rnd.choice(list(levels))
        r = LEVELS.index(levels[s]) + 1
        top = SOCIAL_TOP if s in SOCIAL else len(LEVELS)
        other = r + 1 if r < top else r - 1
        if other >= 1:
            levels[s] = sorted([levels[s], LEVELS[other - 1]], key=LEVELS.index)
    return levels


def pair_seasons(careers: dict[int, Career], rnd: random.Random) -> dict[int, list[Couple]]:
    """Couples for each season (seasons ago -> couples), oldest season first so partners carry over."""
    seasons: dict[int, list[Couple]] = {}
    prev: dict[int, int] = {}
    for ago in range(SEASONS_BACK, -1, -1):
        active = {pid: c for pid, c in careers.items() if c.active(ago)}
        used: set[int] = set()
        couples: list[Couple] = []
        # Most couples stay together.
        for lead, follow in sorted(prev.items()):
            if lead in active and follow in active and rnd.random() < KEEP_PARTNER:
                lv = _couple_levels(active[lead], active[follow], ago, rnd)
                if lv:
                    couples.append(Couple(lead, follow, lv, active[lead].school_id,
                                          active[lead].school_id != active[follow].school_id))
                    used.update({lead, follow})
        # New partnerships, within school first, matched by average level.
        by_school: dict[int, dict[str, list[Career]]] = {}
        for c in active.values():
            if c.pid in used:
                continue
            by_school.setdefault(c.school_id, {"lead": [], "follow": [], "both": []})[c.role].append(c)
        spare_l, spare_f = [], []

        def avg(c: Career) -> float:
            ranks = [c.rank(s, ago) for s in c.styles if c.rank(s, ago)]
            return sum(ranks) / len(ranks) if ranks else 0

        for school, pools in by_school.items():
            leads, follows = pools["lead"], pools["follow"]
            for c in pools["both"]:
                (leads if len(leads) <= len(follows) else follows).append(c)
            leads.sort(key=avg)
            follows.sort(key=avg)
            for l, f in zip(leads, follows):
                lv = _couple_levels(l, f, ago, rnd)
                if lv:
                    couples.append(Couple(l.pid, f.pid, lv, school))
                    used.update({l.pid, f.pid})
            spare_l += leads[len(follows):]
            spare_f += follows[len(leads):]
        rnd.shuffle(spare_l)
        rnd.shuffle(spare_f)
        for l, f in zip(spare_l, spare_f):  # a few cross-school couples
            lv = _couple_levels(l, f, ago, rnd)
            if lv:
                couples.append(Couple(l.pid, f.pid, lv, l.school_id, True))
        seasons[ago] = couples
        prev = {c.lead: c.follow for c in couples}
    return seasons
