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

const SPORT = { bundesliga: "Bundesliga", epl: "Premier League", laliga: "La Liga", ucl: "Champions League", nfl: "NFL", nba: "NBA", ufc: "UFC", f1: "Formel 1", transfers: "Transfer-News", rechner: "Payout-Rechner", live: "Live-Spiele", bilanz: "Trefferbilanz", start: "Startseite" };
// Zweite Leiste: Auswahl in der Adresse -> Liga. Ohne Auswahl sind beide Ligen zu sehen
const LIGA = { bl1: ["bundesliga", "bl1"], bl2: ["bundesliga", "bl2"], epl1: ["epl", "epl"], elc: ["epl", "elc"], laliga1: ["laliga", "laliga"], laliga2: ["laliga", "laliga2"],
  tnba: ["transfers", "nba"], tnfl: ["transfers", "nfl"], tf1: ["transfers", "f1"] };
const NAME = { bl1: "Bundesliga", bl2: "2. Bundesliga", nfl: "NFL", epl: "Premier League", elc: "Championship", laliga: "La Liga", laliga2: "La Liga 2" };
const BEREICHE = ["start", "live", "bilanz", "transfers", "rechner"];      // alles andere gehört zu den Wettwahrscheinlichkeiten
let sport = "start", liga = "", offen = null, daten = null, art = "geruechte";      // art: zweite Leiste der Transfer-News
function ausAdresse(neuGeladen) {
  const q = new URLSearchParams(location.search), suche = q.get("liga") || "start";
  sport = SPORT[suche] ? suche : LIGA[suche]?.[0] || "start"; offen = null;
  liga = LIGA[suche] && !neuGeladen ? suche : ""; art = q.get("art") === "vollzogen" && !neuGeladen ? "vollzogen" : "geruechte";
}
const geladen = new Map(), verlauf = new Map();
const dateien = (s) => s === "epl" ? ["epl", "elc"] : s === "laliga" ? ["laliga", "laliga2"] : s === "rechner" ? ["bundesliga", "epl", "elc", "laliga", "laliga2", "nfl"] : s === "live" ? ["bundesliga", "epl", "elc", "laliga", "laliga2", "ucl", "nfl", "nba", "ufc"] : s === "start" ? [...dateien("live"), "transfers", "bilanz"] : [s];
const pfad = (d) => d === "bundesliga" ? "daten/spiele.json" : d === "transfers" || d === "bilanz" ? `daten/${d}.json` : `daten/ligen/${d}.json`;
// Daten der Auswahl. Bei zwei Ligen werden die Spiele nach Anstoß gemischt
function auswahl() {
  const teile = dateien(sport).filter((d) => dateien(sport).length < 2 || !liga || LIGA[liga][1] === d).map((d) => geladen.get(d)).filter(Boolean);
  if (teile.length < 2) return teile[0] || null;
  const frueh = (k) => teile.map((t) => t[k]).filter(Boolean).sort((a, b) => Date.parse(a) - Date.parse(b))[0];
  return { stand: frueh("stand"), spaeter: frueh("spaeter"), ohne_werte: teile.reduce((n, t) => n + (t.ohne_werte || 0), 0), fehler: teile.filter((t) => t.fehler).map((t) => `${t.name}: ${t.fehler}`).join("; "),
    spiele: teile.flatMap((t) => t.spiele).sort((a, b) => Date.parse(a.anstoss) - Date.parse(b.anstoss)) };
}
const zwei = (s) => s.vorhersage.prozent.length === 2;
const ausgaenge = (s) => zwei(s) ? [AUSGANG[0], AUSGANG[2]] : AUSGANG;
const adresse = (neu) => history[neu ? "pushState" : "replaceState"](null, "", location.pathname + (sport === "start" ? "" : "?liga=" + (liga || sport)) + (sport === "transfers" && art === "vollzogen" ? "&art=vollzogen" : ""));
const nachOben = () => { for (const x of [window, document.body]) x.scrollTo({ top: 0, behavior: "instant" }); };

// Das wahrscheinlichere Team steht immer links in Grün. Liegt das Auswärtsteam vorn, werden alle Paare gespiegelt
function dreh(s) {
  const p = s.vorhersage.prozent; if (p.at(-1) <= p[0]) return s;
  const um = (l) => l && [...l].reverse();
  return { ...s, gedreht: true, heim: s.gast, gast: s.heim, vorhersage: { ...s.vorhersage, prozent: um(p) }, modell: um(s.modell), markt: s.markt && { ...s.markt, prozent: um(s.markt.prozent), quote: um(s.markt.quote) },
    erwartete_tore: um(s.erwartete_tore), teams: um(s.teams), ruhetage: um(s.ruhetage) };
}

/* ---------- Übersicht ---------- */
function sichtbar(s) {
  return (!liga || s.liga === LIGA[liga][1]) && Date.now() < Date.parse(s.anstoss) + 150 * MINUTE;
}

