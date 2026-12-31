import pytest

from app.tags import LABEL_RULES, MEATS, VOCABULARY, suggest

CASES = [   # title, ingredients, labels, tags it must have, tags it must not have
    ("Easy Vegan Pumpkin Pie", ["1 can pumpkin"], [], "dessert pie baking vegan vegetarian dairy-free", "main dinner"),
    ("Easy Vegan Pie Crust", ["2 cups flour"], [], "pie baking vegan", "main meat"),
    ("Vegan Green Bean Casserole", ["1 lb green beans"], ["Side Dish"], "side dish|casserole|vegan", "main beans dinner"),
    ('Hearty Vegan Vegetable "Beef" Stew', ["1 bag vegan beef tips"], [], "soup main dinner vegan", "beef meat dessert"),
    ("Creamy Broccoli Apple Salad", ["1/2 cup mayonnaise"], [], "side dish|salad", "main meat vegan dessert"),
    ("Dairy Free Chicken Pot Pie", ["1 pound chicken breast"], ["Dairy Free Chicken Recipes"],
     "main dinner meat chicken dairy-free", "dessert pie"),
    ("Mushroom Risotto", ["4 cups chicken broth", "1 cup rice"], [], "", "chicken meat"),
    ("Minestrone Soup", ["4 cups chicken or beef stock"], [], "soup main dinner", "chicken beef meat"),
    ("Pad Thai", ["2 tbsp fish sauce", "8 oz shrimp"], ["Thai"], "thai seafood main dinner", "meat"),
    ("Shepherd's Pie", ["1 lb ground lamb"], [], "main dinner lamb meat", "pie dessert"),
    ("Chocolate Chip Cookies", ["2 cups flour"], [], "cookie dessert baking", "main"),
    ("No-Bake Cheesecake", [], [], "cake dessert no-bake", "baking"),
    ("Chicken Caesar Salad", ["2 chicken breasts"], [], "salad chicken main", "side dish"),
    ("Banana Pancakes", [], [], "breakfast", "cake dessert dinner"),
    ("Crab Cakes", ["1 lb crab"], [], "seafood main", "cake dessert"),
    ("Bread Pudding", ["6 slices bread"], [], "dessert", ""),
    ("Graham Cracker Toffee", ["1 sleeve graham crackers"], [], "candy dessert", "pork meat"),
]


def split(names):
    return {n for n in names.split("|")} if "|" in names else set(names.replace("side dish", "side_dish").split())


@pytest.mark.parametrize("title,ingredients,labels,yes,no", CASES, ids=[c[0] for c in CASES])
def test_suggestions(title, ingredients, labels, yes, no):
    found = {t.replace(" ", "_") for t in suggest(title, ingredients, labels)}
    assert {t.replace(" ", "_") for t in split(yes)} <= found
    assert not {t.replace(" ", "_") for t in split(no)} & found


def test_every_rule_makes_a_tag_that_can_be_chosen():
    known = {t for group in VOCABULARY.values() for t in group}
    assert set(LABEL_RULES) | set(MEATS) <= known
