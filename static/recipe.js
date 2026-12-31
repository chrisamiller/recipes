import { $, api, attempt, el, isHeading, menu, renderRecipe, toast } from "/static/common.js";

menu();
const path = "/recipes/" + location.pathname.split("/")[2];
const crossed = new Set();
let recipe;

const wanted = () => recipe.ingredients.filter((line, i) => !isHeading(line) && !crossed.has(i));

function label() {
  const n = wanted().length;
  $("#grocery").textContent = crossed.size ? `Add ${n} to grocery list` : "Add to grocery list";
  $("#grocery").disabled = n === 0;
}

$("#grocery").addEventListener("click", attempt(async () => {
  const items = wanted().map((text) => ({ text, recipe_id: recipe.id, recipe_title: recipe.title }));
  const { added } = await api("POST", "/grocery", { items });
  toast(added ? `Added ${added} ${added === 1 ? "item" : "items"}.` : "Those are already on the list.",
    el("a", { href: "/grocery" }, "See the list"));
}));

$("#delete").addEventListener("click", attempt(async () => {
  if (!confirm(`Delete “${recipe.title}”? This can't be undone.`)) return;
  await api("DELETE", path);
  location.replace("/");
}));

// Text size is remembered on each device.
let size = Number(localStorage.getItem("size")) || 1;
function resize(by) {
  size = Math.min(1.8, Math.max(0.7, Math.round((size + by) * 10) / 10));
  localStorage.setItem("size", size);
  $("#recipe").style.setProperty("--size", size);
}
$("#smaller").addEventListener("click", () => resize(-0.1));
$("#larger").addEventListener("click", () => resize(0.1));
resize(0);

// Keep the screen on while a recipe is open. The browser drops this whenever the tab is hidden.
const stayAwake = () => document.visibilityState === "visible" && navigator.wakeLock?.request("screen").catch(() => {});
document.addEventListener("visibilitychange", stayAwake);
stayAwake();

attempt(async () => {
  try {
    recipe = await api("GET", path);
  } catch (error) {
    $("#recipe").replaceChildren(el("p", { className: "empty" }, error.message + " ", el("a", { href: "/" }, "All recipes")));
    return;
  }
  document.title = recipe.title;
  $("#edit").href = "/edit/" + recipe.id;
  $("#recipe").replaceChildren(renderRecipe(recipe, { crossed, onCross: label }));
  $(".recipe .ingredients").append(el("p", { className: "taglist" },
    "Tap an ingredient to cross it off. Crossed-off ingredients stay off the grocery list."));
  label();
  $(".toolbar").hidden = false;
})();
