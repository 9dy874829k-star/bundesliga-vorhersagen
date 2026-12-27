// Merkt sich, ob über oder unter dem Bildausschnitt noch Inhalt liegt. Danach richtet sich die Unschärfe am Rand (stil.css).
const rollen = () => {
  const d = document.documentElement;
  d.classList.toggle("gerollt", scrollY > 8);
  d.classList.toggle("weiter", scrollY + innerHeight < d.scrollHeight - 16);
};
addEventListener("scroll", rollen, { passive: true });
new ResizeObserver(rollen).observe(document.body);
rollen();
