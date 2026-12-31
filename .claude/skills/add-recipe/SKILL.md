---
name: add-recipe
description: Save a recipe to the recipe box from a photo, screenshot, PDF or pasted text. Use when the user shares a picture of a recipe (a cookbook page, a handwritten card) or asks to add, save or submit a recipe.
---

# Add a recipe

1. **Transcribe** what's there. Copy quantities, units and wording exactly; don't convert, round, reorder or
   improve. If something is unreadable or cut off, write `[unclear]` in its place. Never fill a gap with a guess:
   a wrong quantity ruins the dish.

2. **Write a JSON file** in a temporary folder:

   ```json
   {
     "title": "Grandma's Oatmeal Cookies",
     "ingredients": ["1 cup butter, softened", "2 eggs", "For the glaze:", "1 cup powdered sugar"],
     "instructions": ["Cream the butter and sugar.", "Bake at 350°F for 10 minutes."],
     "notes": "Freezes well.",
     "servings": "24 cookies",
     "prep_minutes": 15, "cook_minutes": 10, "total_minutes": 25,
     "source_name": "Joy of Cooking, p. 412",
     "tags": ["dessert", "cookie", "baking", "vegetarian"]
   }
   ```

   - One ingredient or step per line, without bullets or numbers. A line ending in `:` is a section heading.
   - Leave out anything the source doesn't give. Set `source_url` only if the user gave a link.
   - Choose tags from `VOCABULARY` in `app/tags.py`. Use a diet tag (vegan, dairy-free, gluten-free) only when
     the recipe says so or every ingredient clearly fits. Leave `tags` out to use the app's suggestions.

3. **Show the user** the whole recipe with its tags, and point out every `[unclear]`. Wait for their OK.

4. **Save it:** `python3 scripts/add_recipe.py FILE`. Give the user the link it prints. It saves to the address in
   `deploy.env`, or to the copy on this Mac if none is set.

If it can't reach a copy on this Mac, start it with the command in `README.md`. Never run `gcloud`.
