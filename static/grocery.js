import { $, api, attempt, el, menu, toast } from "/static/common.js";

menu();

let choices;   // the sections of the store

// A menu that looks like a small "Move" button.
function mover(row) {
  const text = row.items[0].text;
  return el("select", { "aria-label": `Move ${text} to another section`, onchange: attempt(async (e) => {
    const section = e.target.value;
    e.target.value = "";
    const { food } = await api("PUT", "/sections", { text, section });
    await draw();
    toast(`From now on, “${food}” goes in ${section}.`);
  }) },
    el("option", { value: "", hidden: true, selected: true }, "Move"),
    choices.map((name) => el("option", { value: name, disabled: name === row.section }, name)));
}

async function draw() {
  // Each row is one food, already in store order. `row.items` are the recipe lines that went into it,
  // always shown so a combined total can be checked.
  const rows = await api("GET", "/grocery");
  choices ??= await api("GET", "/sections");
  $("#list").replaceChildren(...[...Map.groupBy(rows, (row) => row.section)].flatMap(([section, found]) => [
    el("h2", {}, section),
    ...found.map((row) => el("div", { className: "item" }, el("label", {},
      el("input", { type: "checkbox", checked: row.checked, onchange: attempt(async (e) => {
        const box = e.target;
        try {
          await api("PATCH", "/grocery", { ids: row.items.map((i) => i.id), checked: box.checked });
          row.checked = box.checked;
        } catch (error) {
          box.checked = row.checked;
          throw error;
        }
      }) }),
      row.items.length === 1
        ? el("span", {}, row.name, row.items[0].recipe_title && el("small", {}, row.items[0].recipe_title))
        : el("span", {}, el("b", {}, row.name), row.amount && `: ${row.amount}`,
          row.items.map((i) => el("small", {}, `${i.text} · ${i.recipe_title || "added by hand"}`)))), mover(row))),
  ]));
  $("#empty").hidden = rows.length > 0;
  $("#actions").hidden = rows.length === 0;
}

$("#new").addEventListener("submit", attempt(async (e) => {
  e.preventDefault();
  const text = $("#text").value.trim();
  if (!text) return;
  await api("POST", "/grocery", { items: [{ text }] });
  $("#text").value = "";
  await draw();
}));
$("#clear").addEventListener("click", attempt(async () => { await api("DELETE", "/grocery"); await draw(); }));
$("#clear-all").addEventListener("click", attempt(async () => {
  if (!confirm("Remove everything from the grocery list?")) return;
  await api("DELETE", "/grocery?only_checked=false");
  await draw();
}));

// Pick up changes made on another device whenever this page comes back into view.
document.addEventListener("visibilitychange", () => document.visibilityState === "visible" && attempt(draw)());
attempt(draw)();
