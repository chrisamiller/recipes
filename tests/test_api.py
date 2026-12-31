import json

import pytest

from app import auth, cli, extract, main
from tests import pages

PIE = {"title": "Test Pie", "ingredients": ["Crust:", "1 cup flour", "  "], "instructions": ["Bake."],
       "tags": ["Vegan", "pie", "aunt  sue"], "source_url": "https://www.kitchen.test/pie/"}


def add(client, **changes):
    r = client.post("/api/recipes", json={**PIE, **changes})
    assert r.status_code == 201, r.text
    return r.json()


def test_recipe_life_cycle(client):
    saved = add(client)
    assert saved["id"] == "test-pie"
    assert saved["ingredients"] == ["Crust:", "1 cup flour"]
    assert saved["tags"] == ["pie", "vegan", "aunt sue"]
    assert add(client)["id"] == "test-pie-2"
    assert add(client, title="日本")["id"] == "recipe"

    changed = client.put("/api/recipes/test-pie", json={**PIE, "title": "Better Pie"}).json()
    assert (changed["id"], changed["title"], changed["added"]) == ("test-pie", "Better Pie", saved["added"])
    assert client.get("/api/recipes/test-pie").json() == changed
    assert [r["title"] for r in client.get("/api/recipes").json()] == ["Better Pie", "Test Pie", "日本"]
    assert client.get("/api/tags").json()["Yours"] == ["aunt sue"]

    assert client.delete("/api/recipes/test-pie").status_code == 200
    for method in ("GET", "DELETE"):
        assert client.request(method, "/api/recipes/test-pie").status_code == 404


@pytest.mark.parametrize("bad", [{"title": " "}, {"source_url": "javascript:alert(1)"}, {"image_url": "data:x"},
                                 {"prep_minutes": -1}])
def test_bad_recipes_are_refused(client, bad):
    assert client.post("/api/recipes", json={**PIE, **bad}).status_code == 422


def test_import_makes_a_draft_and_saves_nothing(client, monkeypatch):
    r = client.post("/api/import", json={"url": "https://kitchen.test/pie", "html": pages.CARD}).json()
    assert r["recipe"]["title"] == "Vegan Test Pie" and r["missing"] == [] and r["duplicate"] is None
    assert client.get("/api/recipes").json() == []
    assert client.post("/api/recipes", json=r["recipe"]).status_code == 201   # a draft saves as it is

    # The saved copy is recognized despite the www and the slash.
    monkeypatch.setattr(extract, "fetch", lambda url: (pages.PLAIN, url))
    r = client.post("/api/import", json={"url": "www.kitchen.test/pie/"}).json()
    assert r["duplicate"] == {"id": "vegan-test-pie", "title": "Vegan Test Pie"}

    r = client.post("/api/import", json={"url": "http://[bad/", "html": pages.PLAIN})
    assert r.status_code == 200 and r.json()["recipe"]["source_url"] == ""
    r = client.post("/api/import", json={"text": "Just a title"}).json()
    assert r["missing"] == ["ingredients", "instructions"] and r["duplicate"] is None


def test_blocked_import_says_so(client, monkeypatch):
    def blocked(url):
        raise extract.ImportProblem("blocked", "No robots.")
    monkeypatch.setattr(extract, "fetch", blocked)
    r = client.post("/api/import", json={"url": "https://x.test"})
    assert r.status_code == 422 and r.json()["detail"] == {"code": "blocked", "message": "No robots."}


def test_grocery_list(client):
    def items(): return [i for row in client.get("/api/grocery").json() for i in row["items"]]
    def check(*ids): return client.patch("/api/grocery", json={"ids": ids, "checked": True}).status_code
    pie = [{"text": t, "recipe_id": "pie", "recipe_title": "Pie"} for t in ("Crust:", "1 cup flour", "1 egg")]
    assert client.post("/api/grocery", json={"items": pie}).json() == {"added": 2}
    assert client.post("/api/grocery", json={"items": pie}).json() == {"added": 0}   # a double tap
    client.post("/api/grocery", json={"items": [{"text": "milk"}]})
    assert [i["text"] for i in items()] == ["1 cup flour", "1 egg", "milk"]

    assert check(items()[0]["id"]) == 200
    assert client.delete("/api/grocery").json() == {"removed": 1}
    assert [i["text"] for i in items()] == ["1 egg", "milk"]
    assert check("gone") == 404
    assert client.delete("/api/grocery?only_checked=false").json() == {"removed": 2}


def test_grocery_list_combines_recipes(client):
    def rows(): return client.get("/api/grocery").json()
    def add(text, recipe): client.post("/api/grocery", json={"items": [{"text": text, "recipe_id": recipe}]})
    add("1 cup celery, diced", "salad")
    add("1 celery stalk, diced (optional)", "pie")
    [row] = rows()
    assert (row["name"], row["amount"], row["checked"]) == ("Celery", "about 3½ stalks", False)
    assert row["section"] == "Fresh Produce"
    assert [i["recipe_id"] for i in row["items"]] == ["salad", "pie"]

    # one tap checks both, even if another phone already removed one, and later celery is a new row
    ids = [i["id"] for i in row["items"]]
    assert client.patch("/api/grocery", json={"ids": [*ids, "gone"], "checked": True}).status_code == 200
    add("2 stalks celery", "stew")
    assert [(r["checked"], len(r["items"])) for r in rows()] == [(True, 2), (False, 1)]
    assert client.delete("/api/grocery").json() == {"removed": 2}


