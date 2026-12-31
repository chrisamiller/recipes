"""Suggest tags for a recipe with plain keyword rules. The user reviews them before saving.

To teach it a new tag, add it to VOCABULARY (the choices shown in the editor) and add a pattern to
LABEL_RULES. Label rules look at the title, category and keywords, never the ingredients: otherwise
anything with a cup of bread crumbs would be tagged "bread".
"""
import re

VOCABULARY = {
    "Meal": ["breakfast", "lunch", "dinner"],
    "Course": ["main", "side dish", "appetizer", "snack", "dessert", "drink", "sauce"],
    "Type": ["soup", "salad", "casserole", "pasta", "sandwich", "pizza", "bread", "pie", "cake", "cookie", "candy",
             "baking"],
    "Main ingredient": ["meat", "chicken", "beef", "pork", "turkey", "lamb", "seafood", "beans", "tofu"],
    "Diet": ["vegan", "vegetarian", "dairy-free", "gluten-free"],
    "Method": ["slow cooker", "instant pot", "grill", "no-bake"],
    "Cuisine": ["italian", "mexican", "chinese", "indian", "thai", "japanese", "greek", "mediterranean"],
    "Occasion": ["thanksgiving", "christmas", "hanukkah", "passover"],
}

LABEL_RULES = {
    "breakfast": r"breakfast|brunch|pancakes?|waffles?|french toast|oatmeal|granola|omelet(te)?s?|muffins?|scones?",
    "lunch": r"lunch(es)?",
    "dinner": r"dinners?|supper",
    "main": r"mains?|main (dish|course)(es)?|entr[ée]es?",
    "side dish": r"sides?|side dish(es)?",
    "appetizer": r"appetizers?|starters?|hors d'oeuvres?|dips?|hummus",
    "snack": r"snacks?",
    "dessert": r"desserts?|brownies?|puddings?|ice cream|cobbler|cheesecakes?|fudge|cupcakes?|tarts?|fruit crisp|"
               r"apple crisp",
    "drink": r"drinks?|beverages?|cocktails?|smoothies?|lemonade|hot chocolate|punch",
    "sauce": r"sauces?|dressings?|gravy|salsa|pesto|marinades?|chutney",
    "soup": r"soups?|stews?|chil[il]i?|chowders?|bisque|gumbo",
    "salad": r"salads?|(cole)?slaw",
    "casserole": r"casseroles?|gratin|hotdish",
    "pasta": r"pasta|spaghetti|lasagn[ae]|macaroni|mac (and|&|n) cheese|noodles?|ravioli|gnocchi|fettuccine|penne",
    "sandwich": r"sandwich(es)?|burgers?|wraps?|sliders?|paninis?",
    "pizza": r"pizzas?|calzones?",
    "bread": r"breads?|biscuits?|rolls?|focaccia|challah|bagels?|loaf bread|naan",
    "pie": r"pies?|galettes?",
    "cake": r"cakes?|cupcakes?|cheesecakes?",
    "cookie": r"cookies?|biscotti|snickerdoodles?|shortbread",
    "candy": r"cand(y|ies)|fudge|truffles?|toffee|caramels?",
    "vegan": r"vegan|plant[- ]based",
    "vegetarian": r"vegetarian|meatless",
    "dairy-free": r"(dairy|lactose)[- ]free|non-?dairy|pareve|low lactose",
    "gluten-free": r"gluten[- ]free",
    "slow cooker": r"slow[- ]cooker|crock[- ]?pot",
    "instant pot": r"instant pot|pressure cooker",
    "grill": r"grill(ed|ing)?|bbq|barbecued?",
    "no-bake": r"no[- ]bake",
    "beans": r"beans?|lentils?|chickpeas?",
    "tofu": r"tofu|tempeh",
    "thanksgiving": r"thanksgiving",
    "christmas": r"christmas",
    "hanukkah": r"(ch|h)anukk?ah?",
    "passover": r"passover|pesach",
    **{c: c for c in VOCABULARY["Cuisine"]},
}
# Phrases that would set off the wrong rule.
NOT_LABELS = (r"pot[- ]?pies?|(shepherd|cottage)('?s)? pies?|crab cakes?|rice cakes?|fish cakes?|potato cakes?|"
              r"green beans?|vanilla beans?|spring rolls?|egg rolls?|sushi rolls?|(cinnamon|sweet) (?=rolls?)|"
              r"gluten[- ]free (?=flour)")

