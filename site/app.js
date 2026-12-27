"use strict";
const ZONE = "Europe/Berlin", MINUTE = 6e4, TAG = 864e5;
const AUSGANG = [["heim", "--heim"], ["remis", "--remis"], ["gast", "--gast"]];
const datum = (o) => new Intl.DateTimeFormat("de-DE", { timeZone: ZONE, ...o });
const F = { uhr: datum({ hour: "2-digit", minute: "2-digit" }), wochentag: datum({ weekday: "long" }), tag: datum({ day: "numeric", month: "long" }),
  kurz: datum({ weekday: "short", day: "2-digit", month: "2-digit" }), key: datum({ year: "numeric", month: "2-digit", day: "2-digit" }) };
const wann = (d) => `${F.kurz.format(d)}, ${F.uhr.format(d)} Uhr`;
const zahl = (x, n = 1) => x == null ? "nicht verfügbar" : x.toLocaleString("de-DE", { minimumFractionDigits: n, maximumFractionDigits: n });
const prozent = (x, art) => (art === "ungefähr" ? "ca. " + x : zahl(x)) + "\u00a0%";

function el(name, eigenschaften, ...kinder) {
  const svg = ["svg", "path", "line", "circle", "text", "g", "rect"].includes(name);
  const e = svg ? document.createElementNS("http://www.w3.org/2000/svg", name) : document.createElement(name);
  for (const [k, v] of Object.entries(eigenschaften || {})) {
    if (v == null || v === false) continue;
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v); else e.setAttribute(k, v === true ? "" : v);
  }
  e.append(...kinder.flat().filter((k) => k != null && k !== false));
  return e;
}

