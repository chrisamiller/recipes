"""Combine grocery lines that are the same food: "1 cup celery, diced" and "1 celery stalk" are about 3½ stalks.

Works from the text of each line whenever the list is shown, so nothing extra is stored and a better rule
here improves every recipe already saved. When a line isn't clearly the same food it stays separate:
an extra line is harmless, but butter must never be folded into dairy-free butter.

To teach it a conversion, add the food to FOODS. To make two names count as one food, add to SAME.
"""
import math
import re

from .sections import ORDER, section, singular

# food: (what you count it in, grams in one, grams in a cup), from USDA FoodData Central (SR Legacy).
# "medium" means the food itself is counted ("2 carrots"). None: not sold by the piece, so totals are weights.
FOODS = {
    "apple": ("medium", 182, 125), "asparagus": ("spear", 16, 134), "avocado": ("medium", 201, 150),
    "banana": ("medium", 118, 150), "beet": ("medium", 82, 136), "bell pepper": ("medium", 119, 149),
    "blueberry": (None, 0, 148), "broccoli": (None, 0, 91), "broccoli floret": (None, 0, 71),
    "brussels sprout": (None, 0, 88), "butter": ("stick", 113, 227), "butternut squash": (None, 0, 140),
    "cabbage": ("head", 908, 89), "carrot": ("medium", 61, 128), "cauliflower": ("head", 588, 107),
    "celery": ("stalk", 40, 101), "cheddar cheese": (None, 0, 113), "corn": ("ear", 102, 145),
    "cranberry": (None, 0, 100), "cucumber": ("medium", 301, 104), "eggplant": ("medium", 548, 82),
    "fennel bulb": ("medium", 234, 87), "garlic": ("clove", 3, 136), "grape": (None, 0, 151),
    "green bean": (None, 0, 100), "green onion": ("medium", 15, 100), "jalapeno": ("medium", 14, 90),
    "kale": (None, 0, 21), "leek": ("medium", 89, 89), "lemon juice": ("lemon", 48, 244),
    "lime juice": ("lime", 44, 242), "mango": ("medium", 336, 165), "monterey jack cheese": (None, 0, 113),
    "mozzarella cheese": (None, 0, 112), "mushroom": (None, 0, 70), "onion": ("medium", 110, 160),
    "parmesan cheese": (None, 0, 100), "peach": ("medium", 150, 154), "pear": ("medium", 178, 140),
    "pecan": (None, 0, 109), "potato": ("medium", 213, 150), "radish": (None, 0, 116),
    "spinach": (None, 0, 30), "strawberry": (None, 0, 166), "sweet potato": ("medium", 130, 133),
    "tomato": ("medium", 123, 180), "turnip": ("medium", 122, 130), "walnut": (None, 0, 117),
    "zucchini": ("medium", 196, 124),
}
# "red onion" stays a separate line from "onion", but weighs the same.
VARIETY = re.compile(r"^(red|yellow|white|orange|green|russet|gold|yukon gold|granny smith|gala|honeycrisp|roma) ")

SAME = {   # other name: the name to use (lower case, singular, no hyphens)
    "flour": "all purpose flour", "plain flour": "all purpose flour", "unbleached all purpose flour": "all purpose flour",
    "ground black pepper": "black pepper", "ground pepper": "black pepper", "pepper": "black pepper",
    "granulated sugar": "sugar", "white sugar": "sugar", "scallion": "green onion", "spring onion": "green onion",
    "button mushroom": "mushroom", "white mushroom": "mushroom", "baby spinach": "spinach",
    "chicken breast half": "chicken breast", "pecan half": "pecan", "walnut half": "walnut",
    "jalapeno pepper": "jalapeno", "jalapeño": "jalapeno", "jalapeño pepper": "jalapeno", "sweetcorn": "corn",
    "cheddar": "cheddar cheese", "mozzarella": "mozzarella cheese", "parmesan": "parmesan cheese",
    "monterey jack": "monterey jack cheese",
}

VOLUME = {"teaspoon": 1, "tablespoon": 3, "fluid ounce": 6, "cup": 48, "pint": 96, "quart": 192, "gallon": 768,
          "milliliter": .202884, "liter": 202.884}   # in teaspoons
