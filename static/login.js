import { $, api } from "/static/common.js";

$("form").addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    await api("POST", "/login", { password: $("#password").value });
  } catch (error) {
    $("#error").textContent = error.message;
    $("#error").hidden = false;
    $("#password").select();
    return;
  }
  // Only go to our own pages. Keep the #... part: it holds a page sent by the "Save recipe" button.
  const next = new URL(new URLSearchParams(location.search).get("next") || "/", location.origin);
  location.replace(next.origin === location.origin ? next.pathname + next.search + location.hash : "/");
});
