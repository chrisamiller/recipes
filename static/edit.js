import { $, api, attempt, el, menu, renderRecipe, toast } from "/static/common.js";

menu();
const id = location.pathname.startsWith("/edit/") ? location.pathname.split("/")[2] : null;
const form = $("#form");
const LISTS = ["ingredients", "instructions"], NUMBERS = ["prep_minutes", "cook_minutes", "total_minutes"];
let chosen = new Set();      // tags on this recipe
let offered = [];            // tags shown under "Tags": the suggestions, so one tapped off can be tapped back on
let choices = {};
let tagsTouched = false;     // once the user picks tags, stop suggesting
let unsaved = false;

// --- the form ---

const BULLET = /^\s*(?:[-*•▢☐]\s+|\d+[.)]\s+)/;

function read() {
  const recipe = { tags: [...chosen] };
  for (const [name, value] of new FormData(form)) {
    recipe[name] = LISTS.includes(name) ? value.split("\n").map((l) => l.replace(BULLET, "").trim()).filter(Boolean)
      : NUMBERS.includes(name) ? (value === "" ? null : Number(value)) : value.trim();
  }
  return recipe;
}

function fill(recipe) {
  for (const input of form.querySelectorAll("[name]")) {
    const value = recipe[input.name];
    input.value = Array.isArray(value) ? value.join("\n") : value ?? "";
  }
  setTags(recipe.tags);
  $(".editor").hidden = false;
  drawPreview();
}

const drawPreview = () => $("#preview").replaceChildren(renderRecipe(read()));

function setTags(tags) {
  chosen = new Set(tags);
  offered = [...tags];
  drawTags();
}

function drawTags() {
  const button = (tag) => el("button", { type: "button", className: "tag", "aria-pressed": chosen.has(tag), onclick: () => {
    chosen.has(tag) ? chosen.delete(tag) : chosen.add(tag);
    if (!offered.includes(tag)) offered.push(tag);
    changedTags();
  } }, tag);
  $("#chosen").replaceChildren(el("div", { className: "tags" }, offered.map(button)));
  $("#choices").replaceChildren(...Object.entries(choices).map(([group, tags]) =>
    el("div", { className: "group" }, el("span", {}, group), el("div", { className: "tags" }, tags.map(button)))));
}

function changedTags() {
  tagsTouched = unsaved = true;
  drawTags();
  drawPreview();
}

function addOwnTag() {
  const tag = $("#own-tag").value.trim().toLowerCase();
  if (!tag) return;
  chosen.add(tag);
  if (!offered.includes(tag)) offered.push(tag);
  $("#own-tag").value = "";
  changedTags();
}
$("#add-tag").addEventListener("click", addOwnTag);
$("#own-tag").addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); addOwnTag(); } });

form.addEventListener("input", (e) => { if (e.target.name) { unsaved = true; drawPreview(); } });
form.addEventListener("change", attempt(async (e) => {
  if (id || tagsTouched || !["title", "ingredients"].includes(e.target.name)) return;
  const { title, ingredients } = read();
  const suggested = await api("POST", "/suggest-tags", { title, ingredients });
  if (!tagsTouched) { setTags([...new Set([...offered, ...suggested])]); drawPreview(); }
}));
form.addEventListener("submit", attempt(async (e) => {
  e.preventDefault();
  const button = form.querySelector(".savebar button");
  button.disabled = true;
  try {
    const saved = await api(id ? "PUT" : "POST", id ? "/recipes/" + id : "/recipes", read());
    unsaved = false;
    location.replace("/r/" + saved.id);
  } finally {
    button.disabled = false;
  }
}));
window.addEventListener("beforeunload", (e) => { if (unsaved) e.preventDefault(); });

// --- importing ---

function say(bad, ...content) {
  $("#status").replaceChildren(el("div", { className: "message" + (bad ? " bad" : "") }, content));
}

async function load(source) {
  if (unsaved && !confirm("Replace what's in the form?")) return;
  say(false, "Reading the recipe…");
  try {
    const { recipe, missing, duplicate } = await api("POST", "/import", source);
    tagsTouched = false;
    fill(recipe);
    unsaved = true;
    if (duplicate) {
      say(true, "You already saved this one: ", el("a", { href: "/r/" + duplicate.id }, duplicate.title), ". Saving again makes a second copy.");
    } else if (missing.length) {
      say(true, `Couldn't find the ${missing.join(" or ")}. Fill in what's missing below, or paste the recipe as text above.`);
    } else {
      say(false, "Check the recipe and its tags, then save it.");
    }
  } catch (error) {
    if (error.code !== "blocked") { say(true, error.message); return; }
    say(true, el("p", {}, error.message, " Your own browser can still read the page:"),
      el("p", {}, "1. Set up the “Save recipe” button above, if you haven’t already."),
      el("p", {}, "2. ", el("a", { href: source.url, target: "_blank", rel: "noopener noreferrer" }, "Open the recipe"),
        " and click that button."),
      el("p", {}, "Or copy the recipe from the page and paste it as text."));
    $("#setup").open = true;
  }
}

async function unpack(data) {
  const bytes = Uint8Array.from(atob(data.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0));
  return new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"))).text();
}

$("#from-url").addEventListener("submit", (e) => {
  e.preventDefault();
  let url = $("#url").value.trim();
  if (url && !url.includes("://")) url = "https://" + url;
  if (url) load({ url });
});
$("#from-text").addEventListener("submit", (e) => {
  e.preventDefault();
  if ($("#text").value.trim()) load({ text: $("#text").value, url: $("#url").value.trim() });
});
$("#by-hand").addEventListener("click", () => {
  if ($(".editor").hidden) fill({ tags: [] });
  form.title.focus();
});

async function setUpBookmarklet() {
  const source = await (await fetch("/static/bookmarklet.js")).text();
  const code = source.replace(/^\s*\/\/.*$/gm, "").replace(/\n\s*/g, " ").trim().replace("APP_ORIGIN", location.origin);
  const link = "javascript:" + encodeURIComponent(code);
  $("#bookmarklet").setAttribute("href", link);
  $("#bookmarklet").addEventListener("click", (e) => { e.preventDefault(); toast("Drag this to your bookmarks bar instead of clicking it."); });
  $("#copy").addEventListener("click", attempt(async () => { await navigator.clipboard.writeText(link); toast("Copied."); }));
}

// --- start ---

attempt(async () => {
  if (id) {
    $("#heading").textContent = document.title = "Edit recipe";
    fill(await api("GET", "/recipes/" + id));
    choices = await api("GET", "/tags");
    drawTags();
    return;
  }
  $("#get").hidden = false;
  setUpBookmarklet();
  const sent = new URLSearchParams(location.hash.slice(1)), shared = new URLSearchParams(location.search);
  history.replaceState(null, "", "/add");   // so that a reload doesn't import again
  choices = await api("GET", "/tags");
  drawTags();
  // Android's share menu may put the address in either field.
  const link = shared.get("url") || shared.get("text")?.match(/https?:\/\/\S+/)?.[0];
  if (sent.get("html")) {
    await load({ url: sent.get("page"), html: await unpack(sent.get("html")) });
  } else if (link) {
    $("#url").value = link;
    await load({ url: link });
  }
})();
