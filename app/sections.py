"""Which part of the store a grocery line belongs to: "2 cups chicken broth" is Canned Goods & Baking.

Looks for the foods listed below in the line. The one that ends last wins, since the last word is usually the
thing itself (chicken broth, apple juice, tomato soup), and a longer name beats a shorter one (peanut butter is
not butter). Then how it's sold can move it: frozen, canned, dried. Unknown foods go in "Everything Else".
Foods moved by hand on the grocery page are applied afterward, in shopping.combine.

To move or add a food, edit SECTIONS. The order here is the order on the list. Write names in lower case
without accents or hyphens; plurals are handled.
"""
import re
import unicodedata

BAKERY, PRODUCE, GRAINS, PANTRY, SNACKS, DRINKS, WORLD, MEAT, FROZEN, DAIRY, OTHER = (
    "Bakery", "Fresh Produce", "Grains, Pasta & Breakfast", "Canned Goods & Baking", "Snacks", "Beverages",
    "International / Specialty", "Meat", "Frozen Foods", "Dairy", "Everything Else")
ORDER = [BAKERY, PRODUCE, GRAINS, PANTRY, SNACKS, DRINKS, WORLD, MEAT, FROZEN, DAIRY, OTHER]

SECTIONS = {
    BAKERY: """bread, baguette, bun, roll, bagel, pita, naan, croissant, english muffin, muffin, brioche, ciabatta,
        sourdough, focaccia, cake, cupcake, cheesecake, pie, donut, doughnut, pastry, breadstick, crouton, flatbread""",
    PRODUCE: """apple, apricot, artichoke, arugula, asparagus, avocado, banana, bean sprout, beet, bell pepper, berry,
        blackberry, blueberry, bok choy, broccoli, broccolini, brussels sprout, cabbage, cantaloupe, carrot, cassava, cauliflower,
        celery, celery rib, chard, cherry, chili, chile, cilantro, clementine, coleslaw mix, collard, corn, cranberry, cucumber,
        eggplant, endive, fennel, fig, fruit, garlic, ginger, grape, grapefruit, green, green bean, green onion, herb,
        honeydew, hummus, jalapeno, jicama, kale, kiwi, kohlrabi, leek, lemon, lemon juice, lemon zest, lemongrass, lettuce, lime,
        lime juice, lime zest, mandarin, mango, melon, mushroom, nectarine, okra, onion, orange, orange zest, papaya,
        parsnip, pea, peach, pear, pepper, pineapple, plantain, plum, pomegranate, potato, poblano, pumpkin, radicchio,
        radish, rapini, raspberry, rhubarb, romaine, rutabaga, salad, salad kit, scallion, seitan, serrano, shallot, snap pea, snow pea,
        spinach, spring mix, sprout, squash, strawberry, sweet potato, tangerine, tempeh, tofu, tomatillo, tomato,
        turnip, vegetable, veggie, watercress, watermelon, yam, yuca, zest, zucchini, zucchini noodle""",
    GRAINS: """angel hair, barley, bran flake, bulgur, cereal, cheerio, corn flake, couscous, egg noodle, farfalle, farro,
        fettuccine, fusili, fusilli, gnocchi, granola, grits, lasagna, linguine, mac and cheese, macaroni,
        macaroni and cheese, millet, muesli, noodle, oat, oatmeal, orzo, pancake mix, pappardelle, pasta, pasta shell,
        penne, polenta, pop tart, quinoa, ravioli, rice, rigatoni, rotini, shell, sorghum, spaghetti, tortellini, waffle mix, ziti""",
    PANTRY: """agave, allspice, almond butter, applesauce, artichoke heart, baking powder, baking soda, bay leaf, bean,
        black pepper, bouillon, bouillon cube, bouillon paste, better than bouillon, bread crumb, breadcrumb, broth,
        butter bean, caper, cardamom, cashew butter, cayenne, cayenne pepper, chickpea, chili flake, chili powder,
        chocolate, chocolate chip, cinnamon, clove, cocoa, coconut, coconut cream, coconut milk, condensed milk,
        cooking spray, cooking wine, coriander, cornmeal, cornstarch, cream of chicken, cream of mushroom,
        cream of tartar, cumin, dressing, evaporated milk, extract, filling, flake, flour, food coloring, french fried onion,
        frosting, garbanzo, gelatin, graham cracker crust, green lentil, heart of palm, honey, hot sauce, icing, italian seasoning, jam,
        jello, jelly, ketchup, lemon curd, lemon pepper, lentil, maple syrup, marinade, marinara, marshmallow, mayo, mayonnaise,
        mix, molasses, mustard, nut butter, nutella, nutmeg, oil, olive, onion soup mix, panko, paprika, peanut butter,
        pepper flake, peppercorn, pesto, pickle, pickle relish, pie filling, powder, powdered milk, preserve,
        pudding, pumpkin pie spice, pumpkin puree, puree, raisin, ranch, relish, roasted red pepper, rotel, rub, saffron,
        salsa, salt, salt and pepper, sauce, sauerkraut, seasoning, seed, shortening, soup, spice, split pea, sprinkle,
        starch, stevia, stock, stuffing, sugar, sumac, sweetener, syrup, tomato paste, tuna, turmeric, vanilla, vinegar,
        water chestnut, white pepper, worcestershire, yeast""",
    SNACKS: """almond, brownie, candy, cashew, cheeto, chip, chocolate bar, cookie, cracker, dorito, fruit snack,
        granola bar, gum, hazelnut, jelly bean, jerky, macadamia, nut, peanut, pecan, pine nut, pistachio, popcorn,
        potato chip, pretzel, protein bar, pumpkin seed, rice cake, snack, sunflower seed, tortilla chip, trail mix, walnut""",
    DRINKS: """beer, bourbon, brandy, champagne, cider, coffee, coffee bean, coke, cola, drink, espresso, gin, ginger ale,
        hot chocolate, juice, kombucha, lemonade, merlot, prosecco, rum, seltzer, sherry, soda, tea, tea bag, tequila,
        tonic, vodka, water, whiskey, wine""",
    WORLD: """adobo, chili crisp, chutney, chili garlic sauce, chipotle, chipotle pepper, curry paste, curry sauce, enchilada sauce, fish sauce,
        garam masala, gochujang, harissa, hoisin, hoisin sauce, kimchi, mirin, miso, miso paste, nori, oyster sauce,
        ramen, ramen noodle, refried bean, rice noodle, rice paper, sambal, seaweed, sesame oil, soba, soba noodle, soy sauce,
        sriracha, taco shell, tahini, tamari, teriyaki sauce, tortilla, tostada, udon, udon noodle, vermicelli, wasabi, wrapper""",
    MEAT: """anchovy, bacon, beef, bratwurst, brisket, burger, catfish, chicken, chorizo, clam, cod, crab, deli meat, duck,
        fish, halibut, ham, hot dog, lamb, lobster, meat, meatball, mussel, pancetta, pepperoni, pork, prosciutto, rib, ribeye, roast,
        salami, salmon, sausage, scallop, seafood, shrimp, sirloin, steak, tilapia, trout, tuna steak, turkey, veal""",
    FROZEN: """chicken nugget, cool whip, edamame, fish stick, french fry, hash brown, ice, ice cream, phyllo, phyllo dough, pie crust,
        pie shell, pizza, popsicle, puff pastry, sherbet, sorbet, tater tot, veggie burger, waffle, whipped topping""",
    DAIRY: """biscuit dough, brie, butter, buttermilk, cheddar, cheese, cheese curd, cheese stick, cheddar style shred, cinnamon roll,
        coffee creamer, cookie dough, cotija, cottage cheese, cream, cream cheese, creamer, creme fraiche, crescent roll, egg,
        feta, ghee, goat cheese, gouda, gruyere, half and half, kefir, margarine, mascarpone, milk, mozzarella,
        parmesan, pizza dough, provolone, queso fresco, ricotta, shred, sour cream, whipped cream, whipping cream, yogurt""",
}
HERBS = "basil, chive, dill, marjoram, mint, oregano, parsley, rosemary, sage, tarragon, thyme"

