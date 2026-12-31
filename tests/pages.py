"""Small made-up pages, shaped like the real sites this has to read."""
import json

# WordPress "WP Recipe Maker" card: structured data, with step sections and grouped ingredients.
CARD = """<html><head><title>Vegan Test Pie - Test Kitchen</title><script type="application/ld+json">%s</script></head>
<body><h1>Vegan Test Pie</h1><p>A long story about pie.</p>
<div class="wprm-recipe-container"><div class="wprm-recipe">
<div class="wprm-recipe-ingredient-group"><h4 class="wprm-recipe-group-name wprm-recipe-ingredient-group-name">For the crust</h4>
<ul><li class="wprm-recipe-ingredient">1 1/2 cups flour</li><li class="wprm-recipe-ingredient">1/2 cup vegan butter</li></ul></div>
<div class="wprm-recipe-ingredient-group"><h4 class="wprm-recipe-group-name wprm-recipe-ingredient-group-name">Filling</h4>
<ul><li class="wprm-recipe-ingredient">1 can pumpkin puree</li></ul></div>
<div class="wprm-recipe-notes"><span style="display: block;"><b>Storage:</b> Keeps 3 days.</span><div class="wprm-spacer"></div>
<span>Freezes <a href="/f">well</a> .</span></div>
</div></div></body></html>""" % json.dumps({
    "@context": "https://schema.org", "@type": "Recipe", "name": "Vegan Test Pie", "recipeYield": ["8", "8 (makes a 9\" pie)"],
    "image": ["https://img.test/pie.jpg"], "prepTime": "PT20M", "cookTime": "PT1H", "totalTime": "PT1H20M",
    "recipeCategory": "Dessert", "keywords": "thanksgiving, pumpkin pie, Italian", "recipeCuisine": ["American", "Italian-Inspired"],
    "recipeIngredient": ["1 1/2 cups flour", "1/2 cup vegan butter", "1 can pumpkin puree"],
    "recipeInstructions": [
        {"@type": "HowToSection", "name": "Crust", "itemListElement": [
            {"@type": "HowToStep", "name": "Mix the flour and...", "text": "Mix the flour and butter &amp; chill."}]},
        {"@type": "HowToSection", "name": "Filling", "itemListElement": [
            {"@type": "HowToStep", "text": "Stir the pumpkin.Pour it in."}, {"@type": "HowToStep", "text": "Bake."}]}]})

# No structured data at all, only headings.
PLAIN = """<html><head><title>Stew — Plain Eats</title><meta property="og:site_name" content="Plain Eats">
<meta property="og:image" content="/stew.jpg"></head><body><nav><a href="/">Ingredients</a></nav>
<h1>Hearty Vegan "Beef" Stew</h1><p>We love it.</p>
<h3>INGREDIENTS:</h3><ul><li><p>1 red onion, diced</p></li><li><p>2 <b>cups</b> carrots</p></li><li><p>Salt</p></li></ul>
<h3>INSTRUCTIONS:</h3><ol><li><p>Chop everything.</p></li><li><p>Simmer for 1 hour.</p></li></ol>
<p>If you like this recipe, try these:</p><p>Other Stew</p><footer>Contact</footer></body></html>"""

TEXT = """Grandma's Oatmeal Cookies
Serves: 24
Prep time: 15 minutes
Cook time: 1 hour 10 min
Source: Grandma

Ingredients
- 1 cup butter
• 1.5 cups oats
2 eggs

For the glaze:
1 cup powdered sugar

Directions:
1. Cream the butter.
2) Add the rest.
Step 3: Bake 10 minutes.

Notes
Freezes well.
"""
