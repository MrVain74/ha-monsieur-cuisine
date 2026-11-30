import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "custom_components" / "monsieur_cuisine"))

from mcbridge.account import ShoppingEntry  # noqa: E402
from mcbridge.shopping_copy import marker, plan_copy  # noqa: E402


def entry(summary, key, ticked=False):
    return ShoppingEntry(None, summary, ticked, key)


def apply(plan, items):
    """Simulate the target list after a copy, as todo.add_item/update_item would leave it."""
    items = [dict(item) for item in items]
    for change in plan.update:
        target = next(item for item in items if item["uid"] == change["uid"])
        target.update(summary=change["summary"], description=change["description"], status="needs_action")
    for number, new in enumerate(plan.add):
        items.append({"uid": f"new-{len(items)}-{number}", "status": "needs_action", **new})
    return items


def test_repeat_copy_preserves_quantity_and_identity():
    week = [("Vegetables", [entry("540 g onions", "onions"), entry("200 g carrots", "carrots")])]
    first = plan_copy("A", week, [])
    assert [a["summary"] for a in first.add] == ["200 g carrots", "540 g onions"]
    listed = apply(first, [])
    again = plan_copy("A", week, listed)
    assert (again.add, again.update, again.unchanged) == ([], [], 2)
    more = [("Vegetables", [entry("640 g onions", "onions"), entry("200 g carrots", "carrots")])]
    changed = plan_copy("A", more, listed)
    onions = next(item for item in listed if item["summary"] == "540 g onions")
    assert changed.add == []
    assert [(u["uid"], u["summary"]) for u in changed.update] == [(onions["uid"], "640 g onions")]
    assert marker("A", "onions") in changed.update[0]["description"]


def test_local_ticks_are_scoped_to_the_selected_list():
    week = [("Vegetables", [entry("540 g onions", "onions")])]
    bought_here = [{"uid": "1", "summary": "540 g onions", "status": "completed",
                    "description": "Fruit & vegetables\n" + marker("A", "onions")}]
    kept = plan_copy("A", week, bought_here)
    assert (kept.add, kept.update, kept.unchanged) == ([], [], 1)
    other_account = [{"uid": "2", "summary": "540 g onions", "status": "completed",
                      "description": marker("B", "onions")}, {"uid": "3", "summary": "540 g onions", "status": "needs_action"}]
    fresh = plan_copy("A", week, other_account)
    assert [a["summary"] for a in fresh.add] == ["540 g onions"]
    assert fresh.update == []
    # Lines ticked in the manufacturer list are bought and not copied.
    assert plan_copy("A", [("Vegetables", [entry("540 g onions", "onions", ticked=True)])], []).add == []


def test_missing_or_colliding_source_id_is_reported():
    week = [("", [entry("? ", None)]), ("Vegetables", [entry("2 onions", "onions")]), ("Other", [entry("1 onions", "onions")])]
    plan = plan_copy("A", week, [])
    # A missing identity is reported; the same ingredient in two categories is one purchase.
    assert [(p["kind"], p["text"]) for p in plan.problems] == [("missing", "? ")]
    assert [a["summary"] for a in plan.add] == ["2 onions + 1 onions"]
    twice = [{"uid": str(n), "summary": "2 onions", "description": marker("A", "onions")} for n in (1, 2)]
    assert [p["kind"] for p in plan_copy("A", week[1:2], twice).problems] == ["collision"]
    # A bought line and an open line of the same ingredient are no collision.
    mixed = [("Vegetables", [entry("2 onions", "onions", ticked=True), entry("1 onions", "onions")])]
    assert ([a["summary"] for a in plan_copy("A", mixed, []).add], plan_copy("A", mixed, []).problems) == (["1 onions"], [])


def test_a_renamed_item_keeps_its_name_until_the_quantity_changes():
    week = [("Vegetables", [entry("540 g onions", "onions")])]
    listed = apply(plan_copy("A", week, []), [])
    listed[0].update(summary="Onions (red ones)", status="completed")
    kept = plan_copy("A", week, listed)
    assert (kept.add, kept.update, kept.unchanged) == ([], [], 1)
    more = plan_copy("A", [("Vegetables", [entry("640 g onions", "onions")])], listed)
    assert [u["summary"] for u in more.update] == ["640 g onions"]
    # An item copied before the source line existed falls back to its own title.
    older = [{"uid": "o", "summary": "Onions", "status": "needs_action", "description": marker("A", "onions")}]
    assert [u["uid"] for u in plan_copy("A", week, older).update] == ["o"]
    # A free item with a line break is stored on one line and is not "changed" on the next run.
    broken = [("", [entry("2 bags\nof onions", "onions")])]
    once = apply(plan_copy("A", broken, []), [])
    assert plan_copy("A", broken, once).unchanged == 1
    # Items without any description are someone else's and stay untouched.
    assert [a["summary"] for a in plan_copy("A", week, [{"uid": "x", "summary": "540 g onions"}]).add] == ["540 g onions"]


def test_staples_stay_out_unless_requested():
    week = [("", [entry("9 tsp salt", "salt"), entry("540 g onions", "onions")])]
    plan = plan_copy("A", week, [], {"produce": "Fruit & vegetables"})
    assert ([a["summary"] for a in plan.add], plan.skipped_staples) == (["540 g onions"], 1)
    assert plan.add[0]["description"].startswith("Fruit & vegetables\n")
    assert [a["summary"] for a in plan_copy("A", week, [], include_staples=True).add] == ["540 g onions", "9 tsp salt"]