FRESH_UNITS = {"sprig", "bunch", "stalk", "head", "ear", "spear"}
FROZEN_WORD = re.compile(r"(?<!or )(?<!if )(?<!not )\bfrozen\b(?! or fresh)")
FRESH_WORD = re.compile(r"\b(fresh|leaf|leaves|chopped|minced|torn|sprigs?)\b")


def singular(word: str) -> str:
    for end, new in (("leaves", "leaf"), ("halves", "half"), ("loaves", "loaf"), ("ies", "y"), ("oes", "o")):
        if word.endswith(end):
            return word[:-len(end)] + new
    if re.search(r"(ch|sh|x|ss)es$", word):
        return word[:-2]
    return word[:-1] if re.search(r"[^su i]s$", word) else word


def words(text: str) -> tuple[str, ...]:
    plain = "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))
    found = re.findall(r"[a-z]+", re.sub(r"['’]", "", plain.replace("&", " and ")))
    return tuple(re.sub("ie$", "y", singular(w)) for w in found)      # so "cookie" and "cookies" agree


PLACES = {words(name): place for place, names in SECTIONS.items() for name in names.split(",")}
PLACES |= {words(name): "herb" for name in HERBS.split(",")}
LONGEST = max(map(len, PLACES))


def find(text: str) -> str | None:
    w = words(text)
    for end in range(len(w), 0, -1):
        for start in range(max(0, end - LONGEST), end):
            if place := PLACES.get(w[start:end]):
                return place
    return None


def section(line: str, key: str, unit: str | None, amount: float | None) -> str:
    """`key`, `unit` and `amount` are what shopping.parse found in the line."""
    line = line.lower()
    place = (find(re.split(r" (?:in|with|from) ", key)[0]) or find(key) or find(line))    # "tuna in olive oil"
    sold_in = unit.split()[-1] if unit else ""
    if FROZEN_WORD.search(re.sub(r"\((?!frozen\)).*?\)", " ", line)):
        return FROZEN
    if place in (PRODUCE, MEAT, "herb", None) and (sold_in in ("can", "jar") or re.search(r"\b(canned|jarred|pickled)\b", key)):
        return PANTRY
    if place in (PRODUCE, "herb") and re.search(r"\b(dried|ground|powdered)\b", key):
        return PANTRY
    if place == "herb":     # "1 tsp oregano" is the dried kind; "oregano" or "¼ cup oregano" is fresh
        spooned = unit == "volume" and amount < 6
        return PANTRY if spooned and not FRESH_WORD.search(line) else PRODUCE
    if place is None and sold_in in FRESH_UNITS:
        return PRODUCE
    return place or OTHER