// kampf: nur bei UFC, Angaben aus der Kampfkarte
function zeile(roh, kampf) {
  const s = dreh(roh), daheim = kampf ? null : s.gedreht ? "gast" : "heim", heimrecht = (k) => k === daheim && el("small", {}, "Heim");
  const v = s.vorhersage, p = v.prozent, d = new Date(s.anstoss), laeuft = Date.now() >= d, auf = offen === String(s.id);
  const paarweise = zwei(s), mitte = Math.min(76, Math.max(24, p[0] + p[1] / 2));
  const ansage = paarweise ? `${s.heim.name} ${prozent(p[0], v.art)}, ${s.gast.name} ${prozent(p[1], v.art)}` : `Sieg ${s.heim.name} ${prozent(p[0], v.art)}, Unentschieden ${prozent(p[1], v.art)}, Sieg ${s.gast.name} ${prozent(p[2], v.art)}`;
  const stufen = ["niedrig", "mittel", "hoch"], n = stufen.indexOf(s.sicherheit.stufe);
  const stand = v.final ? `Final, berechnet ${v.minuten_vor_anpfiff} Minuten vor Anpfiff` : (laeuft ? "Letzter Stand, berechnet " : "Berechnet ") + wann(new Date(v.berechnet));
  return el("li", { class: "spiel" + (paarweise ? " zweiwege" : "") + (v.art === "ungefähr" ? " ungefaehr" : "") + (kampf?.haupt ? " haupt" : ""), id: "spiel-" + s.id },
    el("button", { type: "button", class: "zeile", "aria-expanded": String(auf), "aria-controls": "details-" + s.id, onclick: () => umschalten(s.id),
      "aria-label": `${s.heim.name} gegen ${s.gast.name}, ${kampf ? rang(kampf) : wann(d)}. ${ansage}. Sicherheit ${s.sicherheit.stufe}. ${stand}. Verlauf und Details` },
      kampf ? portraet(s.heim.name) : logo(s.heim.kurz) || el("span"),
      el("span", { class: "inhalt" }, kampf && klasse(kampf),
      el("span", { class: "paarung" }, el("span", { class: "team", title: s.heim.name }, s.heim.kurz, heimrecht("heim")), el("span", { class: "zeit" }, kampf ? "gegen" : laeuft ? "läuft seit " + F.uhr.format(d) : F.uhr.format(d) + " Uhr"), el("span", { class: "team", title: s.gast.name }, s.gast.kurz, heimrecht("gast"))),
      el("span", { class: "werte" }, el("span", {}, prozent(p[0], v.art)), !paarweise && el("span", { class: "mitte", style: `--x:${mitte}%`, title: "Unentschieden" }, prozent(p[1], v.art)), el("span", {}, prozent(p.at(-1), v.art))),
      el("span", { class: "balken" }, p.map((x, k) => el("i", { style: `flex:${x} 0 0;background:var(${ausgaenge(s)[k][1]})` }))),
      el("span", { class: "fuss" },
        el("span", { class: "stufe" }, el("b", {}, stufen.map((_, i) => el("i", { class: i <= n && "an" }))), "Sicherheit " + s.sicherheit.stufe),
        !s.markt && el("span", {}, "ohne Marktvergleich"),
        el("span", { class: v.final && "endwert" }, stand),
        el("span", { class: "oeffnen" }, auf ? "Schließen" : "Verlauf und Details"))),
      kampf ? portraet(s.gast.name) : logo(s.gast.kurz) || el("span")),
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
  return `Links in Grün steht immer ${sport === "ufc" ? "der wahrscheinlichere Sieger" : "das Team mit der höheren Siegchance"}, rechts in Rot ${sport === "ufc" ? "der andere Kämpfer" : "das andere"}.${zwei(s) ? "" : " Grau ist das Unentschieden."}`;
}

/* ---------- UFC: eine Karte je Veranstaltung ---------- */
const rang = (k) => [k.haupt && "Main Event", k.titel, k.gewicht].filter(Boolean).join(", ");
const klasse = (k) => el("span", { class: "klasse" }, k.haupt && el("b", {}, "Main Event"), [k.titel, k.gewicht].filter(Boolean).join(", "));
const amTag = (e) => { const d = e.datum && new Date(e.datum + "T12:00:00Z"); return d ? `${F.wochentag.format(d)}, ${F.tag.format(d)} ${e.datum.slice(0, 4)}` : "Termin noch offen"; };

// Freigestelltes Foto wie auf einer Fight Card, ohne freies Foto ein neutraler Umriss
const portraet = (name) => { const d = dateiname(name), da = LOGOS.ufc.includes(d); return el("span", { class: "person" + (da ? "" : " umriss") }, el("img", { src: `logos/ufc/${da ? d : "umriss"}.webp?v=${LOGO_STAND.ufc}`, alt: "" })); };

function kampf(k) {
  const s = daten.spiele.find((x) => x.id === k.id);
  return s ? zeile(s, k) : el("li", { class: "spiel zweiwege" + (k.haupt ? " haupt" : "") }, el("div", { class: "zeile" }, portraet(k.heim), el("span", { class: "inhalt" }, klasse(k),
    el("span", { class: "paarung" }, el("span", { class: "team" }, k.heim), el("span", { class: "zeit" }, "gegen"), el("span", { class: "team" }, k.gast)),
    el("span", { class: "balken leer" }), el("span", { class: "fuss" }, el("span", {}, "Noch keine Quoten von mindestens drei Anbietern"))), portraet(k.gast)));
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
  teile.push(el("p", { class: "leise" }, "Veranstaltungen und Kampfkarten: ", el("a", { href: "https://en.wikipedia.org/wiki/List_of_UFC_events", rel: "noopener noreferrer" }, "englische Wikipedia"), " (CC BY-SA 4.0). Karten ändern sich oft noch kurzfristig. Fotos: Wikimedia Commons, freigestellt und zugeschnitten, ", el("a", { href: "bilder.html" }, "alle Bildnachweise"), ". Ein Umriss heißt: Es gibt kein frei nutzbares Foto."));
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
  for (const leiste of document.querySelectorAll(".sportarten:not([hidden]), .filter:not([hidden])")) {
    const m = leiste.querySelector(".marke"), b = leiste.querySelector("[aria-pressed=true]");
    if (!b) { m.classList.remove("gleitet"); m.style.width = "0"; continue; }      // Auswahl liegt in der anderen Leiste
    m.classList.toggle("gleitet", gleiten && m.offsetWidth > 0);      // beim ersten Zeigen ohne Bewegung
    m.style.width = b.offsetWidth + "px"; m.style.transform = `translateX(${b.offsetLeft}px)`;
  }
}

/* ---------- Transfer-News: nach Sportart, Gerüchte oder vollzogen ---------- */
const TNAME = { fussball: "Fußball", nba: "NBA", nfl: "NFL", f1: "Formel 1" };
const NACHRICHT = { fussball: "FussballTransfers.com", nba: "Hoops Rumors (englisch)", nfl: "Pro Football Rumors (englisch)", f1: "Motorsport-Total.com" };
const PROZENTE = {
  fussball: "Die Prozente zeigen, wie oft aus vergleichbaren Meldungen früherer Winter bis Fensterende ein Vereinswechsel wurde, egal wohin. Ohne Prozente bleiben Meldungen, die sich nicht genau einem Spieler zuordnen lassen.",
  nba: "Die Prozente zeigen, wie oft Spieler nach vergleichbaren Meldungen früherer Saisons bis zur Trade-Frist im Februar getauscht wurden, egal wohin.",
  nfl: "Prozente gibt es hier nicht, weil die Trade-Frist vorbei ist und eine getestete Trefferquote fehlt.",
  f1: "Prozente gibt es hier nicht, weil es für eine getestete Trefferquote zu wenige Fahrer- und Teamwechsel gibt." };
const extern = (href, attr, ...k) => el("a", { href, target: "_blank", rel: "noopener noreferrer", ...attr }, ...k);
const vereinslogo = (n, g) => n && logo(g === "f1" ? n : n.endsWith("Trail Blazers") ? "Trail Blazers" : n.split(" ").at(-1), g);
const wikilink = (titel, text) => el("a", { href: "https://en.wikipedia.org/wiki/" + encodeURIComponent(titel.replaceAll(" ", "_")), rel: "noopener noreferrer" }, text);

function meldungen(liste, tag) {
  const tage = new Map();
  for (const n of liste) { const k = n.zeit ? F.key.format(new Date(n.zeit)) : n.tag; tage.set(k, [...(tage.get(k) || []), n]); }
  return [...tage.values()].map((t) => { const d = new Date(t[0].zeit || t[0].tag + "T12:00:00Z"); return el("div", { class: "tag" }, el("h3", {}, `${F.wochentag.format(d)}, ${F.tag.format(d)}`),
    el("ul", { class: "feld meldungen" }, t.map((n) => el("li", { class: n.zeit ? "" : "ohnezeit" }, extern(n.link, {}, n.zeit && el("time", { datetime: n.zeit }, F.uhr.format(new Date(n.zeit))), el("b", {}, n.titel)),
      n.chancen?.length > 0 && el("ul", { class: "chancen" }, [...n.chancen].sort((a, b) => b[1] - a[1]).map(([name, p]) => el("li", { "aria-label": `${name}: ungefähr ${p} % Wechsel` }, el("span", {}, name), el("span", { class: "strich" }, el("i", { style: `width:${p}%` })), el("span", { class: "wert" }, prozent(p, "ungefähr")))))))) ); });
}

function wechselliste(liste, g) {
  return el("ul", { class: "feld wechsel" }, liste.map((w) => { const team = (n) => el("span", { class: "verein" }, vereinslogo(n, g), n);
    return el("li", {}, el("p", { class: "leise" }, w.tag ? `${w.art}, ${F.tag.format(new Date(w.tag + "T12:00:00Z"))}` : w.art), w.seiten
      ? el("div", { class: "seiten" }, w.seiten.map((s) => el("div", {}, team(s.team), el("span", { class: "leise" }, "bekommt "), s.erhaelt.join(", "))))
      : el("div", { class: "seiten" }, el("div", {}, el("b", {}, w.spieler), w.zu && team(w.zu), w.zu === w.von ? el("span", { class: "leise" }, "bleibt beim Team") : w.von ? el("span", { class: "leise" }, w.zu ? `vorher ${w.von}` : `verlässt ${w.von}`) : g === "f1" && el("span", { class: "leise" }, "neu als Stammfahrer")))); }));
}

function transfers() {
  const g = LIGA[liga]?.[1] || "fussball", d = daten.sport?.[g] || { geruechte: [], vollzogen: [] }, liste = d[art], teil = (h, text, ...k) => el("section", { class: "abschnitt" }, el("h2", {}, h), el("p", {}, text), ...k);
  if (art === "geruechte") {
    const zahlen = liste.some((n) => n.chancen.length);
    return [teil(`Gerüchte: ${TNAME[g]}`, liste.length ? `Schlagzeilen von ${NACHRICHT[g]}. ${zahlen || g === "nfl" || g === "f1" ? PROZENTE[g] : "Prozente gibt es nur im Winterfenster, weil die Trefferquote nur dafür getestet ist."}` : "In den letzten sieben Tagen gab es hier keine Wechselgerüchte. Neue erscheinen automatisch.", ...meldungen(liste)),
      zahlen && el("p", { class: "leise" }, "Die Trefferquote ist auf 5 % gerundet und beruht nur auf Wortlaut und Zahl der Meldungen. ", el("a", { href: "info.html#transfers" }, "So wird sie berechnet"))].filter(Boolean);
  }
  const zeitraum = { fussball: "Als offiziell gemeldete Wechsel der letzten 30 Tage, Schlagzeilen von FussballTransfers.com.", nba: "Trades, Verträge und Entlassungen der letzten 30 Tage.", nfl: "Trades dieser Saison. Bis zum Start des neuen Ligajahrs im März sind keine weiteren erlaubt.", f1: "Fahrer, die zur neuen Saison das Team wechseln oder neu dazukommen." }[g];
  const aus = [teil(`Vollzogen: ${TNAME[g]}`, liste.length ? zeitraum : "Zurzeit sind keine vollzogenen Wechsel verfügbar. Neue erscheinen automatisch.",
    ...(g === "fussball" ? meldungen(liste) : liste.length ? [wechselliste(liste, g), el("p", { class: "leise quelle" }, "Quelle: ", wikilink(daten.titel?.[g] || TNAME[g], "englische Wikipedia"), " (CC BY-SA 4.0), übersetzt und gekürzt.")] : []))];
  if (d.meldungen?.length) aus.push(teil("Weitere vollzogene Wechsel", `Verpflichtungen und Entlassungen der letzten sieben Tage, Schlagzeilen von ${NACHRICHT[g]}.`, ...meldungen(d.meldungen)));
  return aus;
}

/* ---------- Payout-Rechner: rechnet nur im Browser, nichts wird gespeichert ---------- */
const einsatz = el("input", { type: "text", inputmode: "decimal", id: "einsatz", autocomplete: "off", value: "10", oninput: () => rechne() });
const ergebnis = el("div", { class: "ergebnis", "aria-live": "polite" });
const euro = (x) => x.toLocaleString("de-DE", { style: "currency", currency: "EUR" });
let gewaehlt = null, wette = null;
const betrag = (t) => { const r = t.replace(/[\s€]/g, ""), x = Number(/^\d{1,3}(\.\d{3})+(,\d*)?$/.test(r) ? r.replaceAll(".", "").replace(",", ".") : r.replace(",", ".")); return r && x > 0 && x <= 1e6 ? Math.round(100 * x) / 100 : null; };

function ereignisse(spiele) {
  return spiele.filter((s) => Date.now() < Date.parse(s.anstoss) && s.sicherheit.stufe === "hoch" && s.markt?.quote).map((s) => {
    const p = s.vorhersage.prozent, i = p.indexOf(Math.max(...p));
    return { s, i, p: p[i], quote: s.markt.quote[i], team: i ? s.gast : s.heim, marge: 1 - 1 / s.markt.quote.reduce((a, q) => a + 1 / q, 0) };
  }).filter((e) => e.p >= 50 && (zwei(e.s) || e.i !== 1)).sort((a, b) => b.p - a.p || Date.parse(a.s.anstoss) - Date.parse(b.s.anstoss));
}

function rechne() {
  const x = betrag(einsatz.value), art = wette.s.vorhersage.art;
  einsatz.setAttribute("aria-invalid", String(x == null));
  if (x == null) return ergebnis.replaceChildren(el("p", { class: "leise" }, "Gib einen Betrag zwischen 0,01 € und 1.000.000 € ein."));
  const aus = Math.round(100 * x * wette.quote) / 100, posten = (n, w, k) => el("div", { class: k }, el("dt", {}, n), el("dd", {}, w));
  ergebnis.replaceChildren(el("dl", {}, posten("Auszahlung, wenn es eintritt", euro(aus), "gross"), posten("Davon Gewinn", "+" + euro(aus - x), "plus"), posten("Verlust, wenn es nicht eintritt", "\u2212" + euro(x), "minus")),
    el("span", { class: "balken" }, el("i", { style: `flex:${wette.p} 0 0;background:var(--heim)` }), el("i", { style: `flex:${100 - wette.p} 0 0;background:var(--gast)` })),
    el("p", {}, `Tritt ein: ${prozent(wette.p, art)}. Tritt nicht ein: ${prozent(100 - wette.p, art)}.`),
    el("p", { class: "leise" }, `In der Quote stecken ${zahl(100 * wette.marge)}\u00a0% Marge der Anbieter. Auf Dauer verlierst du mit solchen Wetten deshalb im Schnitt Geld.`));
}

function rechner(spiele) {
  const liste = ereignisse(spiele);
  if (!liste.length) return [el("section", { class: "abschnitt" }, el("h2", {}, "Zurzeit kein passendes Ereignis"), el("p", {}, "Hier stehen Ausgänge ab 50 % mit der Sicherheit hoch, für die es aktuelle Quoten gibt. Sobald es welche gibt, erscheinen sie automatisch."))];
  wette = liste.find((e) => String(e.s.id) === gewaehlt) || liste[0]; gewaehlt = String(wette.s.id);
  const titel = (e) => `Sieg ${e.team.kurz}`, spiel = (e) => `${e.s.heim.kurz} gegen ${e.s.gast.kurz}`;
  rechne();
  return [el("section", { class: "abschnitt rechner" },
    el("div", { class: "kopfzeile" }, el("h2", {}, "Wahrscheinlichste Ereignisse"), el("p", {}, "Ausgänge ab 50 % mit der Sicherheit hoch: Markt und eigenes Modell sind sich einig. Sicher ist trotzdem keiner davon. Wähle ein Ereignis und gib deinen Betrag ein.")),
    el("div", { class: "karte" }, el("h3", {}, "Payout-Rechner"), el("p", { class: "wahl" }, el("b", {}, titel(wette)), el("span", {}, `${spiel(wette)}, ${wann(new Date(wette.s.anstoss))}`)),
      el("div", { class: "eingabe" }, el("label", { for: "einsatz" }, "Betrag in Euro"), einsatz, el("span", {}, "Quote ", el("b", {}, zahl(wette.quote, 2)))), ergebnis,
      el("p", { class: "leise" }, `Quote: Mittel aus ${wette.s.markt.anbieter} Anbietern, Stand ${wann(new Date(wette.s.markt.stand))}. Deine kann abweichen. Eine Wettsteuer ist nicht eingerechnet.`)),
    el("ul", { class: "feld ereignisse" }, liste.map((e) => el("li", {}, el("button", { type: "button", class: "ereignis", "data-id": e.s.id, "aria-pressed": String(e === wette), onclick: () => { gewaehlt = String(e.s.id); zeichnen(); if (innerWidth <= 736) document.querySelector(".karte").scrollIntoView({ block: "center", behavior: "smooth" }); } },
      logo(e.team.kurz, e.s.liga === "nfl" ? "nfl" : "fussball") || el("span"),
      el("span", { class: "was" }, el("b", {}, titel(e)), el("span", {}, `${spiel(e)}, ${wann(new Date(e.s.anstoss))}, ${NAME[e.s.liga]}`)),
      el("span", { class: "strich" }, el("i", { style: `width:${e.p}%` })),
      el("span", { class: "wert" }, prozent(e.p, e.s.vorhersage.art)), el("span", { class: "quote" }, "Quote ", el("b", {}, zahl(e.quote, 2))))))))];
}

function zeichnen() {
  const mitLeiste = !BEREICHE.includes(sport);
  document.getElementById("sportarten").hidden = !mitLeiste; document.getElementById("zurueck").hidden = sport === "start";
  document.documentElement.dataset.bereich = mitLeiste ? "wetten" : sport;
  document.documentElement.dataset.stadion = sport === "transfers" ? LIGA[liga]?.[1] || "fussball" : ["nfl", "nba", "ufc", "f1"].includes(sport) ? sport : "fussball";
  document.title = sport === "start" ? "Sportvorhersagen" : `${SPORT[sport]} | Sportvorhersagen`;
  for (const b of document.querySelectorAll("[data-sport]")) b.setAttribute("aria-pressed", String(b.dataset.sport === sport));
  for (const b of document.querySelectorAll(".filter button")) b.setAttribute("aria-pressed", String(b.dataset.art ? b.dataset.art === art : b.dataset.liga === liga));
  for (const f of document.querySelectorAll(".filter")) f.hidden = f.dataset.gruppe !== sport;
  markieren();
  if (sport === "start" || sport === "live") {
    document.getElementById("stand").textContent = sport === "live" && abgefragt ? `Spielstände abgefragt um ${F.uhr.format(abgefragt)} Uhr` : "";
    return document.getElementById("inhalt").replaceChildren(...(sport === "start" ? startseite() : live()));
  }
  if (!daten) return;
  const fokus = document.activeElement?.closest?.(".spiel")?.id, s = (daten.spiele || []).filter(sichtbar);
  const genau = s.filter((x) => x.vorhersage.art === "genau"), ungefaehr = s.filter((x) => x.vorhersage.art !== "genau");
  const stand = daten.stand && new Date(daten.stand), alt = stand && Date.now() - stand > 26 * 60 * MINUTE, teile = [];
  document.getElementById("stand").textContent = stand ? "Letzte Aktualisierung: " + wann(stand) : "Noch keine Aktualisierung";
  if (alt) teile.push(el("p", { class: "hinweis" }, `Die Vorhersagen sind älter als ein Tag. Die letzte Aktualisierung war ${wann(stand)}.`));
  if (sport !== "bundesliga" && sport !== "rechner" && daten.fehler) teile.push(el("p", { class: "hinweis" }, `Beim letzten Abruf gab es ein Problem: ${daten.fehler}. Gezeigt werden die letzten verfügbaren Werte.`));
  if (sport === "f1") teile.push(...formel1());
  else if (sport === "ufc") teile.push(...ufc());
  else if (sport === "transfers") teile.push(...transfers());
  else if (sport === "bilanz") teile.push(...bilanz());
  else if (sport === "rechner") teile.push(...rechner(s));
  else if (!s.length) teile.push(el("section", { class: "abschnitt" }, el("h2", {}, daten.ohne_werte ? "Noch keine Quoten" : "Keine Spiele in den nächsten 21 Tagen"), el("p", {}, daten.ohne_werte ? `${daten.ohne_werte} ${daten.ohne_werte === 1 ? "Termin steht" : "Termine stehen"} an, aber es gibt noch keine Quoten von mindestens drei Anbietern.` : daten.spaeter ? `Der nächste Termin ist am ${F.wochentag.format(new Date(daten.spaeter))}, ${F.tag.format(new Date(daten.spaeter))}. Vorhersagen erscheinen ab 21 Tage vorher.` : "Sobald wieder etwas ansteht, erscheint es hier automatisch.")));
  else {
    const n = ungefaehr[0];
    if (genau.length) teile.push(abschnitt("Die nächsten 7 Tage", "Genaue Werte. " + erklaerung(genau[0]), genau));
    if (n) teile.push(abschnitt(genau.length ? "In 8 bis 21 Tagen" : `Weiter geht es am ${F.wochentag.format(new Date(n.anstoss))}, ${F.tag.format(new Date(n.anstoss))}`,
      (genau.length ? "" : `In den nächsten 7 Tagen ist kein Spiel. `) + "Ungefähre Werte, auf 5 % gerundet. Bis zum Beginn kann sich noch viel ändern." + (genau.length ? "" : " " + erklaerung(n)), ungefaehr));
  }
  if (s.length && daten.ohne_werte && sport !== "ufc" && sport !== "rechner") teile.push(el("p", { class: "leise" }, `Für ${daten.ohne_werte} weitere ${daten.ohne_werte === 1 ? "Begegnung" : "Begegnungen"} gibt es noch keine Quoten von mindestens drei Anbietern.`));
  const tippt = document.activeElement === einsatz, wahlFokus = document.activeElement?.closest?.(".ereignis")?.dataset.id;
  document.getElementById("inhalt").replaceChildren(...teile);
  if (tippt) einsatz.focus({ preventScroll: true });
  if (wahlFokus) document.querySelector(`.ereignis[data-id="${wahlFokus}"]`)?.focus({ preventScroll: true });
  if (offen) details(offen);
  if (fokus) document.querySelector(`#${fokus} .zeile`)?.focus({ preventScroll: true });
}

function umschalten(nr) {
  const id = String(nr);
  offen = offen === id ? null : id;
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
  const roh = (daten.spiele || []).find((x) => String(x.id) === id), s = roh && dreh(roh), ziel = document.getElementById("details-" + id);
  if (!s || !ziel) return;
  const [h, g] = s.teams || [], v = s.vorhersage, art = v.art, m = s.markt, namen = zwei(s) ? [`Sieg ${s.heim.kurz}`, `Sieg ${s.gast.kurz}`] : [`Sieg ${s.heim.kurz}`, "Unentschieden", `Sieg ${s.gast.kurz}`];
  const graph = el("div", { class: "graph" }, el("p", { class: "leise" }, "Verlauf wird geladen."));
  const elf = FUSSBALL.includes(s.liga) ? el("div", {}, el("p", { class: "leise" }, "Startelf wird geladen.")) : null; if (elf) startelf(elf, s);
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
    elf && el("h4", {}, "Wahrscheinliche Startelf"), elf,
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
    if (graph.isConnected) verlaufsgraph(graph, s.gedreht ? verlauf.get(id).map((p) => ({ ...p, prozent: [...p.prozent].reverse() })) : verlauf.get(id), s, namen);
  } catch { graph.replaceChildren(el("p", {}, "Der Verlauf konnte nicht geladen werden. In fünf Minuten folgt ein neuer Versuch.")); }
}

