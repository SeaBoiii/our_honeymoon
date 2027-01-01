/* Filter the place cards. Without JavaScript every place is listed. */
(() => {
  const bar = document.querySelector(".filters");
  const status = document.querySelector("#filter-status");
  const places = [...document.querySelectorAll(".place")];
  const towns = [...document.querySelectorAll(".town")];
  bar.hidden = false;
  bar.addEventListener("click", (event) => {
    const button = event.target.closest("button");
    if (!button) return;
    const kind = button.dataset.kind;
    for (const other of bar.children)
      other.setAttribute("aria-pressed", String(other === button));
    let shown = 0;
    for (const place of places) {
      place.hidden = kind !== "all" && !place.dataset.kind.split(" ").includes(kind);
      shown += !place.hidden;
    }
    for (const town of towns)
      town.hidden = !town.querySelector(".place:not([hidden])");
    status.textContent = shown + (shown === 1 ? " place" : " places") + " shown";
  });
})();