WEIGHT = {"ounce": 28.35, "pound": 453.6, "gram": 1, "kilogram": 1000}
METRIC = {"milliliter", "liter", "gram", "kilogram"}
CONTAINERS = {"can", "jar", "package", "bag", "box", "bottle", "container", "carton"}
COUNTED = CONTAINERS | {"clove", "stalk", "stick", "slice", "bunch", "head", "sprig", "ear", "spear"}
SHORT = {"t": "teaspoon", "tsp": "teaspoon", "tb": "tablespoon", "tbs": "tablespoon", "tbsp": "tablespoon",
         "c": "cup", "fl oz": "fluid ounce", "pt": "pint", "qt": "quart", "ml": "milliliter", "l": "liter",
         "millilitre": "milliliter", "litre": "liter", "oz": "ounce", "lb": "pound", "g": "gram", "kg": "kilogram",
         "pkg": "package", "packet": "package", "rib": "stalk", "boxe": "box", "bunche": "bunch",
         "pinch": "some", "pinche": "some", "dash": "some", "dashe": "some"}
UNITS = {u: u for u in [*VOLUME, *WEIGHT, *COUNTED]} | SHORT
UNIT = "(" + "|".join(sorted(UNITS, key=len, reverse=True)) + r")s?\b\.?"

GLYPHS = {"½": "1/2", "⅓": "1/3", "⅔": "2/3", "¼": "1/4", "¾": "3/4", "⅛": "1/8", "⅜": "3/8", "⅝": "5/8", "⅞": "7/8",
          "⅕": "1/5", "⅖": "2/5", "⅗": "3/5", "⅘": "4/5", "⅙": "1/6", "⅚": "5/6"}
WORDS = {"half a": .5, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "a": 1, "an": 1}
N = r"\d{1,5}(?!\d)"
NUMBER = rf"(?:{N}(?:\s+|-){N}/{N}|{N}/{N}|{N}(?:\.{N})?)(?!\s*%)"     # not "2% milk"
QUANTITY = re.compile(rf"({NUMBER})(?:\s*(?:-|to\b|or\b)\s*({NUMBER}))?[\s-]*", re.I)
SIZE = r"\(?(\d{1,5}(?:\.\d{1,5})?)[\s-]*(oz|ounces?|g|grams?|lbs?|pounds?|ml)\b\.?\)?"
CONTAINER = r"(cans?|jars?|packages?|pkgs?|packets?|bags?|box(?:es)?|bottles?|containers?|cartons?)\b\.?"
SIZE_WORDS = re.compile(r"(?:(?:extra[ -]large|large|medium|small|whole|heaping|scant|level|generous)[ -]+(?:sized? )?)+", re.I)

PREP = re.compile(r"\b(?:extra[ -]large|large|medium|small|chopped|diced|minced|sliced|cubed|shredded|grated|beaten|melted|"
                  r"softened|packed|peeled|halved|quartered|drained|rinsed|trimmed|finely|roughly|coarsely|thinly|freshly|"
                  r"cracked|lightly|additional|divided|ripe|uncooked|skinless|boneless|optional)\b", re.I)
PREP_MATTERS = {"coconut", "almond", "beef", "pork", "lamb", "turkey", "chicken", "bread", "ham", "cheese"}   # "sliced almonds"
ENDING = re.compile(r"\s(?:plus|such as|like|to taste|to serve|at room temperature|(?:if|as) (?:needed|desired)|"
                    r"for (?:the|rolling|serving|garnish|dusting|greasing|topping|frying))\b.*", re.I)


def number(text: str) -> float:
    total = 0
    for part in re.split(r"\s+|-", text):
        top, _, bottom = part.partition("/")
        total += float(top) / (float(bottom or 1) or 1)
    return total


def food(key: str):
    return FOODS.get(key) or FOODS.get(VARIETY.sub("", key))


