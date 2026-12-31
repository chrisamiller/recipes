#!/usr/bin/env python3
"""Save a recipe from a JSON file through the recipe box's API, and print its link.

  python3 scripts/add_recipe.py recipe.json

Goes to RECIPES_URL with RECIPES_API_TOKEN (from the environment or deploy.env), or to the copy running on
this Mac if there is no RECIPES_URL. The fields are title, ingredients, instructions, notes, servings,
prep_minutes, cook_minutes, total_minutes, source_url, source_name, image_url and tags. Only the title is
required. Without tags, the app's suggestions are used.
"""
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

FIELDS = {"title", "ingredients", "instructions", "notes", "servings", "prep_minutes", "cook_minutes",
          "total_minutes", "source_url", "source_name", "image_url", "tags"}


def setting(name: str) -> str:
    if name in os.environ:
        return os.environ[name]
    file = Path(__file__).parent.parent / "deploy.env"
    for line in file.read_text().splitlines() if file.exists() else []:
        key, _, value = line.partition("=")
        if key.strip() == name:
            return value.strip().strip("'\"")
    return ""


BASE = (setting("RECIPES_URL") or "http://127.0.0.1:8822").rstrip("/")


def post(path: str, body: dict):
    request = urllib.request.Request(BASE + path, json.dumps(body).encode(), {
        "Content-Type": "application/json", "Authorization": f"Bearer {setting('RECIPES_API_TOKEN')}"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)
    except urllib.error.HTTPError as e:
        sys.exit(f"The recipe box said no ({e.code}): {e.read().decode()}")
    except urllib.error.URLError as e:
        sys.exit(f"Can't reach the recipe box at {BASE}: {e.reason}")


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    recipe = json.loads(Path(sys.argv[1]).read_text())
    if unknown := set(recipe) - FIELDS:
        sys.exit(f"Unknown fields: {', '.join(sorted(unknown))}")
    if "tags" not in recipe:
        recipe["tags"] = post("/api/suggest-tags", {k: recipe[k] for k in ("title", "ingredients") if k in recipe})
    saved = post("/api/recipes", recipe)
    print(f"Saved {saved['title']} [{', '.join(saved['tags'])}]\n{BASE}/r/{saved['id']}")


if __name__ == "__main__":
    main()
