// Merkt sich, ob über oder unter dem Bildausschnitt noch Inhalt liegt. Danach richtet sich die Unschärfe am Rand (stil.css).
// Auf Touchgeräten rollt body, sonst das Fenster.
const rollen = () => {
  const d = document.documentElement, r = getComputedStyle(document.body).overflowY === "auto" ? document.body : d;
  d.classList.toggle("gerollt", r.scrollTop > 8);
  d.classList.toggle("weiter", r.scrollTop + r.clientHeight < r.scrollHeight - 16);
};
document.addEventListener("scroll", rollen, { passive: true, capture: true });
addEventListener("resize", rollen);
new ResizeObserver(rollen).observe(document.querySelector(".rahmen"));
rollen();
