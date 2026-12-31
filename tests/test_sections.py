import pytest

from app import sections, shopping


def rows(*lines):
    return shopping.combine([{"text": t, "checked": False} for t in lines])


@pytest.mark.parametrize("place, lines", {
    sections.BAKERY: "bread; hot dog buns; 1 baguette (sliced)",
    sections.PRODUCE: "2 cups carrots, diced; bananas; 2 peppers; 1 red pepper; ginger; butter lettuce; eggplant; "
                      "juice of 1 lemon; 2 Tbsp lemon juice; fresh or frozen green beans; oregano; 1 bunch parsley; "
                      "1 tablespoon fresh thyme leaves (or 1 tsp dried); 1 bunch rapini; 1 bunch mystery greenery; 1 kohlrabi; 2 celery ribs; celery ribs; seitan",
    sections.GRAINS: "rice; 1/2 lb. fusili pasta; rolled oats; mac & cheese; egg noodles; 2 cups sorghum; Cheerios",
    sections.PANTRY: "2 cups chicken broth; peanut butter; 1 can corn; 1 jar pickled jalapeños; ground ginger; "
                     "1 tsp dried thyme; 1 tsp thyme; pepper; red pepper flakes; full-fat coconut milk; baking soda; "
                     "cream of mushroom soup; apple cider vinegar; pumpkin purée; 1 can (15 oz*) black beans, drained; "
                     "tuna in olive oil; dried cranberries; vegetable or mushroom broth; almond flour; chocolate chips; "
                     "1 10 oz. can Rotel (diced tomatoes with green chiles); 1 can hearts of palm; 2 Tbsp lemon curd; 2 Tbsp sumac",
    sections.SNACKS: "chips; bag of potato chips; ¼ cup chopped walnuts; cookies; brownies; granola bars",
    sections.DRINKS: "coffee; orange juice; soda; 1 cup red wine, like merlot; water",
    sections.WORLD: "soy sauce; toasted sesame oil; 7 oz wide rice noodles; tortillas; 1 cup tomato chutney; chipotle peppers in adobo sauce",
    sections.MEAT: "ground beef; hot dogs; 1 rack of ribs; 1 lb salmon, thawed if frozen; "
                   "1 pound skinless, boneless chicken breast halves, cubed",
    sections.FROZEN: "ice cream; 1 cup frozen green peas; corn, frozen; strawberries (frozen); 1 unbaked vegan pie crust",
    sections.DAIRY: "milk; 2 eggs; almond milk; dairy-free butter; half-and-half; cream cheese; Gruyère; "
                    "1 cup dairy-free mozarella-style shreds",
    sections.OTHER: "paper towels; dish soap; 42; !",
}.items())
def test_section(place, lines):
    lines = lines.split("; ")
    assert {t: rows(t)[0]["section"] for t in lines} == dict.fromkeys(lines, place)


def test_no_food_is_listed_in_two_sections():
    seen = {}
    for place, names in [*sections.SECTIONS.items(), ("herb", sections.HERBS)]:
        for name in names.split(","):
            assert seen.setdefault(sections.words(name), place) == place, name


def test_list_is_in_store_order_and_canned_stays_apart_from_fresh():
    found = rows("milk", "2 ears corn", "1 can corn", "napkins", "1 onion", "bread", "1 ear corn")
    assert [(r["section"], r["name"], r["amount"]) for r in found] == [
        ("Bakery", "bread", ""), ("Fresh Produce", "Corn", "3 ears"), ("Fresh Produce", "1 onion", ""),
        ("Canned Goods & Baking", "1 can corn", ""), ("Dairy", "milk", ""), ("Everything Else", "napkins", "")]
