# Recipes

A private recipe box. Save a recipe from a web page, check it, tag it, find it again, cook from it in large type,
and send its ingredients to a grocery list.

## Run it on this Mac

```bash
python3.15 -m venv .venv && .venv/bin/pip install --prefer-binary -r requirements-dev.txt   # once
RECIPES_AUTH=off .venv/bin/uvicorn app.main:app --port 8822 --reload
```

Open http://localhost:8822. Recipes are kept in `data/db.json`. Tests: `.venv/bin/python -m pytest -q`

To put it on Google Cloud, see [docs/deploy-gcp.md](docs/deploy-gcp.md).

## Adding recipes

- **From a link:** Add → paste the address → check the recipe and tags → Save.
- **From a site that blocks imports:** use the "Save recipe" bookmark, which reads the page already open in your
  browser. The Add page has the setup steps.
- **From text:** paste it on the Add page. It needs "Ingredients" and "Instructions" headings.
- **From a photo:** open Claude Code in this folder, attach the photo, and ask it to add the recipe
  (`.claude/skills/add-recipe`). It shows you what it read before saving. In the Claude phone app, ask for the
  recipe as text with "Ingredients" and "Instructions" headings, then paste that on the Add page.
- **By hand:** Add → Type it in.

## Grocery list

The same food from different recipes is combined, and the list is sorted by section of the store. If something is in
the wrong section, tap **Move** beside it and pick the right one. The choice is remembered for that food in every
recipe, and it's included in backups. To undo it, move the food back.

## Where things are

| | |
|---|---|
| `app/extract.py` | Reads a recipe out of a web page or pasted text |
| `app/shopping.py` | Combines the same food on the grocery list, and the weights that turn cups into stalks |
| `app/sections.py` | Which section of the store each food is in, and the order of the sections |
| `app/tags.py` | The list of tags, and the rules that suggest them |
| `app/main.py` | Pages and the JSON API |
| `app/store.py` | Saving: a local file, or Firestore |
| `app/auth.py` | The household password |
| `app/cli.py` | Bulk import, backup, restore: `python -m app.cli` |
| `static/` | The pages: plain HTML, CSS and JavaScript, with no build step |
