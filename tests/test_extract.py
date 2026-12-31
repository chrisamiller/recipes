import json

import httpx
import pytest

from app import extract
from tests import pages


def test_structured_page():
    r = extract.from_html(pages.CARD, "https://www.kitchen.test/pie/")
    assert r["title"] == "Vegan Test Pie"
    assert r["ingredients"] == ["For the crust:", "1 1/2 cups flour", "1/2 cup vegan butter", "Filling:",
                                "1 can pumpkin puree"]
    assert r["instructions"] == ["Crust:", "Mix the flour and butter & chill.", "Filling:", "Stir the pumpkin. Pour it in.", "Bake."]
    assert (r["prep_minutes"], r["cook_minutes"], r["total_minutes"]) == (20, 60, 80)
    assert r["servings"] == '8 (makes a 9" pie)'
    assert r["notes"] == "Storage: Keeps 3 days.\nFreezes well."
    assert "italian" not in r["tags"]
    assert r["image_url"] == "https://img.test/pie.jpg"
    assert r["source_url"] == "https://www.kitchen.test/pie/"
    assert r["source_name"] == "kitchen.test"
    assert {"dessert", "pie", "vegan", "dairy-free", "thanksgiving"} <= set(r["tags"])


def test_page_with_only_headings():
    r = extract.from_html(pages.PLAIN, "https://plain.test/stew")
    assert r["title"] == 'Hearty Vegan "Beef" Stew'
    assert r["ingredients"] == ["1 red onion, diced", "2 cups carrots", "Salt"]
    assert r["instructions"] == ["Chop everything.", "Simmer for 1 hour."]
    assert r["image_url"] == "https://plain.test/stew.jpg"
    assert r["source_name"] == "Plain Eats"
    assert "vegan" in r["tags"] and "beef" not in r["tags"]


def test_pasted_text():
    r = extract.from_text(pages.TEXT)
    assert r["title"] == "Grandma's Oatmeal Cookies"
    assert r["ingredients"] == ["1 cup butter", "1.5 cups oats", "2 eggs", "For the glaze:", "1 cup powdered sugar"]
    assert r["instructions"] == ["Cream the butter.", "Add the rest.", "Bake 10 minutes."]
    assert r["notes"] == "Freezes well."
    assert (r["servings"], r["prep_minutes"], r["cook_minutes"], r["total_minutes"]) == ("24", 15, 70, 85)
    assert r["source_name"] == "Grandma"
    assert "cookie" in r["tags"]


def test_markdown_text():
    r = extract.from_text("# Quick Salad\n\n**Serves 4**\n\n## Ingredients\n\n* 1 head lettuce\n\n## Instructions\n\n1. Toss.\n")
    assert (r["title"], r["ingredients"], r["instructions"]) == ("Quick Salad", ["1 head lettuce"], ["Toss."])
    assert r["servings"] == "4"


def test_page_that_is_not_a_recipe():
    r = extract.from_html("<html><body><h1>About us</h1><p>Hello.</p></body></html>", "https://x.test/")
    assert r["title"] == "About us" and r["ingredients"] == r["instructions"] == []
    empty = extract.from_text("...")
    assert empty["ingredients"] == []


def test_only_repeated_teasers_are_dropped():
    assert extract._drop_teasers(["Heat the...", "Heat the oil.", "Wait...", "Serve.", "Serve."]) == \
        ["Heat the oil.", "Wait...", "Serve."]


@pytest.mark.parametrize("url", ["http://localhost:8000/", "http://127.0.0.1/", "http://169.254.169.254/latest",
                                 "http://10.0.0.1/", "http://[::1]/", "file:///etc/passwd", "ftp://x.test/", "nonsense",
                                 "http://[bad/", "http://a..b/", "http://x:99999/"])
def test_private_and_bad_addresses_are_refused(url):
    with pytest.raises(extract.ImportProblem) as e:
        extract.fetch(url)
    assert e.value.code == "bad_url"


@pytest.fixture
def web(monkeypatch):
    """Answers every download from a dict of {url: response}, with no network."""
    answers = {}
    real = httpx.Client
    monkeypatch.setattr(extract.httpx, "Client", lambda **kw: real(
        transport=httpx.MockTransport(lambda request: answers[str(request.url)]), **kw))
    monkeypatch.setattr(extract.socket, "getaddrinfo",
                        lambda host, *a, **k: [(0, 0, 0, "", ("10.0.0.5" if host == "inside.test" else "93.184.216.34", 0))])
    return answers


def test_fetch_follows_redirects_but_not_inside(web):
    web["https://a.test/"] = httpx.Response(301, headers={"location": "/b"})
    web["https://a.test/b"] = httpx.Response(200, html="<p>café</p>")
    assert extract.fetch("https://a.test/") == ("<p>café</p>", "https://a.test/b")
    web["https://a.test/b"] = httpx.Response(302, headers={"location": "http://inside.test/"})
    with pytest.raises(extract.ImportProblem, match="public"):
        extract.fetch("https://a.test/")


def test_fetch_problems(web, monkeypatch):
    for status, code in [(403, "blocked"), (429, "blocked"), (404, "not_found"), (500, "not_found")]:
        web["https://a.test/"] = httpx.Response(status)
        with pytest.raises(extract.ImportProblem) as e:
            extract.fetch("https://a.test/")
        assert e.value.code == code
    monkeypatch.setattr(extract, "MAX_BYTES", 10)
    web["https://a.test/"] = httpx.Response(200, text="x" * 50)
    with pytest.raises(extract.ImportProblem, match="too big"):
        extract.fetch("https://a.test/")


def test_prices_and_step_titles():
    data = {"@context": "https://schema.org", "@type": "Recipe", "name": "Chicken Salad",
            "recipeIngredient": ["1/4 cup soy sauce ($0.40)", "1 Tbsp water $0.00 ($0.00)", "1 onion (about 1 cup)"],
            "recipeInstructions": [
                {"@type": "HowToStep", "name": "Shred", "text": "Remove the meat."},
                {"@type": "HowToStep", "name": "Gather", "text": "Gather the grapes."},
                {"@type": "HowToStep", "name": "Toss it all.", "text": "Toss it all."}]}
    r = extract.from_html(f'<script type="application/ld+json">{json.dumps(data)}</script>', "https://a.test/x")
    assert r["ingredients"] == ["1/4 cup soy sauce", "1 Tbsp water", "1 onion (about 1 cup)"]
    assert r["instructions"] == ["Shred: Remove the meat.", "Gather the grapes.", "Toss it all."]


def test_page_without_a_photo():
    page = pages.PLAIN.replace('content="/stew.jpg"', 'content=""')
    assert extract.from_html(page, "https://plain.test/stew")["image_url"] == ""
