import { $, api, attempt, duration, el, menu } from "/static/common.js";

menu();
const params = new URLSearchParams(location.search);
const chosen = new Set(params.getAll("tag"));
let recipes = [];
$("#search").value = params.get("q") || "";

// Match from the start of a word, ignoring plurals: "tomatoes" finds "1 tomato, diced", and "ham" doesn't
// find "graham crackers".
const plain = (text) => text.toLowerCase().normalize("NFD").replace(/\p{M}/gu, "");
const stem = (word) => word.length < 4 ? word
  : word.replace(/ies$/, "").replace(/oes$/, "o").replace(/([^s])s$/, "$1");
const words = (text) => plain(text).split(/[^\p{L}\p{N}]+/u).filter(Boolean);

function matches(recipe, terms) {
  return [...chosen].every((t) => recipe.tags.includes(t)) &&
    terms.every((term) => recipe.words.some((word) => word.startsWith(term)));
}

function card(recipe) {
  return el("a", { className: "card", href: "/r/" + recipe.id },
    el("div", { className: "photo" }, el("span", { "aria-hidden": "true" }, recipe.title[0]),
      recipe.image_url && el("img", { src: recipe.image_url, alt: "", loading: "lazy", referrerPolicy: "no-referrer",
        onerror: (e) => e.target.remove() })),
    el("h2", {}, recipe.title),
    el("div", { className: "hint" }, [duration(recipe.total_minutes), ...recipe.tags.slice(0, 3)].filter(Boolean).join(", ")));
}

function draw() {
  const query = $("#search").value.trim();
  const found = recipes.filter((r) => matches(r, words(query).map(stem)));

  const counts = new Map([...chosen].map((t) => [t, 0]));
  for (const tag of found.flatMap((r) => r.tags)) counts.set(tag, (counts.get(tag) || 0) + 1);
  const toggle = (tag) => { chosen.has(tag) ? chosen.delete(tag) : chosen.add(tag); draw(); };
  $("#tags").replaceChildren(...[...counts].sort((a, b) => chosen.has(b[0]) - chosen.has(a[0]) || b[1] - a[1] ||
    a[0].localeCompare(b[0])).map(([tag, n]) =>
    el("button", { className: "tag", "aria-pressed": chosen.has(tag), onclick: () => toggle(tag) }, tag, el("small", {}, n))));

  $("#cards").replaceChildren(...found.map(card));
  $("#empty").hidden = found.length > 0;
  $("#empty").replaceChildren(...(recipes.length ? ["No recipes match. Try fewer words or tags."]
    : ["No recipes yet. ", el("a", { href: "/add" }, "Add your first one"), "."]));

  // Keep the search in the address, so that Back returns to it.
  const state = new URLSearchParams([...(query ? [["q", query]] : []), ...[...chosen].map((t) => ["tag", t])]);
  history.replaceState(null, "", state.size ? "/?" + state : "/");
}

attempt(async () => {
  recipes = await api("GET", "/recipes");
  for (const r of recipes) r.words = words([r.title, r.source_name, ...r.tags, ...r.ingredients].join(" "));
  draw();
  $("#search").addEventListener("input", draw);
})();