const SPORT = { bundesliga: "Bundesliga", epl: "Premier League", laliga: "La Liga", ucl: "Champions League", nfl: "NFL", nba: "NBA", ufc: "UFC", f1: "Formel 1" };
// Zweite Leiste: Auswahl in der Adresse -> Liga. Ohne Auswahl sind beide Ligen zu sehen
const LIGA = { bl1: ["bundesliga", "bl1"], bl2: ["bundesliga", "bl2"], epl1: ["epl", "epl"], elc: ["epl", "elc"], laliga1: ["laliga", "laliga"], laliga2: ["laliga", "laliga2"] };
const NAME = { epl: "Premier League", elc: "Championship", laliga: "La Liga", laliga2: "La Liga 2" };
const suche = new URLSearchParams(location.search).get("liga") || "";
let sport = SPORT[suche] ? suche : LIGA[suche]?.[0] || "bundesliga", liga = LIGA[suche] ? suche : "", offen = (location.hash.match(/^#spiel-([a-z0-9-]+)$/) || [])[1] || null;
let daten = null;
const geladen = new Map(), verlauf = new Map();
const dateien = (s) => s === "epl" ? ["epl", "elc"] : s === "laliga" ? ["laliga", "laliga2"] : [s];
// Daten der Auswahl. Bei zwei Ligen werden die Spiele nach Anstoß gemischt
function auswahl() {
  const teile = dateien(sport).filter((d) => sport === "bundesliga" || !liga || LIGA[liga][1] === d).map((d) => geladen.get(d)).filter(Boolean);
  if (teile.length < 2) return teile[0] || null;
  const frueh = (k) => teile.map((t) => t[k]).filter(Boolean).sort((a, b) => Date.parse(a) - Date.parse(b))[0];
  return { stand: frueh("stand"), spaeter: frueh("spaeter"), ohne_werte: teile.reduce((n, t) => n + (t.ohne_werte || 0), 0), fehler: teile.filter((t) => t.fehler).map((t) => `${t.name}: ${t.fehler}`).join("; "),
    spiele: teile.flatMap((t) => t.spiele).sort((a, b) => Date.parse(a.anstoss) - Date.parse(b.anstoss)) };
}
const zwei = (s) => s.vorhersage.prozent.length === 2;
const ausgaenge = (s) => zwei(s) ? [AUSGANG[0], AUSGANG[2]] : AUSGANG;
const adresse = () => history.replaceState(null, "", location.pathname + (liga || sport !== "bundesliga" ? "?liga=" + (liga || sport) : "") + (offen ? "#spiel-" + offen : ""));

/* ---------- Übersicht ---------- */
function sichtbar(s) {
  return (!liga || s.liga === LIGA[liga][1]) && Date.now() < Date.parse(s.anstoss) + 150 * MINUTE;
}

// kampf: nur bei UFC, Angaben aus der Kampfkarte
function zeile(s, kampf) {
  const v = s.vorhersage, p = v.prozent, d = new Date(s.anstoss), laeuft = Date.now() >= d, auf = offen === String(s.id);
  const paarweise = zwei(s), mitte = Math.min(76, Math.max(24, p[0] + p[1] / 2));
  const ansage = paarweise ? `${s.heim.name} ${prozent(p[0], v.art)}, ${s.gast.name} ${prozent(p[1], v.art)}` : `Heimsieg ${prozent(p[0], v.art)}, Unentschieden ${prozent(p[1], v.art)}, Auswärtssieg ${prozent(p[2], v.art)}`;
  const stufen = ["niedrig", "mittel", "hoch"], n = stufen.indexOf(s.sicherheit.stufe);
  const stand = v.final ? `Final, berechnet ${v.minuten_vor_anpfiff} Minuten vor Anpfiff` : (laeuft ? "Letzter Stand, berechnet " : "Berechnet ") + wann(new Date(v.berechnet));
  return el("li", { class: "spiel" + (paarweise ? " zweiwege" : "") + (v.art === "ungefähr" ? " ungefaehr" : "") + (kampf?.haupt ? " haupt" : ""), id: "spiel-" + s.id },
    el("button", { type: "button", class: "zeile" + (sport === "ufc" ? " ohnelogo" : ""), "aria-expanded": String(auf), "aria-controls": "details-" + s.id, onclick: () => umschalten(s.id),
      "aria-label": `${s.heim.name} gegen ${s.gast.name}, ${kampf ? rang(kampf) : wann(d)}. ${ansage}. Sicherheit ${s.sicherheit.stufe}. ${stand}. Verlauf und Details` },
      sport !== "ufc" && (logo(s.heim.kurz) || el("span")),
      el("span", { class: "inhalt" }, kampf && klasse(kampf),
      el("span", { class: "paarung" }, el("span", { class: "team", title: s.heim.name }, s.heim.kurz), el("span", { class: "zeit" }, kampf ? "gegen" : laeuft ? "läuft seit " + F.uhr.format(d) : F.uhr.format(d) + " Uhr"), el("span", { class: "team", title: s.gast.name }, s.gast.kurz)),
      el("span", { class: "werte" }, el("span", {}, prozent(p[0], v.art)), !paarweise && el("span", { class: "mitte", style: `--x:${mitte}%`, title: "Unentschieden" }, prozent(p[1], v.art)), el("span", {}, prozent(p.at(-1), v.art))),
      el("span", { class: "balken" }, p.map((x, k) => el("i", { style: `flex:${x} 0 0;background:var(${ausgaenge(s)[k][1]})` }))),
      el("span", { class: "fuss" },
        el("span", { class: "stufe" }, el("b", {}, stufen.map((_, i) => el("i", { class: i <= n && "an" }))), "Sicherheit " + s.sicherheit.stufe),
        !s.markt && el("span", {}, "ohne Marktvergleich"),
        el("span", { class: v.final && "endwert" }, stand),
        el("span", { class: "oeffnen" }, auf ? "Schließen" : "Verlauf und Details"))),
      sport !== "ufc" && (logo(s.gast.kurz) || el("span"))),
    el("div", { class: "details", id: "details-" + s.id, hidden: !auf }));
}

function abschnitt(titel, text, spiele) {
  const tage = new Map();
  for (const s of spiele) { const k = F.key.format(new Date(s.anstoss)); tage.set(k, [...(tage.get(k) || []), s]); }
  return el("section", { class: "abschnitt" }, el("h2", {}, titel), el("p", {}, text),
    [...tage.values()].map((t) => { const d = new Date(t[0].anstoss);
      const st = sport !== "bundesliga" ? (dateien(sport).length > 1 && !liga ? dateien(sport).filter((l) => t.some((s) => s.liga === l)).map((l, i, a) => NAME[l] + (i < a.length - 1 ? "," : "")) : []) : [...new Set(t.map((s) => `${s.liga === "bl1" ? "1." : "2."} Liga, ${s.spieltag}. Spieltag`))].sort();
      return el("div", { class: "tag" }, el("h3", {}, `${F.wochentag.format(d)}, ${F.tag.format(d)} `, st.map((x) => el("span", {}, x + " "))), el("ul", { class: "spiele" }, t.map((s) => zeile(s)))); }));
}

function erklaerung(s) {
  return `Aus Sicht des ${sport === "ufc" ? "links genannten Kämpfers" : "Heimteams links"}: Grün ist der Sieg, ${zwei(s) ? "" : "Grau das Unentschieden, "}Rot die Niederlage.`;
}

/* ---------- UFC: eine Karte je Veranstaltung ---------- */
const rang = (k) => [k.haupt && "Main Event", k.titel, k.gewicht].filter(Boolean).join(", ");
const klasse = (k) => el("span", { class: "klasse" }, k.haupt && el("b", {}, "Main Event"), [k.titel, k.gewicht].filter(Boolean).join(", "));
const amTag = (e) => { const d = e.datum && new Date(e.datum + "T12:00:00Z"); return d ? `${F.wochentag.format(d)}, ${F.tag.format(d)} ${e.datum.slice(0, 4)}` : "Termin noch offen"; };

function kampf(k) {
  const s = daten.spiele.find((x) => x.id === k.id);
  return s ? zeile(s, k) : el("li", { class: "spiel zweiwege" + (k.haupt ? " haupt" : "") }, el("div", { class: "zeile ohnelogo" }, el("span", { class: "inhalt" }, klasse(k),
    el("span", { class: "paarung" }, el("span", { class: "team" }, k.heim), el("span", { class: "zeit" }, "gegen"), el("span", { class: "team" }, k.gast)),
    el("span", { class: "balken leer" }), el("span", { class: "fuss" }, el("span", {}, "Noch keine Quoten von mindestens drei Anbietern")))));
}

function ufc() {
  const alle = daten.events || [], mit = alle.filter((e) => e.kaempfe.length), ohne = alle.filter((e) => !e.kaempfe.length), teile = [];
  if (!alle.length) return [el("section", { class: "abschnitt" }, el("h2", {}, "Kampfkarten nicht verfügbar"), el("p", {}, "Die Liste der Veranstaltungen konnte noch nicht geladen werden. Der nächste Versuch läuft automatisch."))];
  if (daten.spiele[0]) teile.push(el("p", { class: "vorab" }, erklaerung(daten.spiele[0]) + " Werte mit „ca.“ sind auf 5 % gerundet, weil sich bis zum Kampf noch viel ändern kann."));
  for (const e of mit) {
    const beginn = e.kaempfe[0].haupt && e.kaempfe[0].beginn;
    teile.push(el("section", { class: "abschnitt" }, el("h2", {}, e.name),
      el("p", {}, `${amTag(e)}, ${e.ort}.` + (beginn ? ` Main Event in Deutschland ungefähr ${wann(new Date(beginn))}.` : "")),
      el("div", { class: "tag" }, el("h3", {}, e.karte === "main" ? "Main Card" : "Bisher angekündigte Kämpfe ", e.karte !== "main" && el("span", {}, "Die Main Card steht noch nicht fest.")),
        el("ul", { class: "spiele" }, e.kaempfe.map(kampf)))));
  }
  if (ohne.length) teile.push(el("section", { class: "abschnitt" }, el("h2", {}, "Weitere geplante Veranstaltungen"), el("p", {}, "Hier sind noch keine Kämpfe bekannt."),
    el("ul", { class: "feld termine" }, ohne.map((e) => el("li", {}, el("b", {}, e.name), el("span", {}, `${amTag(e)}, ${e.ort}`))))));
  teile.push(el("p", { class: "leise" }, "Veranstaltungen und Kampfkarten: ", el("a", { href: "https://en.wikipedia.org/wiki/List_of_UFC_events", rel: "noopener noreferrer" }, "englische Wikipedia"), " (CC BY-SA 4.0). Karten ändern sich oft noch kurzfristig."));
  return teile;
}

function rennen(titel, text, r) {
  return el("section", { class: "abschnitt" }, el("h2", {}, titel), el("p", {}, text),
    el("ol", { class: "feld" }, r.fahrer.map((f) => el("li", { class: f.fahrer === r.sieger && "sieger" }, logo(f.team) || el("span"),
      el("span", { class: "fahrer" }, el("b", {}, f.fahrer), el("span", {}, f.team + (f.fahrer === r.sieger ? ", hat gewonnen" : ""))),
      el("span", { class: "strich" }, el("i", { style: `width:${Math.max(.5, 100 * f.p)}%` })), el("span", { class: "wert" }, prozent(100 * f.p, "genau"))))));
}

function formel1() {
  const n = daten.naechstes, l = daten.letztes, t = daten.test, teile = [], tag = (d) => F.tag.format(new Date(d + "T12:00:00Z")) + " " + d.slice(0, 4);
  if (n?.fahrer) teile.push(rennen("Nächstes Rennen: " + n.name, `${n.anstoss ? wann(new Date(n.anstoss)) : tag(n.tag)}. Wahrscheinlichkeit für den Rennsieg, ohne Kenntnis des Qualifyings.`, n));
  else teile.push(el("section", { class: "abschnitt" }, el("h2", {}, n ? `Nächstes Rennen: ${n.name}` : "Zurzeit ist kein Rennen angesetzt"),
    el("p", {}, n ? `Am ${tag(n.tag)}. Die Vorhersage erscheint ab 21 Tage vorher, sobald das Fahrerfeld bekannt ist.` : "Die Saison ist beendet und der neue Rennkalender in der Datenquelle noch nicht verfügbar. Sobald er da ist, erscheint hier die Vorhersage.")));
  teile.push(el("p", { class: "hinweis" }, "Für die Formel 1 gibt es keine kostenlosen Quoten. Die Prozente stammen nur vom eigenen Modell und haben immer die Sicherheit niedrig." +
    (t ? ` Im Test an ${t.spiele} Rennen (${t.saison}) lag es klar besser als gleiche Chancen für alle, überschätzte aber klare Favoriten.` : "")));
  if (l) teile.push(rennen("Zum Vergleich: " + l.name, `${tag(l.tag)}, gewonnen hat ${l.sieger}. So hätte das Modell vor dem Rennen gerechnet, nachträglich berechnet mit dem damaligen Wissen.`, l));
  return teile;
}

// Logos: Datei site/logos/<gruppe>/<name>.webp, die Liste der vorhandenen steht in logos.js
const dateiname = (n) => n.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replaceAll("ß", "ss").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
function logo(name, gruppe = sport === "nfl" || sport === "nba" ? sport : sport === "f1" ? "f1" : "fussball") {
  const datei = dateiname(name);
  return LOGOS[gruppe]?.includes(datei) ? el("span", { class: `logo ${gruppe}` }, el("img", { src: `logos/${gruppe}/${datei}.webp?v=${LOGO_STAND[gruppe]}`, alt: "" })) : null;
}

// Die Markierungen der beiden Leisten gleiten zur Auswahl
function markieren(gleiten = true) {
  for (const leiste of document.querySelectorAll(".sportarten, .filter:not([hidden])")) {
    const m = leiste.querySelector(".marke"), b = leiste.querySelector("[aria-pressed=true]");
    m.classList.toggle("gleitet", gleiten && m.offsetWidth > 0);      // beim ersten Zeigen ohne Bewegung
    m.style.width = b.offsetWidth + "px"; m.style.transform = `translateX(${b.offsetLeft}px)`;
  }
}

function zeichnen() {
  for (const b of document.querySelectorAll("[data-sport]")) b.setAttribute("aria-pressed", String(b.dataset.sport === sport));
  for (const b of document.querySelectorAll(".filter button")) b.setAttribute("aria-pressed", String(b.dataset.liga === liga));
  for (const f of document.querySelectorAll(".filter")) f.hidden = f.dataset.gruppe !== sport;
  markieren();
  if (!daten) return;
  const fokus = document.activeElement?.closest?.(".spiel")?.id, s = (daten.spiele || []).filter(sichtbar);
  const genau = s.filter((x) => x.vorhersage.art === "genau"), ungefaehr = s.filter((x) => x.vorhersage.art !== "genau");
  const stand = daten.stand && new Date(daten.stand), alt = stand && Date.now() - stand > 26 * 60 * MINUTE, teile = [];
  document.getElementById("stand").textContent = stand ? "Letzte Aktualisierung: " + wann(stand) : "Noch keine Aktualisierung";
  if (alt) teile.push(el("p", { class: "hinweis" }, `Die Vorhersagen sind älter als ein Tag. Die letzte Aktualisierung war ${wann(stand)}.`));
  if (sport !== "bundesliga" && daten.fehler) teile.push(el("p", { class: "hinweis" }, `Beim letzten Abruf gab es ein Problem: ${daten.fehler}. Gezeigt werden die letzten verfügbaren Werte.`));
  if (sport === "f1") teile.push(...formel1());
  else if (sport === "ufc") teile.push(...ufc());
  else if (!s.length) teile.push(el("section", { class: "abschnitt" }, el("h2", {}, daten.ohne_werte ? "Noch keine Quoten" : "Keine Spiele in den nächsten 21 Tagen"), el("p", {}, daten.ohne_werte ? `${daten.ohne_werte} ${daten.ohne_werte === 1 ? "Termin steht" : "Termine stehen"} an, aber es gibt noch keine Quoten von mindestens drei Anbietern.` : daten.spaeter ? `Der nächste Termin ist am ${F.wochentag.format(new Date(daten.spaeter))}, ${F.tag.format(new Date(daten.spaeter))}. Vorhersagen erscheinen ab 21 Tage vorher.` : "Sobald wieder etwas ansteht, erscheint es hier automatisch.")));
  else {
    const n = ungefaehr[0];
    if (genau.length) teile.push(abschnitt("Die nächsten 7 Tage", "Genaue Werte. " + erklaerung(genau[0]), genau));
    if (n) teile.push(abschnitt(genau.length ? "In 8 bis 21 Tagen" : `Weiter geht es am ${F.wochentag.format(new Date(n.anstoss))}, ${F.tag.format(new Date(n.anstoss))}`,
      (genau.length ? "" : `In den nächsten 7 Tagen ist kein Spiel. `) + "Ungefähre Werte, auf 5 % gerundet. Bis zum Beginn kann sich noch viel ändern." + (genau.length ? "" : " " + erklaerung(n)), ungefaehr));
  }
  if (s.length && daten.ohne_werte && sport !== "ufc") teile.push(el("p", { class: "leise" }, `Für ${daten.ohne_werte} weitere ${daten.ohne_werte === 1 ? "Begegnung" : "Begegnungen"} gibt es noch keine Quoten von mindestens drei Anbietern.`));
  document.getElementById("inhalt").replaceChildren(...teile);
  if (offen) details(offen);
  if (fokus) document.querySelector(`#${fokus} .zeile`)?.focus({ preventScroll: true });
}

function umschalten(nr) {
  const id = String(nr);
  offen = offen === id ? null : id;
  adresse();
  const oben = document.getElementById("spiel-" + id).getBoundingClientRect().top;
  zeichnen();
  (getComputedStyle(document.body).overflowY === "auto" ? document.body : window).scrollBy({ top: document.getElementById("spiel-" + id).getBoundingClientRect().top - oben, behavior: "instant" });
}

/* ---------- Details ---------- */
function tabelle(kopf, zeilen, haupt) {
  return el("div", { class: "rollen" }, el("table", {}, kopf && el("thead", {}, el("tr", {}, kopf.map((k) => el("th", { scope: "col" }, k)))),
    el("tbody", {}, zeilen.map((z, i) => el("tr", { class: haupt === i && "haupt" }, z.map((x, j) => el(j ? "td" : "th", j ? {} : { scope: "row" }, x ?? "nicht verfügbar")))))));
}

async function details(id) {
  const s = (daten.spiele || []).find((x) => String(x.id) === id), ziel = document.getElementById("details-" + id);
  if (!s || !ziel) return;
  const [h, g] = s.teams || [], v = s.vorhersage, art = v.art, m = s.markt, namen = zwei(s) ? [`Sieg ${s.heim.kurz}`, `Sieg ${s.gast.kurz}`] : [`Sieg ${s.heim.kurz}`, "Unentschieden", `Sieg ${s.gast.kurz}`];
  const graph = el("div", { class: "graph" }, el("p", { class: "leise" }, "Verlauf wird geladen."));
  const form = (t) => t?.form?.length ? el("span", { class: "form" }, t.form.map((f) => el("span", { title: { S: "Sieg", U: "Unentschieden", N: "Niederlage" }[f] }, f))) : null;
  const paar = (t, a, b) => t && t[a] != null ? `${zahl(t[a])} : ${zahl(t[b])}` : null;
  const ruhe = (n) => n == null ? null : n === 1 ? "1 Tag" : n + " Tage";
  const bilanz = (t) => t && `${t.bilanz[0]} : ${t.bilanz[1]}` + (t.bilanz[2] ? ` (${t.bilanz[2]} unentschieden)` : "");
  const plus = (x) => x == null ? null : (x > 0 ? "+" : "") + zahl(x);
  const zeilen = sport === "nfl" ? [["Siege : Niederlagen", bilanz(h), bilanz(g)], ["Punktabstand pro Spiel", plus(h?.abstand), plus(g?.abstand)], ["Letzte fünf Spiele, neuestes rechts", form(h), form(g)]] : [
      ["Erwartete Tore in diesem Spiel", s.erwartete_tore && zahl(s.erwartete_tore[0]), s.erwartete_tore && zahl(s.erwartete_tore[1])],
      ["Tore : Gegentore pro Spiel", paar(h, "tore", "gegentore"), paar(g, "tore", "gegentore")],
      ["davon zu Hause", paar(h, "tore_heim", "gegentore_heim"), paar(g, "tore_heim", "gegentore_heim")],
      ["davon auswärts", paar(h, "tore_ausw", "gegentore_ausw"), paar(g, "tore_ausw", "gegentore_ausw")],
      ["xG : zugelassene xG pro Spiel", paar(h, "xg", "xg_gegen"), paar(g, "xg", "xg_gegen")],
      ["Letzte fünf Spiele, neuestes rechts", form(h), form(g)],
      ...(s.ruhetage ? [["Tage seit dem letzten Ligaspiel", ruhe(s.ruhetage[0]), ruhe(s.ruhetage[1])]] : [])];
  ziel.replaceChildren(...[
    el("h4", {}, "Verlauf der Wahrscheinlichkeiten"), graph,
    el("div", { class: "zwei" },
      el("div", {}, el("h4", {}, "Worauf die Prozente beruhen"), el("ul", {}, s.gruende.map((x) => el("li", {}, x)))),
      el("div", {}, el("h4", {}, `Sicherheit ${s.sicherheit.stufe}`), el("ul", {}, s.sicherheit.gruende.map((x) => el("li", {}, x))))),
    el("h4", {}, "Markt und eigenes Modell"),
    tabelle(["", "Angezeigt", "Markt", "Eigenes Modell", "Mittlere Quote"], namen.map((n, i) => [n, prozent(v.prozent[i], art), m ? prozent(m.prozent[i], art) : "–", s.modell ? prozent(s.modell[i], art) : "–", m?.quote ? zahl(m.quote[i], 2) : "–"])),
    el("p", { class: "leise", style: "margin-top:.6rem" }, m?.stand ? `Markt: ${m.anbieter} Anbieter ohne Marge, ${m.quelle}, Stand ${wann(new Date(m.stand))}. Die mittlere Quote enthält die Marge noch.` : "Aktuelle Quoten sind nicht verfügbar."),
    s.teams && el("h4", {}, "Zahlen dieser Saison"),
    s.teams && tabelle(["", s.heim.kurz, s.gast.kurz], zeilen),
    s.ausfaelle && el("h4", {}, "Bekannte Ausfälle"),
    !s.ausfaelle ? el("p", { class: "leise", style: "margin-top:1.5rem" }, "Ausfälle werden für diese Liga nicht erfasst. In den Quoten sind bekannte Ausfälle in der Regel schon enthalten.") : s.ausfaelle.length ? el("ul", {}, s.ausfaelle.map((a) => el("li", {}, `${a.spieler} (${a.team}): ${a.grund}, gemeldet am ${F.key.format(new Date(a.datum))}` + (a.rueckkehr ? `, Rückkehr voraussichtlich ${F.key.format(new Date(a.rueckkehr))}` : "") + ". ", /^https:\/\//.test(a.quelle) && el("a", { href: a.quelle, rel: "noreferrer" }, "Quelle")))) : el("p", { class: "leise" }, "Keine Ausfälle eingetragen. Die Liste wird von Hand gepflegt und ist nicht vollständig.")].filter(Boolean));
  try {
    if (!verlauf.has(id)) verlauf.set(id, (await hole(sport === "bundesliga" ? `daten/verlauf/${id}.json` : `daten/ligen/${s.liga}/${id}.json`)).punkte);
    if (graph.isConnected) verlaufsgraph(graph, verlauf.get(id), s, namen);
  } catch { graph.replaceChildren(el("p", {}, "Der Verlauf konnte nicht geladen werden. In fünf Minuten folgt ein neuer Versuch.")); }
}

/* ---------- Verlaufsgraph: Stufenlinien, weil ein Wert bis zur nächsten Berechnung gilt ---------- */
function verlaufsgraph(ziel, punkte, s, namen) {
  const P = punkte.map((p) => ({ ...p, t: Date.parse(p.zeit) })), letzter = P.length - 1, W = ausgaenge(s);
  const legende = el("dl", { class: "legende" }), ablesung = el("p", { class: "ablesung leise", "aria-live": "polite" });
  const werte = (zwei(s) ? [s.heim.kurz, s.gast.kurz] : [s.heim.kurz, "Unentschieden", s.gast.kurz]).map((n, k) => { const dd = el("dd"); legende.append(el("div", {}, el("dt", { style: `--f:var(${W[k][1]})` }, n), dd)); return dd; });
  const B = Math.max(280, ziel.clientWidth - 32), H = B < 500 ? 220 : 280, L = 44, R = 14, O = 10, U = 28;
  let t0 = P[0].t, t1 = P[letzter].t; if (t1 - t0 < 36e5) { t0 -= 18e5; t1 += 18e5; }
  const x = (t) => L + (t - t0) / (t1 - t0) * (B - L - R), y = (v) => O + (100 - v) / 100 * (H - O - U);
  const svg = el("svg", { viewBox: `0 0 ${B} ${H}`, role: "img", tabindex: "0", "aria-label": `Verlauf mit ${P.length} ${P.length === 1 ? "Berechnung" : "Berechnungen"}. Mit den Pfeiltasten einzelne Zeitpunkte ablesen.` });
  for (const v of [0, 25, 50, 75, 100]) svg.append(el("line", { class: "gitter", x1: L, x2: B - R, y1: y(v), y2: y(v) }), el("text", { class: "achse", x: L - 8, y: y(v) + 4, "text-anchor": "end" }, v + " %"));
  const kurz = t1 - t0 < 2 * TAG, n = Math.min(B < 500 ? 3 : 6, kurz ? 4 : Math.max(2, Math.round((t1 - t0) / TAG) + 1)), gesehen = new Set();
  for (let i = 0; i < n; i++) {
    const t = t0 + (t1 - t0) * i / (n - 1), text = kurz ? `${F.uhr.format(t)} Uhr` : F.kurz.format(t);
    if (!gesehen.has(text)) svg.append(el("text", { class: "achse", x: x(t), y: H - 8, "text-anchor": i ? (i === n - 1 ? "end" : "middle") : "start" }, text)); gesehen.add(text);
  }
  W.forEach(([, f], k) => {
    if (P.length > 1) svg.append(el("path", { fill: "none", stroke: `var(${f})`, "stroke-width": 2, "stroke-linejoin": "round", d: P.map((p, i) => i ? `H${x(p.t).toFixed(1)}V${y(p.prozent[k]).toFixed(1)}` : `M${x(p.t).toFixed(1)} ${y(p.prozent[k]).toFixed(1)}`).join("") }));
    if (P.every((p, i) => !i || x(p.t) - x(P[i - 1].t) >= 12)) P.forEach((p) => p.final || svg.append(el("circle", { cx: x(p.t), cy: y(p.prozent[k]), r: 4, fill: `var(${f})`, stroke: "var(--flaeche)", "stroke-width": 2 })));
  });
  P.forEach((p) => { if (!p.final) return;
    W.forEach(([, f], k) => svg.append(el("circle", { cx: x(p.t), cy: y(p.prozent[k]), r: 6, fill: "var(--flaeche)", stroke: `var(${f})`, "stroke-width": 3 })));
    svg.append(el("text", { class: "achse", x: x(p.t) + 6, y: O + 10, "text-anchor": "end", style: "font-weight:650;fill:var(--tinte)" }, "Endwert")); });
  const faden = el("line", { class: "faden", y1: O, y2: H - U, visibility: "hidden" }), marken = W.map(([, f]) => el("circle", { r: 5, fill: `var(${f})`, stroke: "var(--flaeche)", "stroke-width": 2, visibility: "hidden" }));
  svg.append(faden, ...marken);
  let wahl = letzter;
  const zeige = (i, aktiv) => {
    wahl = Math.max(0, Math.min(letzter, i)); const p = P[wahl];
    werte.forEach((dd, k) => { dd.textContent = prozent(p.prozent[k], p.art); });
    ablesung.textContent = `${aktiv ? "" : p.final ? "" : "Zuletzt berechnet: "}${wann(new Date(p.t))}${p.final ? ", Endwert" : ""}${p.art === "ungefähr" ? ", ungefähr" : ""}`;
    faden.setAttribute("x1", x(p.t)); faden.setAttribute("x2", x(p.t)); faden.setAttribute("visibility", aktiv ? "visible" : "hidden");
    marken.forEach((c, k) => { c.setAttribute("cx", x(p.t)); c.setAttribute("cy", y(p.prozent[k])); c.setAttribute("visibility", aktiv ? "visible" : "hidden"); });
  };
  const maus = (e) => { const r = svg.getBoundingClientRect(), q = (e.clientX - r.left) * B / r.width; let b = 0; P.forEach((p, i) => { if (Math.abs(x(p.t) - q) < Math.abs(x(P[b].t) - q)) b = i; }); zeige(b, true); };
  svg.addEventListener("pointermove", maus); svg.addEventListener("pointerdown", maus);
  svg.addEventListener("pointerleave", (e) => { if (e.pointerType === "mouse") zeige(letzter, false); });
  svg.addEventListener("keydown", (e) => { const d = { ArrowLeft: -1, ArrowRight: 1, Home: -1e9, End: 1e9 }[e.key]; if (d) { e.preventDefault(); zeige(wahl + d, true); } });
  svg.addEventListener("blur", () => zeige(letzter, false));
  zeige(letzter, false);
  ziel.replaceChildren(legende, ablesung, svg,
    P.length === 1 ? el("p", { class: "leise", style: "margin:.5rem 0 0" }, "Bisher gibt es eine Berechnung. Die Linien entstehen mit den nächsten.") : "",
    el("details", {}, el("summary", {}, P.length === 1 ? "Als Tabelle" : `Alle ${P.length} Berechnungen als Tabelle`), tabelle(["Zeitpunkt", ...namen], [...P].reverse().map((p) => [wann(new Date(p.t)) + (p.final ? ", Endwert" : ""), ...p.prozent.map((v) => prozent(v, p.art))]))));
}

/* ---------- Laden ---------- */
async function hole(pfad) {
  const a = await fetch(pfad, { cache: "no-cache" });
  if (!a.ok) throw new Error(a.status);
  return a.json();
}
async function laden() {
  const fuer = sport;
  try {
    const namen = dateien(fuer), neu = await Promise.allSettled(namen.map((d) => hole(d === "bundesliga" ? "daten/spiele.json" : `daten/ligen/${d}.json`)));
    neu.forEach((n, i) => { if (n.status !== "fulfilled") return; if (geladen.get(namen[i])?.stand !== n.value.stand) verlauf.clear(); geladen.set(namen[i], n.value); });
    if (fuer !== sport) return;      // inzwischen wurde die Liga gewechselt
    daten = auswahl(); if (daten) zeichnen();
    if (neu.some((n) => n.status !== "fulfilled")) throw new Error("unvollständig");
  } catch {
    if (fuer !== sport) return;
    document.getElementById("stand").textContent = daten ? "Aktualisierung fehlgeschlagen. Angezeigt wird der Stand " + wann(new Date(daten.stand)) + "." : "Die Vorhersagen konnten nicht geladen werden. In fünf Minuten folgt ein neuer Versuch.";
  }
}
for (const f of document.querySelectorAll(".filter")) f.addEventListener("click", (e) => {
  const b = e.target.closest("button"); if (!b) return;
  liga = b.dataset.liga; daten = auswahl(); adresse(); zeichnen();
});
document.getElementById("sportarten").addEventListener("click", (e) => {
  const b = e.target.closest("button"); if (!b || b.dataset.sport === sport) return;
  sport = b.dataset.sport; liga = ""; offen = null; daten = auswahl(); adresse();
  if (!daten) { document.getElementById("inhalt").replaceChildren(); document.getElementById("stand").textContent = "Vorhersagen werden geladen."; }
  b.scrollIntoView({ block: "nearest", inline: "center" }); zeichnen(); laden();
});
let breite = innerWidth;
{ const r = new ResizeObserver(() => markieren(false)); for (const l of document.querySelectorAll(".sportarten, .filter")) r.observe(l.querySelector("button")); }      // andere Schriftgröße oder nachgeladene Schrift
addEventListener("resize", () => { markieren(false); if (innerWidth !== breite) { breite = innerWidth; if (offen) details(offen); } });
zeichnen();
document.querySelector(`[data-sport="${sport}"]`).scrollIntoView({ block: "nearest", inline: "center" });
laden().then(() => { if (offen) document.getElementById("spiel-" + offen)?.scrollIntoView(); });
setInterval(laden, 5 * MINUTE);