def parse(line: str) -> dict:
    """{key, name, unit, low, high, metric}. `key` is the same for the same food. `unit` is "volume" (low and high
    are in teaspoons), "weight" (grams), something counted ("stalk", "15 oz can", or "" for the food itself),
    or None when there is no amount."""
    text = line.replace("*", " ").replace("⁄", "/").replace("–", "-").replace("—", "-").replace("’", "'")
    text = re.sub("|".join(GLYPHS), lambda m: f" {GLYPHS[m[0]]}", text)
    text = " ".join(text.split())
    low = high = unit = None
    metric = False
    if m := QUANTITY.match(text):
        low, high = number(m[1]), number(m[2] or m[1])
    elif m := re.match(rf"({'|'.join(WORDS)})\s+(?=(?:{SIZE_WORDS.pattern})?{UNIT})", text, re.I):
        low = high = WORDS[m[1].lower()]
    if m:
        rest, unit = text[m.end():], ""
        sized = re.match(rf"{SIZE}\s*{CONTAINER}", rest, re.I)
        if sized:                                                        # 1 10 oz. can Rotel
            size, rest = (sized[1], sized[2], sized[3]), rest[sized.end():]
        elif (sized := re.match(rf"{SIZE}\s*{CONTAINER}", text, re.I)):   # 14-oz can tomatoes
            size, rest = (sized[1], sized[2], sized[3]), text[sized.end():]
            low = high = 1
        elif (sized := re.match(rf"{CONTAINER}\s*\({SIZE}\s*\)?", rest, re.I)):   # 1 can (15 oz) black beans
            size, rest = (sized[2], sized[3], sized[1]), rest[sized.end():]
        if sized:
            measure = {"ounce": "oz", "pound": "lb", "gram": "g", "milliliter": "ml"}[UNITS[singular(size[1].lower())]]
            unit = f"{size[0]} {measure} {UNITS[singular(size[2].lower())]}"
        elif u := re.match(rf"(?:{SIZE_WORDS.pattern})?{UNIT}", rest, re.I):
            word = u[1]
            found = "tablespoon" if word == "T" else UNITS[word.lower()]
            metric = found in METRIC
            if found in VOLUME:
                unit, low, high = "volume", low * VOLUME[found], high * VOLUME[found]
            elif found in WEIGHT:
                unit, low, high = "weight", low * WEIGHT[found], high * WEIGHT[found]
            else:
                unit = found
            if rest[u.end():].strip(" ,"):
                rest = rest[u.end():]
            else:                                                        # "6 cloves" is the spice, not a unit
                unit = ""
        text = rest
        if unit == "some":
            low = high = unit = None

    while (bare := re.sub(r"\([^()]*\)", " ", text)) != text:
        text = bare
    text = re.sub(r"\(.*|\)", " ", text)
    text = re.sub(r"\bfresh or frozen\b|\bfrozen or fresh\b", " ", text, flags=re.I)
    text = re.sub(r",\s*or\b.*|\bor,.*", " ", text, flags=re.I)
    text = ENDING.sub("", " " + text)
    text = re.sub(r"^\s*of\b", " ", text, flags=re.I)
    if not re.search(r"\bor\b", text):            # "vegetable or mushroom broth" is left whole, as its own food
        container = unit and unit.split()[-1] in CONTAINERS     # canned diced tomatoes are a thing you buy
        parts = []
        for part in text.split(","):
            clean = part if container else PREP.sub(" ", part)
            clean = " ".join(clean.split()).strip(" -.")
            if singular(clean.lower()) in PREP_MATTERS:
                clean = " ".join(part.split())
            if clean:
                parts.append(clean)
                if clean.lower() != "unsweetened":
                    break
        text = " ".join(parts)
    name = " ".join(text.split()).strip(" -.,") or " ".join(line.split())

    key = singular(name.lower().replace("-", " "))
    if key.startswith("fresh ") and food(key[6:]):
        key, name = key[6:], name[6:]
    if unit == "" and (m := re.fullmatch(rf"(.+) {UNIT}", key)) and UNITS[m[2]] in COUNTED and food(m[1]):
        key, unit = m[1], UNITS[m[2]]                                    # "1 celery stalk"
        name = name.rsplit(" ", 1)[0]
    if key.endswith(" stock"):
        key = key[:-5] + "broth"
    if not (key == "pepper" and unit == ""):                             # "2 peppers" aren't black pepper
        key = SAME.get(key, key)
    if unit == "" and food(key) and food(key)[0] == "medium":
        unit = "medium"
    return {"key": key, "name": name, "unit": unit, "low": low, "high": high, "metric": metric}


# --- writing amounts ---

FRACTIONS = [(0, ""), (1/8, "⅛"), (1/4, "¼"), (1/3, "⅓"), (1/2, "½"), (2/3, "⅔"), (3/4, "¾"), (1, "")]


def nice(x: float) -> bool:
    return min(abs(x % 1 - f) for f, _ in FRACTIONS) < .02


def show(x: float) -> str:
    whole, (part, glyph) = int(x), min(FRACTIONS, key=lambda f: abs(x % 1 - f[0]))
    whole += part == 1
    return f"{whole or ''}{glyph}" or "0"


