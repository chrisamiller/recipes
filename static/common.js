// Shared by every page: DOM and API helpers, the top menu, and the recipe display.

export const $ = (selector) => document.querySelector(selector);

// el("a", {href: "/"}, "Home") builds an element. Text is always set as text, never parsed as HTML,
// so nothing imported from a website can run here.
export function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value === null || value === undefined) continue;
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (key in node && !key.startsWith("aria")) node[key] = value;
    else node.setAttribute(key, value);
  }
  node.append(...children.flat().filter((c) => c !== null && c !== undefined && c !== false));
  return node;
}

export async function api(method, path, body) {
  let response;
  try {
    response = await fetch("/api" + path, {
      method, headers: body ? { "Content-Type": "application/json" } : {}, body: body && JSON.stringify(body),
    });
  } catch {
    throw new Error("Can't reach the recipe box. Check your connection and try again.");
  }
  if (response.status === 401 && path !== "/login") {
    location.href = "/login?next=" + encodeURIComponent(location.pathname + location.search);
    return new Promise(() => {});   // the page is leaving
  }
  const data = await response.json().catch(() => ({}));
  if (response.ok) return data;
  const detail = data.detail;
  const message = Array.isArray(detail) ? detail.map((d) => `${d.loc.slice(1).join(" ")}: ${d.msg}`).join("; ")
    : detail?.message || detail || `Something went wrong (${response.status}). Try again.`;
  throw Object.assign(new Error(message), { code: detail?.code });
}

let toastTimer;
export function toast(message, link) {
  $("#toast")?.remove();
  document.body.append(el("div", { id: "toast", role: "status" }, message, link));
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => $("#toast")?.remove(), 6000);
}

// Runs an action, showing any error as a toast.
export const attempt = (action) => async (event) => {
  try { await action(event); } catch (error) { toast(error.message); }
};

export function menu() {
  const link = (href, text) =>
    el("a", { href, "aria-current": location.pathname === href ? "page" : null }, text);
  document.body.prepend(el("header", {}, el("nav", {},
    link("/", "Recipes"), link("/add", "Add"), link("/grocery", "Grocery list"))));
}

export const isHeading = (line) => line.endsWith(":");

const NUMBER = String.raw`(?:\d+\s+\d+\/\d+|\d+\s*\/\s*\d+|\d+\s*[¼½¾⅐-⅞]|[¼½¾⅐-⅞]|\d+(?:\.\d+)?)`;
const UNIT = "cups?|c|tablespoons?|tbsps?|tbs|teaspoons?|tsps?|ounces?|oz|fl oz|pounds?|lbs?|grams?|g|kg|ml|liters?|l|" +
  "quarts?|qt|pints?|cloves?|cans?|jars?|packages?|pkgs?|bags?|boxes|box|bunch(?:es)?|stalks?|sticks?|slices?|" +
  "pinch(?:es)?|dash(?:es)?|sprigs?|heads?";
const QUANTITY = new RegExp(`^${NUMBER}(?:\\s*(?:-|–|to)\\s*${NUMBER})?(?:[\\s-]*(?:${UNIT})\\b\\.?)?`, "i");

function ingredient(line) {
  const quantity = line.match(QUANTITY)?.[0];
  return quantity ? [el("b", {}, quantity), line.slice(quantity.length)] : [line];
}

export function duration(minutes) {
  if (!minutes) return "";
  const hours = Math.floor(minutes / 60), rest = minutes % 60;
  return [hours && `${hours} hr`, rest && `${rest} min`].filter(Boolean).join(" ");
}

// Splits lines into [{name, lines}] at each "Heading:" line. Each line keeps its index, as [index, text].
function sections(lines) {
  const out = [{ name: "", lines: [] }];
  lines.forEach((line, i) => {
    if (isHeading(line)) out.push({ name: line.slice(0, -1), lines: [] });
    else out.at(-1).lines.push([i, line]);
  });
  return out.filter((s) => s.name || s.lines.length);
}

// The recipe itself, used by both the recipe page and the preview while editing. `crossed` is a Set of
// the positions of the ingredients that have been tapped.
export function renderRecipe(recipe, { crossed = new Set(), onCross = () => {} } = {}) {
  const facts = [["Makes", recipe.servings], ["Prep", duration(recipe.prep_minutes)],
    ["Cook", duration(recipe.cook_minutes)], ["Total", duration(recipe.total_minutes)]].filter(([, v]) => v);
  const cross = (event, i) => {
    const on = !crossed.has(i);
    on ? crossed.add(i) : crossed.delete(i);
    event.currentTarget.setAttribute("aria-pressed", on);
    onCross();
  };
  let step = 1;
  const steps = sections(recipe.instructions).map((s) => {
    const list = el("ol", { start: step }, s.lines.map(([, line]) => el("li", {}, line)));
    step += s.lines.length;
    return [s.name && el("h3", {}, s.name), list];
  });
  return el("article", { className: "recipe" },
    el("div", { className: "intro" },
      el("div", {},
        el("h1", {}, recipe.title || "Untitled recipe"),
        facts.length > 0 && el("p", { className: "facts" }, facts.map(([k, v]) => el("span", {}, `${k} `, el("b", {}, v)))),
        recipe.source_url
          ? el("p", { className: "facts" }, el("a", { href: recipe.source_url, target: "_blank", rel: "noopener noreferrer" },
              `Original recipe${recipe.source_name ? " at " + recipe.source_name : ""}`))
          : recipe.source_name && el("p", { className: "facts" }, `From ${recipe.source_name}`),
        recipe.tags.length > 0 && el("p", { className: "taglist" }, recipe.tags.join(", "))),
      recipe.image_url && el("img", { src: recipe.image_url, alt: "", referrerPolicy: "no-referrer",
        onerror: (e) => e.target.remove() })),
    el("div", { className: "columns" },
      el("section", { className: "ingredients" }, el("h2", {}, "Ingredients"),
        sections(recipe.ingredients).map((s) => [s.name && el("h3", {}, s.name),
          el("ul", {}, s.lines.map(([i, line]) => el("li", {}, el("button", {
            type: "button", "aria-pressed": crossed.has(i), onclick: (e) => cross(e, i) }, ingredient(line)))))])
          .flat()),
      el("section", { className: "steps" }, el("h2", {}, "Instructions"), steps.flat(),
        recipe.notes && el("div", { className: "notes" }, el("h2", {}, "Notes"), recipe.notes))));
}
