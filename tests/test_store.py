"""The same behavior from both stores. Firestore is a small stand-in here, not Google's emulator."""
import pytest

from app import store


class FakeFirestore:
    def __init__(self):
        self.data, self.reads, self.batches = {}, 0, []

    def collection(self, name):
        return FakeCollection(self, name)

    def batch(self):
        return FakeBatch(self)


class FakeCollection:
    def __init__(self, client, name):
        self.client, self.docs = client, client.data.setdefault(name, {})

    def document(self, id):
        return (self.docs, id)

    def stream(self):
        self.client.reads += len(self.docs)
        return [type("Doc", (), {"id": k, "to_dict": lambda self, v=v: dict(v)})() for k, v in self.docs.items()]


class FakeBatch:
    def __init__(self, client):
        self.client, self.writes = client, []

    def set(self, ref, value):
        self.writes.append(lambda: ref[0].__setitem__(ref[1], value))

    def delete(self, ref):
        self.writes.append(lambda: ref[0].pop(ref[1], None))

    def commit(self):
        assert len(self.writes) <= 500
        self.client.batches.append(len(self.writes))
        for write in self.writes:
            write()


@pytest.fixture(params=["local", "firestore"])
def db(request, tmp_path):
    return store.LocalStore(tmp_path) if request.param == "local" else store.FirestoreStore(FakeFirestore())


def test_round_trip(db):
    assert db.all("recipes") == {} and db.get("recipes", "a") is None
    db.put("recipes", [{"id": "a", "tags": ["x"]}, {"id": "b", "tags": []}])
    db.get("recipes", "a")["tags"].append("changed in memory only")
    assert db.get("recipes", "a") == {"id": "a", "tags": ["x"]}
    db.delete("recipes", ["b", "never existed"])
    assert db.dump() == {"recipes": {"a": {"id": "a", "tags": ["x"]}}, "grocery": {}, "sections": {}}


def test_firestore_reads_are_cached_and_writes_batched(monkeypatch):
    client = FakeFirestore()
    db = store.FirestoreStore(client)
    db.put("recipes", [{"id": str(n)} for n in range(900)])
    assert client.batches == [400, 400, 100] and len(client.data["recipes"]) == 900
    for _ in range(5):
        assert len(db.all("recipes")) == 900
    assert client.reads == 0
    client.data["recipes"]["elsewhere"] = {"id": "elsewhere"}
    monkeypatch.setattr(store.time, "monotonic", lambda now=store.time.monotonic(): now + 301)
    assert db.get("recipes", "elsewhere")


def test_files_that_are_not_ours_are_refused(tmp_path):
    (tmp_path / "db.json").write_text("[]")
    with pytest.raises(ValueError):
        store.LocalStore(tmp_path).all("recipes")