def test_move_to_another_section(client):
    def places(): return {r["name"]: r["section"] for r in client.get("/api/grocery").json()}
    def move(text, section): return client.put("/api/sections", json={"text": text, "section": section}).status_code
    def add(*lines): client.post("/api/grocery", json={"items": [{"text": t} for t in lines]})
    assert client.get("/api/sections").json()[0] == "Bakery"
    add("2 Tbsp mystery/food", "1 can corn", "2 ears corn")
    assert places() == {"2 ears corn": "Fresh Produce", "1 can corn": "Canned Goods & Baking",
                        "2 Tbsp mystery/food": "Everything Else"}

    assert move("2 Tbsp mystery/food", "Snacks") == 200
    assert move("1 can corn", "International / Specialty") == 200
    assert places() == {"2 ears corn": "Fresh Produce", "2 Tbsp mystery/food": "Snacks",
                        "1 can corn": "International / Specialty"}

    # remembered after the list is cleared, whatever the amount, and kept in backups
    client.delete("/api/grocery?only_checked=false")
    add("3 cups mystery/food, chopped")
    assert places() == {"3 cups mystery/food, chopped": "Snacks"}
    assert len(client.get("/api/backup").json()["sections"]) == 2

    # moving it again replaces the choice, and moving it back forgets it
    assert move("mystery/food", "Dairy") == 200
    assert places() == {"3 cups mystery/food, chopped": "Dairy"}
    assert move("mystery/food", "Everything Else") == 200
    assert places() == {"3 cups mystery/food, chopped": "Everything Else"}
    assert len(client.get("/api/backup").json()["sections"]) == 1
    assert move("milk", "Garden Center") == 422


def test_sign_in(locked):
    assert locked.get("/api/recipes").status_code == 401
    r = locked.get("/r/pie?x=1")
    assert r.status_code == 303 and r.headers["location"] == "/login?next=%2Fr%2Fpie%3Fx%3D1"
    assert locked.get("/login").status_code == 200
    assert locked.get("/static/app.css").status_code == 200

    assert locked.post("/api/login", json={"password": "wrong"}).status_code == 401
    r = locked.post("/api/login", json={"password": "open sesame"})
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "secure" in cookie and "samesite=lax" in cookie
    assert locked.get("/api/recipes").status_code == 200
    locked.post("/api/logout")
    assert locked.get("/api/recipes").status_code == 401


def test_forged_and_old_cookies(locked, monkeypatch):
    good = auth.make_cookie()
    assert auth.valid_cookie(good)
    issued, sig = good.split(".")
    for bad in ["", "x", f"{int(issued) + 1}.{sig}", f"{issued}.{'0' * 64}", f"{issued}.é", f"²{issued}.{sig}"]:
        assert not auth.valid_cookie(bad)
    monkeypatch.setenv("RECIPES_PASSWORD", "new password")
    assert not auth.valid_cookie(good)


def test_no_password_set_means_no_entry(locked, monkeypatch):
    monkeypatch.delenv("RECIPES_PASSWORD")
    monkeypatch.delenv("RECIPES_API_TOKEN")
    assert locked.post("/api/login", json={"password": ""}).status_code == 401
    assert locked.get("/api/recipes", headers={"Authorization": "Bearer "}).status_code == 401


def test_api_token_opens_only_the_api(locked):
    key = {"Authorization": "Bearer tok-123"}
    assert locked.post("/api/recipes", json=PIE, headers=key).status_code == 201
    assert locked.get("/", headers=key).status_code == 303
    assert locked.get("/api/recipes", headers={"Authorization": "Bearer nope"}).status_code == 401


def test_guessing_is_limited_by_the_address_google_adds(locked):
    def guess(password, forwarded):
        return locked.post("/api/login", json={"password": password}, headers={"X-Forwarded-For": forwarded}).status_code
    assert [guess("x", f"{n}.{n}.{n}.{n}, 5.5.5.5") for n in range(10)] == [401] * 10
    assert guess("open sesame", "9.9.9.9, 5.5.5.5") == 429
    assert guess("open sesame", "6.6.6.6") == 200


def test_pages_load_and_send_security_headers(client):
    for path in ("/", "/add", "/r/x", "/edit/x", "/grocery", "/manifest.webmanifest", "/favicon.ico"):
        r = client.get(path)
        assert r.status_code == 200, path
        assert "default-src 'self'" in r.headers["content-security-policy"]


def test_backup_and_restore(client, tmp_path, monkeypatch):
    add(client)
    file = tmp_path / "backup.json"
    file.write_bytes(client.get("/api/backup").content)
    client.delete("/api/recipes/test-pie")
    monkeypatch.setattr("builtins.input", lambda _: "no")
    assert cli.restore(str(file)) == 1 and client.get("/api/recipes").json() == []
    monkeypatch.setattr("builtins.input", lambda _: "restore")
    assert cli.restore(str(file)) == 0
    assert client.get("/api/recipes/test-pie").json()["title"] == "Test Pie"
    file.write_text(json.dumps({"something": "else"}))
    with pytest.raises(ValueError):
        cli.restore(str(file))


def test_command_line_import(client, monkeypatch, capsys):
    monkeypatch.setattr(extract, "fetch", lambda url: ("<p>nothing</p>" if "bad" in url else pages.CARD, url))
    assert cli.import_urls(["https://k.test/pie", "https://k.test/pie/", "https://k.test/bad"]) == 1
    out = capsys.readouterr().out
    assert "saved    Vegan Test Pie" in out and "have it  Vegan Test Pie" in out and "couldn't find the ingredients" in out
