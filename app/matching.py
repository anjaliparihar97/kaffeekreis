"""Forms small circles (4 to 6 people) of members who fit together.

The logic is deliberately simple and explainable, so organisers and members
can understand *why* people were put together:

* Members must share at least one free weekday, otherwise they cannot meet.
* Similarity = 0.5 * shared interests + 0.3 * same district + 0.2 * shared days.
* Groups are built greedily, starting with the hardest-to-place member, so
  people with few matches are not left over at the end.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from app.models import DAYS, INTERESTS

MIN_SIZE = 3
MAX_SIZE = 6
THRESHOLD = 0.35


@dataclass(frozen=True)
class Profile:
    id: int
    first_name: str
    area: str
    interests: frozenset[str]
    days: frozenset[str]


@dataclass
class CirclePlan:
    member_ids: list[int]
    name: str
    meeting_day: str
    shared_interests: list[str]
    area: str
    reasons: list[str] = field(default_factory=list)


def _jaccard(a: frozenset[str], b: frozenset[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def similarity(a: Profile, b: Profile) -> float | None:
    """Score from 0 to 1, or None if the two people share no free day."""
    if not (a.days & b.days):
        return None
    score = 0.5 * _jaccard(a.interests, b.interests)
    score += 0.3 * (1.0 if a.area == b.area else 0.0)
    score += 0.2 * _jaccard(a.days, b.days)
    return round(score, 4)


def _common_days(group: list[Profile]) -> frozenset[str]:
    days = group[0].days
    for p in group[1:]:
        days = days & p.days
    return days


def _fits(candidate: Profile, group: list[Profile], threshold: float) -> float | None:
    """Average similarity of candidate to the group, or None if it does not fit."""
    if not _common_days(group + [candidate]):
        return None
    scores = [similarity(candidate, g) for g in group]
    if any(s is None for s in scores):
        return None
    avg = sum(scores) / len(scores)  # type: ignore[arg-type]
    return avg if avg >= threshold else None


def _make_plan(group: list[Profile]) -> CirclePlan:
    common = _common_days(group)
    meeting_day = next(d for d in DAYS if d in common)

    counts = Counter(i for p in group for i in p.interests)
    half = len(group) / 2
    shared = [i for i, c in counts.most_common() if c >= half]
    if not shared:
        shared = [counts.most_common(1)[0][0]]

    area_counts = Counter(p.area for p in group)
    area, area_n = area_counts.most_common(1)[0]
    if area_n < half:
        area = "gemischt"

    top = INTERESTS.get(shared[0], shared[0])
    name = f"Kreis {top}" + (f" · {area}" if area != "gemischt" else "")

    reasons = [
        "Gemeinsame Interessen: " + ", ".join(INTERESTS.get(i, i) for i in shared),
        f"Alle haben am {DAYS[meeting_day]} Zeit",
    ]
    if area != "gemischt":
        reasons.append(f"Die meisten wohnen in {area}")

    return CirclePlan(
        member_ids=sorted(p.id for p in group),
        name=name,
        meeting_day=meeting_day,
        shared_interests=shared,
        area=area,
        reasons=reasons,
    )


def form_circles(
    members: list[Profile],
    min_size: int = MIN_SIZE,
    max_size: int = MAX_SIZE,
    threshold: float = THRESHOLD,
) -> list[CirclePlan]:
    """Group members into circles. Members who fit nowhere stay unassigned."""
    remaining = sorted(members, key=lambda p: p.id)
    plans: list[CirclePlan] = []
    skipped: set[int] = set()

    while True:
        open_members = [p for p in remaining if p.id not in skipped]
        if not open_members:
            break

        def options(p: Profile) -> int:
            return sum(1 for o in remaining if o.id != p.id and _fits(o, [p], threshold) is not None)

        seed = min(open_members, key=lambda p: (options(p), p.id))
        group = [seed]
        while len(group) < max_size:
            best, best_score = None, -1.0
            for cand in remaining:
                if cand in group:
                    continue
                score = _fits(cand, group, threshold)
                if score is not None and score > best_score:
                    best, best_score = cand, score
            if best is None:
                break
            group.append(best)

        if len(group) >= min_size:
            plans.append(_make_plan(group))
            ids = {p.id for p in group}
            remaining = [p for p in remaining if p.id not in ids]
        else:
            skipped.add(seed.id)  # wait for more members to join

    return plans
