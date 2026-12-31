"""The web app: pages, and the JSON API behind them."""
import hashlib
import json
import re
import secrets
import time
from pathlib import Path
from typing import Annotated
from urllib.parse import quote

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints, field_validator

from . import auth, extract, sections, shopping, tags
from .store import open_store

STATIC = Path(__file__).parent.parent / "static"
CSP = ("default-src 'self'; img-src 'self' https: http: data:; frame-ancestors 'none'; base-uri 'none'; "
       "form-action 'self'; object-src 'none'")

app = FastAPI(title="Recipes", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=STATIC), name="static")
db = open_store()


@app.middleware("http")
async def guard(request: Request, call_next):
    path = request.url.path
    allowed = (not auth.enabled() or auth.is_open(path) or auth.valid_cookie(request.cookies.get(auth.COOKIE))
               or path.startswith("/api/") and auth.check_token(request.headers.get("authorization")))
    if allowed:
        response = await call_next(request)
    elif path.startswith("/api/"):
        response = JSONResponse({"detail": "Please sign in."}, 401)
    else:
        here = path + (f"?{request.url.query}" if request.url.query else "")
        response = RedirectResponse(f"/login?next={quote(here, safe='')}", 303)
    response.headers["Content-Security-Policy"] = CSP
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers.setdefault("Cache-Control", "no-cache")   # always check for a newer version
    return response


# --- pages ---

def page(name: str):
    return lambda: FileResponse(STATIC / name)


for route, name in {"/": "index.html", "/r/{id}": "recipe.html", "/add": "edit.html", "/edit/{id}": "edit.html",
                    "/grocery": "grocery.html", "/login": "login.html",
                    "/manifest.webmanifest": "manifest.webmanifest", "/favicon.ico": "icon-192.png"}.items():
    app.add_api_route(route, page(name), methods=["GET"])


# --- sign-in ---

class Login(BaseModel):
    password: str = Field(max_length=500)


@app.post("/api/login")
def login(body: Login, request: Request):
    # Google's front end appends the real client address, so only the last entry can be trusted.
    forwarded = request.headers.get("x-forwarded-for", "").split(",")[-1].strip()
    ip = forwarded or (request.client.host if request.client else "")
    if auth.locked_out(ip):
        raise HTTPException(429, "Too many tries. Wait 15 minutes and try again.")
    if not auth.check_password(body.password):
        auth.record_failure(ip)
        raise HTTPException(401, "That password isn't right.")
    response = JSONResponse({"ok": True})
    response.set_cookie(auth.COOKIE, auth.make_cookie(), max_age=auth.MAX_AGE, httponly=True, samesite="lax",
                        secure=request.url.scheme == "https")
    return response


@app.post("/api/logout")
def logout():
    response = JSONResponse({"ok": True})
    response.delete_cookie(auth.COOKIE)
    return response


# --- recipes ---

Line = Annotated[str, StringConstraints(strip_whitespace=True, max_length=5000)]
Short = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)]
Minutes = Annotated[int, Field(ge=0, le=100_000)] | None


class Recipe(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
    source_url: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] = ""
    source_name: Short = ""
    image_url: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] = ""
    servings: Short = ""
    prep_minutes: Minutes = None
    cook_minutes: Minutes = None
    total_minutes: Minutes = None
    ingredients: list[Line] = Field(default=[], max_length=300)
    instructions: list[Line] = Field(default=[], max_length=300)
    notes: str = Field(default="", max_length=20_000)
    tags: list[Short] = Field(default=[], max_length=50)

    @field_validator("source_url", "image_url")
    @classmethod
    def web_address(cls, v: str) -> str:
        if v and extract.split(v).scheme not in ("http", "https"):
            raise ValueError("must start with http:// or https://")
        return v

    @field_validator("ingredients", "instructions")
    @classmethod
    def no_blanks(cls, v: list[str]) -> list[str]:
        return [line for line in v if line]

    @field_validator("tags")
    @classmethod
    def tidy_tags(cls, v: list[str]) -> list[str]:
        return tags.ordered({" ".join(t.lower().split()) for t in v} - {""})


def find(id: str) -> dict:
    if recipe := db.get("recipes", id):
        return recipe
    raise HTTPException(404, "That recipe isn't here. It may have been deleted.")


def new_id(title: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:60].strip("-") or "recipe"
    taken, id, n = db.all("recipes"), slug, 2
    while id in taken:
        id, n = f"{slug}-{n}", n + 1
    return id


def same_page(url: str) -> str:
    """The parts of an address that identify the page, for spotting recipes saved already."""
    parts = extract.split(url)
    return (parts.hostname or "").removeprefix("www.") + parts.path.rstrip("/") + (f"?{parts.query}" if parts.query else "")


@app.get("/api/recipes")
def list_recipes():
    return sorted(db.all("recipes").values(), key=lambda r: r["title"].lower())


@app.get("/api/recipes/{id}")
def get_recipe(id: str):
    return find(id)


