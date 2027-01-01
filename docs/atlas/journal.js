/* The printed day links are also the source of the native mobile picker. */
(() => {
  const index = document.querySelector(".day-index");
  const picker = document.querySelector("#day-picker");
  const bar = document.querySelector(".mast");
  const links = Array.from(index.querySelectorAll("ol a"));
  const chapters = links.map((link) =>
    document.getElementById(link.hash.slice(1)),
  );

  links.forEach((link) => {
    const date = link.querySelector("time").textContent;
    const place = link.querySelector("span").textContent;
    picker.add(new Option(date + " · " + place, link.hash));
  });
  picker.hidden = false;
  index.classList.add("has-picker");
  picker.addEventListener("change", () => {
    const chapter = document.getElementById(picker.value.slice(1));
    location.hash = picker.value;
    chapter.focus({ preventScroll: true });
  });

  // Count down to departure, then point at today's chapter during the trip.
  const countdown = document.querySelector("#countdown");
  const today = new Date(Date.now() + 8 * 36e5).toISOString().slice(0, 10);
  const daysUntil = (date) => Math.round((Date.parse(date) - Date.parse(today)) / 864e5);
  const dates = links.map((link) => link.querySelector("time").dateTime);
  const wait = daysUntil(dates[0]);
  if (wait > 0) {
    countdown.textContent = wait + (wait === 1 ? " day to go" : " days to go");
    countdown.hidden = false;
  } else if (dates.includes(today)) {
    const link = links[dates.indexOf(today)];
    countdown.textContent = "Today: " + link.querySelector("span").textContent + " →";
    countdown.href = link.hash;
    countdown.hidden = false;
  }

  let active = -1;
  function markDay() {
    const sticky = getComputedStyle(picker).display !== "none";
    const guide = sticky ? index.offsetHeight + 20 : bar.offsetHeight + 40;
    let current = 0;
    for (let i = 1; i < chapters.length; i++) {
      if (chapters[i].getBoundingClientRect().top > guide) break;
      current = i;
    }
    if (current === active) return;
    if (active >= 0) links[active].removeAttribute("aria-current");
    active = current;
    links[active].setAttribute("aria-current", "location");
    picker.value = links[active].hash;
    if (!sticky) {
      const list = index.querySelector("ol");
      const bounds = list.getBoundingClientRect();
      const entry = links[active].getBoundingClientRect();
      if (entry.bottom > bounds.bottom)
        list.scrollTop += entry.bottom - bounds.bottom;
      if (entry.top < bounds.top) list.scrollTop -= bounds.top - entry.top;
    }
  }
  let pending = false;
  function schedule() {
    if (pending) return;
    pending = true;
    requestAnimationFrame(() => {
      pending = false;
      markDay();
    });
  }
  window.addEventListener("scroll", schedule, { passive: true });
  window.addEventListener("resize", schedule);
  window.addEventListener("pageshow", schedule);
  window.addEventListener("hashchange", schedule);
  markDay();
})();