/* ---------- Verlaufsgraph: Stufenlinien, weil ein Wert bis zur nächsten Berechnung gilt ---------- */
function verlaufsgraph(ziel, punkte, s, namen) {
  const P = punkte.map((p) => ({ ...p, t: Date.parse(p.zeit) })), letzter = P.length - 1, [fa, fb] = teamfarben(s), W = zwei(s) ? [fa, fb] : [fa, "var(--remis)", fb], strich = (k) => W.length === 3 && k === 1 ? "5 4" : null;
  const legende = el("dl", { class: "legende" }), ablesung = el("p", { class: "ablesung leise", "aria-live": "polite" });
  const werte = (zwei(s) ? [s.heim.kurz, s.gast.kurz] : [s.heim.kurz, "Unentschieden", s.gast.kurz]).map((n, k) => { const dd = el("dd"); legende.append(el("div", {}, el("dt", { style: `--f:${W[k]}` }, n), dd)); return dd; });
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
  W.forEach((f, k) => {
    if (P.length > 1) svg.append(el("path", { fill: "none", stroke: f, "stroke-dasharray": strich(k), "stroke-width": 2, "stroke-linejoin": "round", d: P.map((p, i) => i ? `H${x(p.t).toFixed(1)}V${y(p.prozent[k]).toFixed(1)}` : `M${x(p.t).toFixed(1)} ${y(p.prozent[k]).toFixed(1)}`).join("") }));
    if (P.every((p, i) => !i || x(p.t) - x(P[i - 1].t) >= 12)) P.forEach((p) => p.final || svg.append(el("circle", { cx: x(p.t), cy: y(p.prozent[k]), r: 4, fill: f, stroke: "var(--flaeche)", "stroke-width": 2 })));
  });
  P.forEach((p) => { if (!p.final) return;
    W.forEach((f, k) => svg.append(el("circle", { cx: x(p.t), cy: y(p.prozent[k]), r: 6, fill: "var(--flaeche)", stroke: f, "stroke-width": 3 })));
    svg.append(el("text", { class: "achse", x: x(p.t) + 6, y: O + 10, "text-anchor": "end", style: "font-weight:650;fill:var(--tinte)" }, "Endwert")); });
  const faden = el("line", { class: "faden", y1: O, y2: H - U, visibility: "hidden" }), marken = W.map((f) => el("circle", { r: 5, fill: f, stroke: "var(--flaeche)", "stroke-width": 2, visibility: "hidden" }));
  svg.append(faden, ...marken);
  const popup = el("div", { class: "popup", hidden: true, "aria-hidden": "true" }), buehne = el("div", { class: "buehne" }, svg, popup);
  // Warum sich die Prozente seit der Berechnung davor geändert haben. Den Grund ermittelt betrieb/ursache.py
  const grund = (p) => p.grund || { titel: "Grund nicht verfügbar", text: [] };
  const aenderung = (i) => {
    const p = P[i], g = grund(p);
    popup.replaceChildren(el("small", {}, wann(new Date(p.t)) + (p.final ? ", Endwert" : "")), el("b", {}, g.titel), ...g.text.map((t) => el("span", {}, t)));
    const davor = g.titel === "Nichts Neues" && P.slice(0, i).findLast((q) => q.grund && !q.grund.titel.startsWith("Nichts Neues"));      // sonst bliebe das Fenster oft ohne Aussage
    if (davor) popup.append(el("span", {}, `Letzte Änderung ${wann(new Date(davor.t))}: ${davor.grund.titel}.`));
    popup.hidden = false;
    const f = svg.clientWidth / B, links = x(p.t) * f, w = popup.offsetWidth, rechts = links + 14 + w <= svg.clientWidth;
    popup.style.left = `${rechts ? links + 14 : Math.max(0, links - 14 - w)}px`;
  };
  let wahl = letzter;
  const zeige = (i, aktiv) => {
    wahl = Math.max(0, Math.min(letzter, i)); const p = P[wahl];
    werte.forEach((dd, k) => { dd.textContent = prozent(p.prozent[k], p.art); });
    ablesung.textContent = `${aktiv ? "" : p.final ? "" : "Zuletzt berechnet: "}${wann(new Date(p.t))}${p.final ? ", Endwert" : ""}${p.art === "ungefähr" ? ", ungefähr" : ""}`;
    faden.setAttribute("x1", x(p.t)); faden.setAttribute("x2", x(p.t)); faden.setAttribute("visibility", aktiv ? "visible" : "hidden");
    marken.forEach((c, k) => { c.setAttribute("cx", x(p.t)); c.setAttribute("cy", y(p.prozent[k])); c.setAttribute("visibility", aktiv ? "visible" : "hidden"); });
    if (aktiv) aenderung(wahl); else popup.hidden = true;
  };
  const maus = (e) => { const r = svg.getBoundingClientRect(), q = (e.clientX - r.left) * B / r.width; let b = 0; P.forEach((p, i) => { if (Math.abs(x(p.t) - q) < Math.abs(x(P[b].t) - q)) b = i; }); zeige(b, true); };
  svg.addEventListener("pointermove", maus); svg.addEventListener("pointerdown", maus);
  svg.addEventListener("pointerleave", (e) => { if (e.pointerType === "mouse") zeige(letzter, false); });
  svg.addEventListener("keydown", (e) => { const d = { ArrowLeft: -1, ArrowRight: 1, Home: -1e9, End: 1e9 }[e.key]; if (d) { e.preventDefault(); zeige(wahl + d, true); } });
  svg.addEventListener("blur", () => zeige(letzter, false));
  zeige(letzter, false);
  ziel.replaceChildren(legende, ablesung, buehne,
    P.length === 1 ? el("p", { class: "leise", style: "margin:.5rem 0 0" }, "Bisher gibt es eine Berechnung. Die Linien entstehen mit den nächsten.") : "",
    el("details", {}, el("summary", {}, P.length === 1 ? "Als Tabelle" : `Alle ${P.length} Berechnungen als Tabelle`), tabelle(["Zeitpunkt", "Grund", ...namen], [...P].reverse().map((p) => [wann(new Date(p.t)) + (p.final ? ", Endwert" : ""), grund(p).titel, ...p.prozent.map((v) => prozent(v, p.art))]))));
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
    const namen = dateien(fuer), neu = await Promise.allSettled(namen.map((d) => hole(pfad(d))));
    neu.forEach((n, i) => { if (n.status !== "fulfilled") return; if (geladen.get(namen[i])?.stand !== n.value.stand) verlauf.clear(); geladen.set(namen[i], n.value); });
    if (fuer !== sport) return;      // inzwischen wurde die Liga gewechselt
    if (sport === "start" || sport === "live") await frageAb().catch(() => { abfrageFehler = true; });
    if (fuer !== sport) return;
    daten = auswahl(); if (daten) zeichnen();
    if (neu.some((n) => n.status !== "fulfilled")) throw new Error("unvollständig");
  } catch {
    if (fuer !== sport) return;
    document.getElementById("stand").textContent = daten ? "Aktualisierung fehlgeschlagen. Angezeigt wird der Stand " + wann(new Date(daten.stand)) + "." : "Die Vorhersagen konnten nicht geladen werden. In fünf Minuten folgt ein neuer Versuch.";
  }
}
for (const f of document.querySelectorAll(".filter")) f.addEventListener("click", (e) => {
  const b = e.target.closest("button"); if (!b) return;
  if (b.dataset.art) art = b.dataset.art; else liga = b.dataset.liga;
  daten = auswahl(); adresse(); zeichnen();
});
// Zeigt den Bereich aus sport und lädt dessen Daten
function oeffne() {
  daten = auswahl(); document.getElementById("inhalt").replaceChildren(); document.getElementById("stand").textContent = "Daten werden geladen.";
  zeichnen(); nachOben();
  document.querySelector(`[data-sport="${sport}"]`)?.scrollIntoView({ block: "nearest", inline: "center" });
  return laden();
}
function gehe(ziel) {
  const vonStart = BEREICHE.includes(sport) || BEREICHE.includes(ziel);      // Wechsel zwischen Sportarten soll die Zurück-Taste nicht füllen
  sport = ziel; liga = ""; offen = null; art = "geruechte"; adresse(vonStart); oeffne();
}
document.getElementById("sportarten").addEventListener("click", (e) => { const b = e.target.closest("button"); if (b && b.dataset.sport !== sport) gehe(b.dataset.sport); });
for (const id of ["heim", "zurueck"]) document.getElementById(id).addEventListener("click", (e) => { if (e.metaKey || e.ctrlKey || e.shiftKey || e.button) return; e.preventDefault(); if (sport === "start") nachOben(); else gehe("start"); });
addEventListener("popstate", () => { ausAdresse(false); oeffne(); });
addEventListener("pageshow", (e) => { if (e.persisted) { offen = null; zeichnen(); nachOben(); } });
let breite = innerWidth;
{ const r = new ResizeObserver(() => markieren(false)); for (const l of document.querySelectorAll(".sportarten, .filter")) r.observe(l.querySelector("button")); }      // andere Schriftgröße oder nachgeladene Schrift
addEventListener("resize", () => { markieren(false); if (innerWidth !== breite) { breite = innerWidth; if (offen) details(offen); } });
// Neu laden beginnt den Bereich von vorn: ganz oben, alles eingeklappt, erste Auswahl
history.scrollRestoration = "manual";
ausAdresse(performance.getEntriesByType("navigation")[0]?.type === "reload"); adresse(); oeffne();
setInterval(laden, 5 * MINUTE);
setInterval(() => { if (sport === "live" && !document.hidden) frageAb().catch(() => { abfrageFehler = true; }).then(() => sport === "live" && zeichnen()); }, MINUTE);
