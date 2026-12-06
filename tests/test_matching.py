from app.matching import Profile, form_circles, similarity


def p(i, area, interests, days, name=None):
    return Profile(i, name or f"P{i}", area, frozenset(interests), frozenset(days))


def test_no_shared_day_means_no_match():
    a = p(1, "Nord", ["garten"], ["mo"])
    b = p(2, "Nord", ["garten"], ["di"])
    assert similarity(a, b) is None


def test_similar_people_score_higher():
    a = p(1, "Nord", ["garten", "lesen"], ["mo"])
    same = p(2, "Nord", ["garten", "lesen"], ["mo"])
    different = p(3, "Süd", ["karten"], ["mo"])
    assert similarity(a, same) > similarity(a, different)


def test_forms_groups_of_people_who_fit():
    members = [p(i, "Nord", ["spaziergang"], ["mo", "mi"]) for i in range(1, 5)]
    members += [p(i, "Süd", ["karten"], ["fr"]) for i in range(5, 9)]
    plans = form_circles(members)
    groups = sorted(sorted(pl.member_ids) for pl in plans)
    assert groups == [[1, 2, 3, 4], [5, 6, 7, 8]]
    walk = next(pl for pl in plans if 1 in pl.member_ids)
    assert walk.meeting_day == "mo"
    assert walk.shared_interests == ["spaziergang"]
    assert walk.area == "Nord"


def test_every_group_has_a_common_day():
    members = [
        p(1, "Nord", ["garten"], ["mo", "di"]),
        p(2, "Nord", ["garten"], ["di", "mi"]),
        p(3, "Nord", ["garten"], ["mi", "mo"]),
        p(4, "Nord", ["garten"], ["di"]),
    ]
    for plan in form_circles(members):
        group = [m for m in members if m.id in plan.member_ids]
        assert all(plan.meeting_day in m.days for m in group)


def test_max_size_is_respected():
    members = [p(i, "Ost", ["sport"], ["sa"]) for i in range(1, 15)]
    plans = form_circles(members, max_size=6)
    assert all(3 <= len(pl.member_ids) <= 6 for pl in plans)
    assert sum(len(pl.member_ids) for pl in plans) >= 12


def test_too_few_people_stay_unassigned():
    members = [p(1, "West", ["handarbeit"], ["so"]), p(2, "West", ["handarbeit"], ["so"])]
    assert form_circles(members) == []


def test_result_is_deterministic():
    members = [p(i, "Nord" if i % 2 else "Süd", ["garten", "lesen"], ["mo", "di"]) for i in range(1, 11)]
    first = [pl.member_ids for pl in form_circles(members)]
    second = [pl.member_ids for pl in form_circles(list(reversed(members)))]
    assert first == second
