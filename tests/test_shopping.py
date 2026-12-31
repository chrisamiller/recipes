import random

import pytest

from app import shopping


def combined(*lines):
    """What the list shows: "Name: amount" for combined rows, and the line itself for the rest."""
    rows = shopping.combine([{"text": t, "checked": False} for t in lines])
    return [f"{r['name']}: {r['amount']}".removesuffix(": ") for r in rows]


@pytest.mark.parametrize("lines, shown", [
    # different measures of one food, using its weight
    (["1 cup celery, diced", "1 celery stalk, diced (optional)"], "Celery: about 3½ stalks"),
    (["2 cups carrots, diced", "1/2 cup shredded carrots", "2 medium carrots"], "Carrots: about 7½ medium"),
    (["5–6 garlic cloves, peeled*", "2 teaspoons minced garlic", "3 cloves of garlic"], "Garlic: about 10–11 cloves"),
    (["8 ounces mushrooms, sliced", "1 cup button mushrooms"], "Mushrooms: about 10½ oz"),
    (["1 stick butter", "2 Tbsp butter, melted"], "Butter: about 1½ sticks"),
    # the same measure is added exactly
    (["1/4 cup cornstarch", "1 tsp cornstarch"], "Cornstarch: 4⅓ Tbsp"),
    (["½ cup mayonnaise", "¾ cup Mayonnaise"], "Mayonnaise: 1¼ cups"),
    (["1 ½ cup almond milk", "1-1/2 cups almond milk"], "Almond milk: 3 cups"),
    (["1/2 lb. fusili pasta", "4 oz fusili pasta"], "Fusili pasta: 12 oz"),
    (["200 g rice", "300 grams rice"], "Rice: 500 g"),
    (["2 green onions, sliced", "2 scallions"], "Green onions: 4"),
    (["6 slices bacon plus 1 TBSP grease", "3 slices bacon"], "Bacon: 9 slices"),
    (["2 T olive oil", "1 t olive oil"], "Olive oil: 2⅓ Tbsp"),
    (["1 bunch parsley", "2 bunches parsley"], "Parsley: 3 bunches"),
    # an equivalent is added where it helps at the store
    (["2 tbsp Lemon juice", "2 tablespoons lemon juice"], "Lemon juice: ¼ cup (about 1½ lemons)"),
    # cans keep their size
    (["1 can (15 oz*) black beans, drained", "2 15-oz cans black beans"], "Black beans: 3 15 oz cans"),
    # measures that can't be converted are listed side by side
    (["1 cup salsa", "1 jar salsa"], "Salsa: 1 cup + 1 jar"),
    (["1 tsp salt", "Salt, to taste", "½ teaspoon salt"], "Salt: 1½ tsp, plus more"),
    (["salt", "additional salt, to taste"], "Salt"),
    (["1/4 cup flour", "1/4 cup all-purpose flour (plus more for rolling)"], "All-purpose flour: ½ cup"),
    (["1 pound skinless, boneless chicken breast halves, cubed", "8 oz chicken breasts"], "Chicken breasts: 1½ lb"),
])
def test_combines(lines, shown):
    assert combined(*lines) == [shown]


@pytest.mark.parametrize("a, b", [
    ("2 tbsp butter", "2 tbsp dairy-free butter"),
    ("1 cup milk", "1 cup dairy free milk"),
    ("1 cup unsweetened almond milk", "1 cup almond milk"),
    ("1 cup vegetable broth", "1 cup chicken broth"),
    ("5 cups vegetable or mushroom broth", "1 cup vegetable broth"),
    ("2 peppers", "1 tsp pepper"),
    ("2 cups frozen broccoli florets", "2 cups broccoli florets"),
    ("1 can diced tomatoes", "2 tomatoes, diced"),
    ("1 tsp ground ginger", "1 tbsp fresh ginger"),
    ("2 sweet potatoes", "2 potatoes"),
    ("1 cup shredded coconut", "1 coconut"),
    ("2% milk", "1 cup milk"),
])
def test_keeps_different_foods_apart(a, b):
    assert sorted(combined(a, b)) == sorted([a, b])


def test_any_text_is_safe():
    pieces = ["1", "/", "0", "½", "-", "–", " ", "(", ")", "oz", "can", "cup", ",", "or", "*", "celery", "9" * 400, "%", "s", "a", "."]
    rng = random.Random(1)
    lines = ["".join(rng.choices(pieces, k=rng.randint(1, 9))).strip() or "x" for _ in range(20_000)]
    rows = shopping.combine([{"text": t, "checked": False} for t in lines])
    assert sum(len(r["items"]) for r in rows) == len(lines)
    assert all(r["name"] for r in rows)