MEATS = {
    "chicken": r"chicken",
    "beef": r"beef|steaks?|brisket|ground chuck",
    "pork": r"pork|bacon|ham|prosciutto|pancetta",
    "turkey": r"turkey",
    "lamb": r"lamb",
    "seafood": r"fish|salmon|tuna|cod|tilapia|halibut|shrimp|prawns?|crab|lobster|scallops?|clams?|mussels?",
    "meat": r"meat|meatballs?|sausages?|pepperoni|salami",
}
_animal = "|".join(MEATS.values())
# "Chicken broth", "fish sauce" and "vegan beef" don't make a dish meaty.
NOT_MEAT = (rf"\b(?:{_animal})(?:\W+or\W+\w+)?[- ]+(?:stock|broth|bouillon|base|seasoning|sauce|flavou?red|style)\b|"
            rf"\b(?:vegan|vegetarian|plant[- ]based|meatless|meat[- ]?free|mock|faux|fake|imitation|impossible|beyond)"
            rf"\W+(?:\w+\W+)?(?:{_animal})\b|\bmeat (?:thermometer|substitute)s?\b|\bsteak seasoning\b")


def _has(pattern: str, text: str) -> bool:
    return re.search(rf"\b(?:{pattern})\b", text) is not None


def ordered(tags) -> list[str]:
    """Vocabulary order first, then anything the user made up."""
    known = [t for group in VOCABULARY.values() for t in group]
    return [t for t in known if t in tags] + sorted(set(tags) - set(known))


def suggest(title: str, ingredients: list[str], labels: list[str] = ()) -> list[str]:
    """Tags for a recipe. `labels` are the site's own category, cuisine, diet and keywords."""
    labels = [label.strip().lower() for part in labels for label in part.split(",")]
    # A pie crust labeled "Italian-Inspired" isn't Italian, even if "Italian" is also a keyword.
    inspired = {m[1] for label in labels if (m := re.fullmatch(r"(.+)[- ]inspired", label))}
    labels = [label for label in labels if label not in inspired and not label.endswith("inspired")]
    raw = " | ".join([title, *labels]).lower().replace("’", "'")
    text = re.sub(rf"\b(?:{NOT_LABELS})", " ", raw)
    tags = {tag for tag, pattern in LABEL_RULES.items() if _has(pattern, text)}

    if "vegan" in tags:
        tags |= {"vegetarian", "dairy-free"}
    if "vegetarian" not in tags:
        food = re.sub(NOT_MEAT, " ", " | ".join([title, *ingredients]).lower())
        meats = {tag for tag, pattern in MEATS.items() if _has(pattern, food)}
        tags |= meats
        if meats - {"seafood"}:
            tags.add("meat")

    if tags & {"pie", "cake", "cookie", "candy"}:
        tags.add("dessert")
    if tags & {"pie", "cake", "cookie", "bread"} and "no-bake" not in tags:
        tags.add("baking")
    if "salad" in tags and not tags & {"meat", "seafood", "main"}:
        tags.add("side dish")
    hearty = {"meat", "seafood", "soup", "pasta", "pizza", "casserole"}
    pot_pie = _has(r"pot[- ]?pies?|(shepherd|cottage)('?s)? pies?", raw)
    if (tags & hearty or pot_pie) and not tags & {"side dish", "appetizer", "snack", "dessert", "breakfast", "sauce"}:
        tags.add("main")
    if "main" in tags and not tags & {"breakfast", "lunch"}:
        tags.add("dinner")
    return ordered(tags)
