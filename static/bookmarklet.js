// The "Save recipe" bookmark. It runs on the recipe's own page, in the user's browser: it takes the page's
// HTML without scripts and styling, compresses it, and opens our Add page with it after the "#". Browsers
// don't send that part to any server. edit.js fills in APP_ORIGIN and makes this a javascript: link.
(async () => {
  try {
    const page = document.documentElement.cloneNode(true);
    const junk = "script:not([type='application/ld+json']),style,link,svg,iframe,noscript,video,form,nav,footer," +
      "#comments,.comments-area,.comment-list";
    page.querySelectorAll(junk).forEach((e) => e.remove());
    page.querySelectorAll("*").forEach((e) => [...e.attributes].forEach((a) => {
      if (!/^(class|type|item.*|property|name|content|rel|datetime|href|src|id)$/.test(a.name) || /^data:/.test(a.value)) {
        e.removeAttribute(a.name);
      }
    }));
    const zipped = new Blob([page.outerHTML]).stream().pipeThrough(new CompressionStream("gzip"));
    const bytes = new Uint8Array(await new Response(zipped).arrayBuffer());
    let binary = "";
    for (const b of bytes) binary += String.fromCharCode(b);
    const data = btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
    const target = "APP_ORIGIN/add#page=" + encodeURIComponent(location.href.split("#")[0]) + "&html=" + data;
    if (!window.open(target)) location.href = target;
  } catch (error) {
    alert("Couldn't read this page: " + error.message);
  }
})();
