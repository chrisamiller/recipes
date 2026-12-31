"""Command-line tools. They use data/db.json, or Firestore with RECIPES_STORE=firestore.

  python -m app.cli import-url URL...      save recipes straight from web pages
  python -m app.cli backup [FILE]          everything as one JSON file
  python -m app.cli restore FILE           add everything in a backup to the store
"""
import json
import sys
import time

from . import main, store


def import_urls(urls: list[str]) -> int:
    failed = 0
    for url in urls:
        try:
            result = main.import_recipe(main.Import(url=url))
        except main.HTTPException as e:
            print(f"FAILED   {url}\n         {e.detail['message']}")
            failed += 1
            continue
        if result["duplicate"]:
            print(f"have it  {result['duplicate']['title']}")
        elif result["missing"]:
            print(f"FAILED   {url}\n         couldn't find the {' or '.join(result['missing'])}")
            failed += 1
        else:
            saved = main.add_recipe(main.Recipe(**result["recipe"]))
            print(f"saved    {saved['title']}  [{', '.join(saved['tags'])}]")
    return 1 if failed else 0


def backup(path: str) -> int:
    dump = main.db.dump()
    with open(path, "w") as f:
        json.dump(dump, f, indent=1, ensure_ascii=False)
    print(f"{len(dump['recipes'])} recipes and {len(dump['grocery'])} grocery items saved to {path}")
    return 0


def restore(path: str) -> int:
    with open(path) as f:
        dump = store.check_dump(json.load(f))
    now = main.db.dump()
    replaced = len(set(dump["recipes"]) & set(now["recipes"]))
    print(f"The backup has {len(dump['recipes'])} recipes; the store has {len(now['recipes'])}. "
          f"{replaced} will be replaced by the backup's copy. Nothing is deleted.")
    if input("Type restore to go ahead: ").strip() != "restore":
        print("Stopped. Nothing changed.")
        return 1
    for coll, docs in dump.items():
        if docs:
            main.db.put(coll, list(docs.values()))
    print("Restored.")
    return 0


if __name__ == "__main__":
    match sys.argv[1:]:
        case ["import-url", *urls] if urls:
            sys.exit(import_urls(urls))
        case ["backup", *rest] if len(rest) < 2:
            sys.exit(backup(rest[0] if rest else f"recipes-backup-{time.strftime('%Y-%m-%d-%H%M')}.json"))
        case ["restore", path]:
            sys.exit(restore(path))
        case _:
            sys.exit(__doc__)