@app.post("/api/recipes", status_code=201)
def add_recipe(body: Recipe):
    now = time.time()
    recipe = {"id": new_id(body.title), **body.model_dump(), "added": now, "updated": now}
    db.put("recipes", [recipe])
    return recipe


@app.put("/api/recipes/{id}")
def update_recipe(id: str, body: Recipe):
    recipe = {**find(id), **body.model_dump(), "updated": time.time()}
    db.put("recipes", [recipe])
    return recipe


@app.delete("/api/recipes/{id}")
def delete_recipe(id: str):
    find(id)
    db.delete("recipes", [id])
    return {"ok": True}


# --- importing: builds a draft for review, and saves nothing ---

class Import(BaseModel):
    url: str = Field(default="", max_length=2000)
    html: str = Field(default="", max_length=extract.MAX_BYTES)   # sent by the bookmarklet
    text: str = Field(default="", max_length=200_000)             # pasted by hand


@app.post("/api/import")
def import_recipe(body: Import):
    url = body.url.strip()
    if url and "://" not in url:
        url = "https://" + url
    try:
        if body.text.strip():
            draft = extract.from_text(body.text, url)
        elif body.html:
            draft = extract.from_html(body.html, url)
        else:
            html, url = extract.fetch(url)
            draft = extract.from_html(html, url)
    except extract.ImportProblem as e:
        raise HTTPException(422, {"code": e.code, "message": e.message})
    missing = [name for name in ("ingredients", "instructions") if not draft[name]]
    known = same_page(url) if url else None
    duplicate = next((r for r in db.all("recipes").values() if known and same_page(r["source_url"]) == known), None)
    return {"recipe": draft, "missing": missing,
            "duplicate": duplicate and {"id": duplicate["id"], "title": duplicate["title"]}}


class TagRequest(BaseModel):
    title: str = Field(default="", max_length=300)
    ingredients: list[Line] = Field(default=[], max_length=300)


@app.post("/api/suggest-tags")
def suggest_tags(body: TagRequest):
    return tags.suggest(body.title, body.ingredients)


@app.get("/api/tags")
def tag_choices():
    known = {t for group in tags.VOCABULARY.values() for t in group}
    own = {t for r in db.all("recipes").values() for t in r["tags"]} - known
    return {**tags.VOCABULARY, **({"Yours": sorted(own)} if own else {})}


# --- grocery list ---

class GroceryItem(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    recipe_id: Short = ""
    recipe_title: Short = ""


class GroceryAdd(BaseModel):
    items: list[GroceryItem] = Field(max_length=300)


class GroceryCheck(BaseModel):
    ids: list[Short] = Field(max_length=1000)
    checked: bool


@app.get("/api/grocery")
def grocery():
    moved = {(m["food"], m["usual"]): m["section"] for m in db.all("sections").values() if m["section"] in sections.ORDER}
    return shopping.combine(sorted(db.all("grocery").values(), key=lambda i: i["added"]), moved)


@app.post("/api/grocery")
def add_grocery(body: GroceryAdd):
    """Adds items, skipping any this recipe already has waiting (so a double tap is harmless)."""
    waiting = {(i["recipe_id"], i["text"]) for i in db.all("grocery").values() if not i["checked"] and i["recipe_id"]}
    now = time.time()
    new = [{"id": secrets.token_hex(8), **item.model_dump(), "checked": False, "added": now + n / 1000}
           for n, item in enumerate(body.items)
           if not item.text.endswith(":") and (item.recipe_id, item.text) not in waiting]
    if new:
        db.put("grocery", new)
    return {"added": len(new)}


@app.patch("/api/grocery")
def check_grocery(body: GroceryCheck):
    current = db.all("grocery")
    found = [{**current[i], "checked": body.checked} for i in body.ids if i in current]
    if not found:
        raise HTTPException(404, "That item is no longer on the list.")
    db.put("grocery", found)
    return {"ok": True}


@app.delete("/api/grocery")
def clear_grocery(only_checked: bool = True):
    ids = [i["id"] for i in db.all("grocery").values() if i["checked"] or not only_checked]
    if ids:
        db.delete("grocery", ids)
    return {"removed": len(ids)}


class Move(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    section: Short


@app.get("/api/sections")
def section_choices():
    return sections.ORDER


@app.put("/api/sections")
def move_food(body: Move):
    """Remembers which section the food in this line belongs in, for every recipe from now on."""
    if body.section not in sections.ORDER:
        raise HTTPException(422, "That section isn't in the store. Reload the page and try again.")
    food, usual = shopping.usual_section(body.text)
    id = hashlib.sha256(f"{food}|{usual}".encode()).hexdigest()[:20]
    if body.section != usual:
        db.put("sections", [{"id": id, "food": food, "usual": usual, "section": body.section}])
    elif db.get("sections", id):
        db.delete("sections", [id])
    return {"food": food}


# --- backup ---

@app.get("/api/backup")
def backup():
    return Response(content=json.dumps(db.dump(), indent=1, ensure_ascii=False), media_type="application/json", headers={
        "Content-Disposition": f'attachment; filename="recipes-backup-{time.strftime("%Y-%m-%d")}.json"'})