def span(low: float, high: float, unit: str) -> str:
    numbers = show(low) if show(low) == show(high) else f"{show(low)}–{show(high)}"
    if unit in ("", "medium"):
        return numbers
    if high > 1 and unit not in ("tsp", "Tbsp", "oz", "lb", "g", "kg", "ml"):
        unit += "es" if unit.endswith(("ch", "x")) else "s"
    return f"{numbers} {unit}"


def up(x: float, step: float) -> float:
    """Rounded up to a multiple of `step`, forgiving a small excess."""
    return max(step, math.ceil(x / step - .15) * step)


def measured(unit: str, low: float, high: float, metric: bool) -> str:
    if unit == "weight" and metric:
        return span(round(low), round(high), "g") if high < 1000 else span(up(low / 1000, .25), up(high / 1000, .25), "kg")
    if unit == "weight":
        low, high = low / 28.35, high / 28.35
        return span(up(low, .5), up(high, .5), "oz") if high < 15.9 else span(up(low / 16, .25), up(high / 16, .25), "lb")
    if metric:
        return span(round(low / .202884), round(high / .202884), "ml")
    for size, name, least, most in ((48, "cup", .25, 1e9), (3, "Tbsp", 1, 8), (1, "tsp", 0, 12)):
        a, b = low / size, high / size
        if a >= least - .01 and b < most and nice(a) and nice(b):
            return span(a, b, name)
    if high >= 12:
        return "about " + span(up(low / 48, .25), up(high / 48, .25), "cup")
    return "about " + span(up(low, .25), up(high, .25), "tsp")


def about(kind: tuple, low: float, high: float) -> str:
    """Grams of a food, as you'd buy it: "about 3½ stalks"."""
    piece, each, _ = kind
    if not piece:
        return "about " + measured("weight", low, high, False)
    text = span(up(low / each, .5), up(high / each, .5), piece)
    return f"about {text}" + (" medium" if piece == "medium" else "")


def total(parts: list[dict]) -> str:
    sums, order = {}, []
    for p in parts:
        if p["unit"] is None:
            continue
        s = sums.setdefault(p["unit"], [0, 0, True])
        s[0] += p["low"]; s[1] += p["high"]; s[2] &= p["metric"]
    kind = food(parts[0]["key"])
    grams = {}
    if kind:
        grams = {"weight": 1, "volume": kind[2] / 48} | ({kind[0]: kind[1]} if kind[0] else {})
    same = [u for u in sums if u in grams]
    if len(same) > 1:
        order.append(about(kind, *(sum(sums[u][i] * grams[u] for u in same) for i in (0, 1))))
        for u in same:
            del sums[u]
    for unit, (low, high, metric) in sums.items():
        if unit in ("volume", "weight"):
            text = measured(unit, low, high, metric)
            if unit in grams and kind[0]:
                text += f" ({about(kind, low * grams[unit], high * grams[unit])})"
        else:
            text = span(low, high, unit)
        order.append(text)
    more = order and any(p["unit"] is None for p in parts)      # "salt to taste"
    return " + ".join(order) + (", plus more" if more else "")


def usual_section(line: str) -> tuple[str, str]:
    """(food, the section our rules give it): together these identify what is being moved, so that moving
    canned corn leaves fresh corn alone."""
    p = parse(line)
    return p["key"], section(line, p["key"], p["unit"], p["high"])


def combine(items: list[dict], moved: dict[tuple[str, str], str] = {}) -> list[dict]:
    """The grocery list as [{name, amount, section, checked, items}], by section of the store and then in the order
    things were added. A food you've checked off doesn't absorb one added later, and canned corn stays apart from
    fresh. A line with nothing to combine with keeps its own wording as the name. `moved` gives the section chosen
    by hand for a usual_section()."""
    groups = {}
    for item in items:
        groups.setdefault((*usual_section(item["text"]), item["checked"]), []).append((parse(item["text"]), item))
    out = []
    for (key, place, checked), found in groups.items():
        parts = [p for p, _ in found]
        name, amount = found[0][1]["text"], ""
        if len(found) > 1:
            own = [p["name"] for p in parts if singular(p["name"].lower().replace("-", " ")) == key]
            name = max(own, key=len, default=key)
            name, amount = name[0].upper() + name[1:], total(parts)
        out.append({"name": name, "amount": amount, "section": moved.get((key, place), place), "checked": checked,
                    "items": [i for _, i in found]})
    return sorted(out, key=lambda row: ORDER.index(row["section"]))
