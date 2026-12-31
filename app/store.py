"""Persistence: three collections of small keyed documents: recipes, grocery (the list), and sections (foods
you've moved to another section of the store).

`LocalStore` keeps everything in data/db.json. `FirestoreStore` is used on Cloud Run.
`open_store()` picks one from RECIPES_STORE ("local", the default, or "firestore").
A backup of either store is the same JSON as data/db.json, so it can be restored into both.
"""
import copy
import json
import os
import threading
import time
from pathlib import Path

COLLECTIONS = ("recipes", "grocery", "sections")
DATA_DIR = Path(os.environ.get("RECIPES_DATA_DIR", Path(__file__).parent.parent / "data"))


def open_store():
    if os.environ.get("RECIPES_STORE", "local") == "firestore":
        from google.cloud import firestore
        return FirestoreStore(firestore.Client(
            project=os.environ.get("RECIPES_FIRESTORE_PROJECT") or None,
            database=os.environ.get("RECIPES_FIRESTORE_DATABASE", "(default)")))
    return LocalStore(DATA_DIR)


def check_dump(dump) -> dict:
    """A valid backup, with only the collections we know about."""
    if not isinstance(dump, dict) or not isinstance(dump.get("recipes"), dict):
        raise ValueError("this doesn't look like a recipes backup")
    return {c: dump.get(c) or {} for c in COLLECTIONS}


class LocalStore:
    def __init__(self, data_dir: Path):
        self.path = Path(data_dir) / "db.json"
        self._lock = threading.RLock()

    def _load(self) -> dict:
        if self.path.exists():
            return check_dump(json.loads(self.path.read_text()))
        return {c: {} for c in COLLECTIONS}

    def _save(self, db: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(db, indent=1, ensure_ascii=False))
        os.replace(tmp, self.path)

    def all(self, coll: str) -> dict[str, dict]:
        with self._lock:
            return self._load()[coll]

    def get(self, coll: str, id: str) -> dict | None:
        return self.all(coll).get(id)

    def put(self, coll: str, docs: list[dict]) -> None:
        with self._lock:
            db = self._load()
            db[coll].update({d["id"]: d for d in docs})
            self._save(db)

    def delete(self, coll: str, ids: list[str]) -> None:
        with self._lock:
            db = self._load()
            for i in ids:
                db[coll].pop(i, None)
            self._save(db)

    def dump(self) -> dict:
        with self._lock:
            return self._load()


class FirestoreStore:
    """Reads go through a cache so that browsing costs almost no Firestore reads. Writes update both.

    That is safe because the service runs as a single instance (--max-instances 1). CACHE_SECONDS
    limits how long changes made elsewhere (the command-line tools, a console edit) take to appear.
    """
    CACHE_SECONDS = 300
    BATCH = 400   # Firestore allows 500 writes in one batch

    def __init__(self, client):
        self.client = client
        self._cache: dict[str, tuple[float, dict]] = {}
        self._lock = threading.RLock()

    def _docs(self, coll: str) -> dict[str, dict]:
        when, docs = self._cache.get(coll, (0.0, {}))
        if not when or time.monotonic() - when > self.CACHE_SECONDS:
            docs = {d.id: d.to_dict() for d in self.client.collection(coll).stream()}
            self._cache[coll] = (time.monotonic(), docs)
        return docs

    def all(self, coll: str) -> dict[str, dict]:
        with self._lock:
            return copy.deepcopy(self._docs(coll))

    def get(self, coll: str, id: str) -> dict | None:
        with self._lock:
            return copy.deepcopy(self._docs(coll).get(id))

    def _write(self, coll: str, ids: list[str], action) -> None:
        for start in range(0, len(ids), self.BATCH):
            batch = self.client.batch()
            for i in ids[start:start + self.BATCH]:
                action(batch, self.client.collection(coll).document(i), i)
            batch.commit()

    def put(self, coll: str, docs: list[dict]) -> None:
        with self._lock:
            cached, new = self._docs(coll), {d["id"]: copy.deepcopy(d) for d in docs}
            self._write(coll, list(new), lambda batch, ref, i: batch.set(ref, new[i]))
            cached.update(new)

    def delete(self, coll: str, ids: list[str]) -> None:
        with self._lock:
            cached = self._docs(coll)
            self._write(coll, ids, lambda batch, ref, i: batch.delete(ref))
            for i in ids:
                cached.pop(i, None)

    def dump(self) -> dict:
        return {c: self.all(c) for c in COLLECTIONS}
