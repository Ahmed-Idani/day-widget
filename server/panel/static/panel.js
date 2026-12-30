// The live parts ask for themselves again every few seconds, while somebody is looking.
"use strict";
for (const part of document.querySelectorAll("[data-live]")) {
  setInterval(async () => {
    if (document.hidden) return;
    try {
      const answer = await fetch(part.dataset.live, { redirect: "error", cache: "no-store" });
      if (!answer.ok) throw 0;
      part.innerHTML = await answer.text();     // made by the panel, which escapes every name
      part.style.opacity = 1;
    } catch { part.style.opacity = 0.4; }       // old news looks like old news
  }, 5000);
}
// Finding somebody happens here, so that no name ends up in an address.
const find = document.querySelector("#find");
if (find) find.addEventListener("input", () => {
  const text = find.value.trim().toLowerCase();
  for (const row of document.querySelectorAll("#everybody tbody tr")) row.hidden = !row.dataset.name.includes(text);
});
