"""Turn a web page, or pasted text, into a draft recipe.

Most recipe sites embed schema.org/Recipe data for search engines, and `recipe-scrapers` reads it. For
pages without it, and for pasted text, we look for "Ingredients" and "Instructions" headings instead.

In `ingredients` and `instructions`, a line ending in a colon ("For the crust:") is a section heading.
"""
import html as htmllib
import ipaddress
import re
import socket
from urllib.parse import SplitResult, urljoin, urlsplit

import httpx
from bs4 import BeautifulSoup, Tag
from recipe_scrapers import scrape_html

from . import tags

USER_AGENT = "Mozilla/5.0 (compatible; RecipeBox/1.0; personal recipe bookmarks)"
MAX_BYTES = 6_000_000


class ImportProblem(Exception):
    """Something the user can act on. `code` tells the page which help to show."""
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code, self.message = code, message


def split(url: str) -> SplitResult:
    """urlsplit, but a malformed address gives empty parts instead of an error."""
    try:
        return urlsplit(url)
    except ValueError:
        return SplitResult("", "", "", "", "")


# --- fetching ---

def _check_public(url: str) -> None:
    """Only fetch public web pages, never this server's own network."""
    parts = split(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ImportProblem("bad_url", "That doesn't look like a web address. It should start with https://")
    try:
        found = socket.getaddrinfo(parts.hostname, parts.port or 443, type=socket.SOCK_STREAM)
    except (OSError, UnicodeError, ValueError):
        raise ImportProblem("bad_url", f"Couldn't find the site {parts.hostname}. Check the address.")
    if not all(ipaddress.ip_address(f[4][0].split("%")[0]).is_global for f in found):
        raise ImportProblem("bad_url", "That address isn't a public website.")


def fetch(url: str) -> tuple[str, str]:
    """Download a page. Returns (html, final url)."""
    try:
        with httpx.Client(timeout=15, headers={"User-Agent": USER_AGENT, "Accept": "text/html,*/*;q=0.5"}) as client:
            for _ in range(6):
                _check_public(url)
                with client.stream("GET", url) as r:
                    if r.is_redirect:
                        url = urljoin(url, r.headers["location"])
                        continue
                    if r.status_code in (401, 403, 429, 503):
                        raise ImportProblem("blocked", f"{split(url).hostname} blocks automated downloads.")
                    if r.status_code >= 400:
                        raise ImportProblem("not_found", f"The site answered with an error ({r.status_code}).")
                    body = b""
                    for chunk in r.iter_bytes():
                        body += chunk
                        if len(body) > MAX_BYTES:
                            raise ImportProblem("not_found", "That page is too big to be a recipe.")
                    return body.decode(r.encoding or "utf-8", "replace"), url
    except (httpx.HTTPError, httpx.InvalidURL):
        raise ImportProblem("not_found", "Couldn't load that page. Try again, or paste the recipe text instead.")
    raise ImportProblem("not_found", "That page redirects too many times.")


# --- shared cleanup ---

def clean(text) -> str:
    text = re.sub(r"\s+", " ", htmllib.unescape(str(text or ""))).strip()
    text = re.sub(r"([a-z)])\.(?=[A-Z][a-z])", r"\1. ", text)      # "in pieces.Drizzle in the milk"
    return re.sub(r"\s+([,;]|\.(?=\s|$))", r"\1", text).rstrip(",").strip()


def _web_url(url, base: str = "") -> str:
    if not url:
        return ""
    try:
        url = urljoin(base, str(url).strip())
    except ValueError:
        return ""
    return url if split(url).scheme in ("http", "https") else ""


def _drop_teasers(steps: list[str]) -> list[str]:
    """Some sites list each step twice: cut short ("In a saucepan, heat the...") and then in full."""
    out = []
    for i, step in enumerate(steps):
        stem = re.sub(r"(\.\.\.|…)$", "", step).strip()
        following = steps[i + 1] if i + 1 < len(steps) else ""
        if (stem != step and following.startswith(stem)) or (out and out[-1] == step):
            continue
        out.append(step)
    return out


def _draft(**found) -> dict:
    draft = {"title": "", "source_url": "", "source_name": "", "image_url": "", "servings": "",
             "prep_minutes": None, "cook_minutes": None, "total_minutes": None,
             "ingredients": [], "instructions": [], "notes": "", "tags": []}
    draft.update({k: v for k, v in found.items() if v})
    if not draft["total_minutes"] and draft["prep_minutes"] and draft["cook_minutes"]:
        draft["total_minutes"] = draft["prep_minutes"] + draft["cook_minutes"]
    return draft


# --- structured data ---

# The notes in the common recipe-card plugins. They aren't part of the structured data.
CARD_NOTES = ".wprm-recipe-notes, .tasty-recipes-notes-body, .mv-create-notes-content"


def _card_notes(html: str) -> str:
    box = BeautifulSoup(html, "lxml").select_one(CARD_NOTES)
    return "\n".join(filter(None, map(clean, _page_lines(box)))) if box else ""


def _servings(schema: dict, default: str) -> str:
    """Sites often give both "8" and "8 (make a 9-inch pie)". Prefer the one with words."""
    given = schema.get("recipeYield") or []
    given = [clean(y) for y in (given if isinstance(given, list) else [given])]
    return next((y for y in given if re.match(r"\d.*[a-z]", y, re.I)), clean(default))


def _step_titles(nodes) -> set[str]:
    """Short names given to steps besides their text, like "Shred" for "Remove all the meat and..."."""
    titles = set()
    for n in nodes if isinstance(nodes, list) else []:
        if isinstance(n, dict):
            name, text = clean(n.get("name")), clean(n.get("text"))
            if name and text and not text.startswith(name):
                titles.add(name)
            titles |= _step_titles(n.get("itemListElement"))
    return titles


def _join_titles(steps: list[str], titles: set[str]) -> list[str]:
    """Put each title in front of its step: "Shred: Remove all the meat and..."."""
    out, title = [], ""
    for step in steps:
        if step in titles and not title:
            title = step
        else:
            out.append(f"{title.rstrip(':.')}: {step}" if title else step)
            title = ""
    return out + [title] * bool(title)


def _from_schema(html: str, url: str) -> dict | None:
    try:
        page = scrape_html(html, url or "https://example.com/", supported_only=False)
    except Exception:   # no recipe data, or malformed data: either way, fall back to headings
        return None

    def get(name, default=None):
        try:
            return getattr(page, name)() or default
        except Exception:   # scrapers raise many different errors for a missing field
            return default

    ingredients = []
    for group in get("ingredient_groups", []):
        if group.purpose:
            ingredients.append(clean(group.purpose).rstrip(":") + ":")
        # Budget Bytes ends each line with its price: "1/4 cup soy sauce ($0.40)"
        ingredients += filter(None, (re.sub(r"(\s*\(?\$\d+\.\d\d\)?)+$", "", clean(i)) for i in group.ingredients))

    schema = getattr(getattr(page, "schema", None), "data", None) or {}
    nodes = schema.get("recipeInstructions") or []
    sections = {clean(n.get("name")) for n in nodes if isinstance(n, dict) and n.get("@type") == "HowToSection"}
    steps = _drop_teasers([s for s in map(clean, get("instructions_list", [])) if s])
    steps = _join_titles(steps, _step_titles(nodes) - sections)
    steps = [s.rstrip(":") + ":" if s in sections else s for s in steps]
    if not ingredients and not steps:
        return None

    keywords = get("keywords", [])
    labels = [get("category", ""), get("cuisine", ""), *get("dietary_restrictions", []), *keywords]
    title = clean(get("title", ""))
    return _draft(
        title=title, source_name=clean(get("site_name", "")), image_url=_web_url(get("image"), url),
        servings=_servings(schema, get("yields", "")), prep_minutes=get("prep_time"), cook_minutes=get("cook_time"),
        total_minutes=get("total_time"), ingredients=ingredients, instructions=steps,
        notes=_card_notes(html), tags=tags.suggest(title, ingredients, [str(x) for x in labels]))


# --- headings ---

HEAD = "\x01"   # marks a line that was an HTML heading
_INGREDIENTS = re.compile(r"(the |recipe )?ingredients?( list)?", re.I)
_STEPS = re.compile(r"(the |recipe |cooking )?(instructions?|directions?|method|preparation|steps)|how to make.{0,60}",
                    re.I)
_NOTES = re.compile(r"(recipe |cook'?s )?(notes?|tips?)", re.I)
_END = re.compile(r"(nutrition|equipment|comments?|leave a|reply|related|recommended|you (may|might)|more .*recipes|"
                  r"if you (like|love|make|try)|did you|tagged|newer post|older post|share|print|pin |filed under|"
                  r"subscribe|video|faq|frequently|about the author|©|copyright|rate this|\d+ comments)", re.I)
_META = {
    "title": r"(?:recipe )?(?:title|name)",
    "servings": r"serves|servings?|yields?|makes",
    "prep_minutes": r"prep(?:aration)?(?: time)?",
    "cook_minutes": r"(?:cook(?:ing)?|bak(?:e|ing))(?: time)?",
    "total_minutes": r"total(?: time)?",
    "source_name": r"source|from|author",
    "tags": r"tags",
}
_BULLET = re.compile(r"^(?:[-*•·▢☐□◦‣–]\s*|(?:step\s*)?\d+\s*[.):]\s+)+", re.I)
_QUANTITY = re.compile(r"^(?:[\d¼½¾⅓⅔⅛⅜⅝⅞⅙⅚⅕]|an? |one |two |pinch|dash|salt|kosher)", re.I)


def minutes(text: str) -> int | None:
    """"1 hour 20 minutes" -> 80"""
    total = 0.0
    for number, unit in re.findall(r"(\d+(?:\.\d+)?)\s*(h|m)", text.lower()):
        total += float(number) * (60 if unit == "h" else 1)
    if not total and text.strip().isdecimal():
        total = int(text)
    return round(total) or None


def _from_lines(lines: list[str]) -> dict:
    lines = [(line.startswith(HEAD), clean(line.lstrip(HEAD))) for line in lines]
    lines = [(h, t) for h, t in lines if t]
    kinds = []
    for heading, text in lines:
        bare = re.sub(r"^[#*_\s]+|[*_:\s]+$", "", text)
        kinds.append("ingredients" if _INGREDIENTS.fullmatch(bare) else "instructions" if _STEPS.fullmatch(bare)
                     else "notes" if _NOTES.fullmatch(bare) else "end" if len(text) < 90 and _END.match(bare) else "")

    def section(start: int, stop_kinds) -> list[str]:
        out = []
        for i in range(start + 1, len(lines)):
            heading, text = lines[i]
            subheading = text.endswith(":") or text.lower().startswith("for the ") and len(text) < 60
            if kinds[i] in stop_kinds or (heading and not subheading and out):
                break
            meta = re.match(rf"(?:{'|'.join(_META.values())})\s*:\s*\S", text, re.I)
            text = re.sub(r"^[#*_]+\s*|[*_]{2,}", "", text) if text[0] in "#*_" else text
            text = _BULLET.sub("", text).strip()
            if text and not meta:
                out.append(text.rstrip(":") + ":" if heading or text.endswith(":") else text)
        while out and out[-1].endswith(":"):
            out.pop()
        return out

    # A page can say "Ingredients" more than once (a blog post, then the card). Keep the best match.
    best, best_score, best_at = [], 0, None
    for i, kind in enumerate(kinds):
        if kind == "ingredients":
            found = section(i, ("ingredients", "instructions", "notes", "end"))
            score = sum(1 for line in found if _QUANTITY.match(line) and len(line) < 200)
            if found and score >= best_score:
                best, best_score, best_at = found, score, i
    steps, notes = [], []
    if best_at is not None:
        after = [i for i in range(best_at, len(kinds)) if kinds[i] == "instructions"]
        if after:
            steps = section(after[0], ("ingredients", "notes", "end"))
            note = next((i for i in range(after[0], len(kinds)) if kinds[i] in ("notes", "end")), None)
            if note is not None and kinds[note] == "notes":
                notes = section(note, ("ingredients", "instructions", "notes", "end"))

    found = {"ingredients": best, "instructions": steps, "notes": "\n".join(notes)}
    for _, text in lines[:best_at] if best_at is not None else lines[:20]:
        for field, pattern in _META.items():
            m = re.fullmatch(rf"\W*(?:{pattern})\W*?(?::\W*|\s+(?=\d))(.+)", text, re.I)
            if m and field not in found:
                value = clean(m[1].strip("*_ "))
                found[field] = (minutes(value) if field.endswith("_minutes")
                                else [t.strip().lower() for t in value.split(",") if t.strip()] if field == "tags"
                                else value)
    if "title" not in found:
        first = next((t for _, t in lines), "")
        if best_at != 0 and len(first) < 150:
            found["title"] = first.strip("#*_ ")
    return found


def _page_lines(soup: Tag) -> list[str]:
    for tag in soup(["script", "style", "noscript", "nav", "footer", "aside", "form", "svg", "template"]):
        tag.decompose()
    for tag in soup.find_all(["p", "li", "div", "section", "ul", "ol", "tr", "br", "h1", "h2", "h3", "h4", "h5", "h6"]):
        if re.fullmatch(r"h\d", tag.name):
            tag.insert_before("\n" + HEAD)
            tag.insert_after("\n")
        elif tag.name == "br":
            tag.replace_with("\n")
        else:
            tag.insert_before("\n")
            tag.insert_after("\n")
    return re.sub(r"\x01\s+", HEAD, soup.get_text()).split("\n")


def from_html(html: str, url: str) -> dict:
    draft = _from_schema(html, url)
    if draft is None:
        soup = BeautifulSoup(html, "lxml")

        def meta(name):
            tag = soup.find("meta", attrs={"property": name})
            return clean(tag.get("content")) if tag else ""

        h1 = soup.find("h1")
        title = clean(h1.get_text()) if h1 else ""
        title = title or meta("og:title") or clean(soup.title.get_text() if soup.title else "")
        site, image = meta("og:site_name"), meta("og:image")
        title = re.sub(rf"\s+[-–—|]\s+{re.escape(site)}$", "", title) if site else title
        labels = [clean(a.get_text()) for a in soup.find_all("a", rel=["tag", "category"])][:20]
        found = _from_lines(_page_lines(soup))
        found.update(title=title, source_name=site, image_url=_web_url(image, url))
        found["tags"] = tags.suggest(title, found["ingredients"], labels)
        draft = _draft(**found)
    draft["source_url"] = _web_url(url)
    draft["source_name"] = draft["source_name"] or (split(url).hostname or "").removeprefix("www.")
    return draft


def from_text(text: str, url: str = "") -> dict:
    found = _from_lines(text.splitlines())
    found["tags"] = tags.ordered({*found.get("tags", []),
                                  *tags.suggest(found.get("title", ""), found["ingredients"], found.get("tags", []))})
    draft = _draft(**found)
    draft["source_url"] = _web_url(url) if url else ""
    if url and not draft["source_name"]:
        draft["source_name"] = (split(url).hostname or "").removeprefix("www.")
    return draft
