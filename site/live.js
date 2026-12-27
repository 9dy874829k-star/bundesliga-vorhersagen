"use strict";
/* Startseite, Live-Spiele und wahrscheinliche Startelf. Nutzt die Helfer aus app.js. */

/* ---------- Startseite ---------- */
const pfeil = () => el("svg", { class: "pfeil", viewBox: "0 0 12 20", width: 9, height: 15, "aria-hidden": "true" }, el("path", { d: "m2 2 8 8-8 8", fill: "none", stroke: "currentColor", "stroke-width": 2.6, "stroke-linecap": "round", "stroke-linejoin": "round" }));
const alleSpiele = () => dateien("live").flatMap((d) => geladen.get(d)?.spiele || []).sort((a, b) => Date.parse(a.anstoss) - Date.parse(b.anstoss));
const liveZeichen = () => el("span", { class: "live" }, el("i", {}), "Live");

function startseite() {
  const spiele = alleSpiele(), jetzt = Date.now(), laufend = spiele.filter(laeuftGerade), naechstes = spiele.find((s) => Date.parse(s.anstoss) > jetzt);
  const paar = (s) => `${s.heim.kurz} gegen ${s.gast.kurz}`;
  const kachel = (ziel, titel, text, ...bild) => el("a", { class: "kachel" + (ziel === "bundesliga" ? " breit" : ""), href: `?liga=${ziel}`, onclick: (e) => { if (e.metaKey || e.ctrlKey || e.shiftKey || e.button) return; e.preventDefault(); gehe(ziel); } },
    el("span", { class: "schau" }, ...bild.filter(Boolean)), el("span", { class: "titel" }, el("b", {}, titel), pfeil()), el("span", { class: "dazu" }, text));
  const kommende = spiele.filter((s) => Date.parse(s.anstoss) > jetzt && s.liga !== "ufc").slice(0, 4).map(dreh), meldung = geladen.get("transfers")?.sport?.fussball?.geruechte?.[0], wette1 = ereignisse(spiele.filter((s) => s.liga !== "ufc"))[0];
  return [el("div", { class: "kacheln" },
    kachel("bundesliga", "Wettwahrscheinlichkeiten", "Bundesliga, Premier League, La Liga, Champions League, NFL, NBA, UFC und Formel 1",
      ...kommende.map((k) => el("span", { class: "vorschau" }, el("span", { class: "paarung" }, el("span", {}, k.heim.kurz), el("span", { class: "zeit" }, wann(new Date(k.anstoss))), el("span", {}, k.gast.kurz)),
        el("span", { class: "balken" }, k.vorhersage.prozent.map((x, i) => el("i", { style: `flex:${x} 0 0;background:var(${ausgaenge(k)[i][1]})` })))))),
    kachel("live", "Live-Spiele", laufend.length ? laufend.slice(0, 2).map(paar).join(", ") + (laufend.length > 2 ? ` und ${laufend.length - 2} weitere` : "") : naechstes ? `Als Nächstes: ${paar(naechstes)}, ${wann(new Date(naechstes.anstoss))}` : "Was gerade läuft und was als Nächstes kommt",
      el("span", { class: "gross" }, laufend.length ? liveZeichen() : null, laufend.length ? `${laufend.length} ${laufend.length === 1 ? "Spiel läuft" : "Spiele laufen"}` : "Gerade läuft nichts")),
    kachel("transfers", "Transfer-News", "Gerüchte mit Trefferquote und vollzogene Wechsel in Fußball, NBA, NFL und Formel 1", meldung && el("span", { class: "zitat" }, meldung.titel)),
    kachel("rechner", "Payout-Rechner", "Die wahrscheinlichsten Ausgänge und was dein Betrag dabei auszahlen würde",
      wette1 && el("span", { class: "gross" }, `10\u00a0€ × ${zahl(wette1.quote, 2)} = ${euro(Math.round(1000 * wette1.quote) / 100)}`)))];
}

/* ---------- Live ---------- */
// Spielstände gibt es nur dort, wo OpenLigaDB die Liga führt. Unsere Liga -> Kürzel der Quelle
const TICKER = { bl1: "bl1", bl2: "bl2", epl: "pl", ucl: "ucl" };
const DAUER = { nfl: 210, nba: 165, ufc: 60, bl1: 135, bl2: 135, epl: 135, elc: 135, laliga: 135, laliga2: 135, ucl: 165 };      // Minuten, danach gilt ein Termin als vorbei
const stand = new Map(); let abgefragt = null, abfrageFehler = false;
const kern = (n) => dateiname(n).split("-").filter((w) => !["fc", "afc", "f", "c", "sv", "1", "04", "05", "07", "1899", "1846", "and", "hotspur", "sk", "cf", "sc"].includes(w)).join("-");
const GLEICH = { "as-rom": "as-roma", "inter-mailand": "inter-milan", "ssc-napoli": "napoli", "paris-st-germain": "paris-saint-germain", "atletico-madrid": "atletico-madrid", brugge: "club-brugge", "bayern-munchen": "bayern-munich", "fk-bodo-glimt": "bod-glimt", "slavia-prag": "slavia-praha", "sporting-cp": "sporting-lisbon", "slovan-bratislava": "sk-slovan-bratislava", "galatasaray-istanbul": "galatasaray", "feyenoord-rotterdam": "feyenoord", "como-1907": "como", sabah: "sabah-fk", "lille-osc": "lille", fenerbahce: "fenerbahce" };
const gleich = (a, b) => { const x = GLEICH[kern(a)] || kern(a), y = GLEICH[kern(b)] || kern(b); return x === y || x.startsWith(y + "-") || y.startsWith(x + "-"); };

function ticker(s) {
  const l = stand.get(TICKER[s.liga]); if (!l) return null;
  return l.find((m) => String(m.matchID) === String(s.id)) || l.find((m) => Math.abs(Date.parse(m.matchDateTimeUTC) - Date.parse(s.anstoss)) < 36e5 * 3 && gleich(m.team1.teamName, s.heim.name) && gleich(m.team2.teamName, s.gast.name)) || null;
}
const vorbei = (s) => !!ticker(s)?.matchIsFinished;
function laeuftGerade(s) {
  const t = Date.now() - Date.parse(s.anstoss);
  return t >= 0 && t < (DAUER[s.liga] || 150) * MINUTE && !vorbei(s);
}
function spielstand(m) {
  if (!m) return null;
  const ende = m.matchResults.find((r) => r.resultTypeID === 2), tor = [...m.goals].sort((a, b) => a.scoreTeam1 + a.scoreTeam2 - b.scoreTeam1 - b.scoreTeam2).at(-1);
  if (m.matchIsFinished && ende) return [ende.pointsTeam1, ende.pointsTeam2];
  return tor ? [tor.scoreTeam1, tor.scoreTeam2] : null;
}

async function frageAb() {
  const jetzt = Date.now(), faellig = new Set(alleSpiele().filter((s) => TICKER[s.liga] && Date.parse(s.anstoss) - jetzt < 10 * MINUTE && jetzt - Date.parse(s.anstoss) < 12 * 60 * MINUTE).map((s) => TICKER[s.liga]));
  if (!faellig.size) return;
  const a = await Promise.allSettled([...faellig].map(async (l) => stand.set(l, await hole(`https://api.openligadb.de/getmatchdata/${l}`))));
  abfrageFehler = a.some((x) => x.status !== "fulfilled"); if (a.some((x) => x.status === "fulfilled")) abgefragt = Date.now();
}

function livezeile(s) {
  const m = ticker(s), e = spielstand(m), an = laeuftGerade(s), d = new Date(s.anstoss), v = s.vorhersage, g = s.liga === "nfl" || s.liga === "nba" ? s.liga : "fussball";
  const seite = (t) => el("span", { class: "seite" }, s.liga === "ufc" ? portraet(t.name) : logo(t.kurz, g) || el("span"), el("b", {}, t.kurz));
  const tore = m && [...m.goals].sort((a, b) => a.scoreTeam1 + a.scoreTeam2 - b.scoreTeam1 - b.scoreTeam2).filter((t) => t.goalGetterName).map((t) => `${t.scoreTeam1}:${t.scoreTeam2} ${t.goalGetterName}${t.matchMinute ? ` (${t.matchMinute}.)` : ""}`);
  const text = m?.matchIsFinished ? "Beendet" : an ? `läuft seit ${F.uhr.format(d)} Uhr` : `${F.uhr.format(d)} Uhr`;
  const hinweis = an && !e ? (TICKER[s.liga] && m ? "Noch kein Tor gemeldet" : "Spielstand nicht verfügbar") : null;
  return el("li", { class: an ? "an" : null }, el("span", { class: "oben" }, an && liveZeichen(), el("span", {}, s.liga === "bl1" ? "1. Bundesliga" : NAME[s.liga] || SPORT[s.liga]), el("span", {}, text)),
    el("span", { class: "duell" }, seite(s.heim), el("span", { class: "ergebnisstand" }, e ? `${e[0]} : ${e[1]}` : an ? "– : –" : "gegen"), seite(s.gast)),
    hinweis && el("p", { class: "leise" }, hinweis), tore?.length > 0 && el("p", { class: "leise" }, tore.join(", ")),
    el("p", { class: "leise" }, `Vorhersage vor Beginn: ${s.heim.kurz} ${prozent(v.prozent[0], v.art)}, ${zwei(s) ? "" : `Unentschieden ${prozent(v.prozent[1], v.art)}, `}${s.gast.kurz} ${prozent(v.prozent.at(-1), v.art)}`));
}

function live() {
  const jetzt = Date.now(), spiele = alleSpiele(), an = spiele.filter(laeuftGerade), fertig = spiele.filter((s) => vorbei(s) && jetzt - Date.parse(s.anstoss) < 12 * 60 * MINUTE).reverse(), kommt = spiele.filter((s) => Date.parse(s.anstoss) > jetzt);
  const bald = kommt.filter((s) => Date.parse(s.anstoss) - jetzt < TAG), naechste = (bald.length ? bald : kommt.slice(0, 5)).slice(0, 12);
  const teil = (h, text, l) => el("section", { class: "abschnitt" }, el("h2", {}, h), text && el("p", {}, text), l.length > 0 && el("ul", { class: "livefeld" }, l.map(livezeile)));
  const ohne = an.some((s) => !TICKER[s.liga]);
  return [abfrageFehler && el("p", { class: "hinweis" }, "Die Spielstände konnten gerade nicht vollständig geladen werden. In einer Minute folgt ein neuer Versuch."),
    teil(an.length ? "Läuft gerade" : "Gerade läuft kein Spiel", an.length ? "Die Spielstände werden etwa jede Minute abgefragt und können sich verzögern." + (ohne ? " Bei Championship, La Liga, NFL, NBA und UFC gibt es keine kostenlose Quelle für Spielstände. Dort zeigt „Live“ nur, dass die Startzeit erreicht ist." : "") : "Sobald ein Spiel aus einer der Ligen beginnt, erscheint es hier von selbst.", an),
    naechste.length > 0 && el("section", { class: "abschnitt" }, el("h2", {}, "Als Nächstes"), el("ul", { class: "feld naechste" }, naechste.map((s) => el("li", {}, el("time", { datetime: s.anstoss }, wann(new Date(s.anstoss))), el("b", {}, `${s.heim.kurz} gegen ${s.gast.kurz}`), el("span", { class: "leise" }, s.liga === "bl1" ? "1. Bundesliga" : NAME[s.liga] || SPORT[s.liga]))))),
    fertig.length > 0 && teil("Heute beendet", null, fertig),
    el("p", { class: "leise" }, "Spielstände: ", extern("https://www.openligadb.de/", {}, "OpenLigaDB"), " (ODbL), von Freiwilligen gepflegt. Dein Browser fragt sie direkt dort ab, dabei wird deine IP-Adresse übertragen.")].filter(Boolean);
}

/* ---------- Wahrscheinliche Startelf ---------- */
let aufstellungen = null;
const FUSSBALL = ["bl1", "bl2", "epl", "elc", "laliga", "laliga2", "ucl"];
function nachname(n) {
  if (n.length <= 11) return n;
  const w = n.split(" "), i = w.findIndex((x, k) => k > 0 && /^(van|von|de|der|den|da|dos|di|el|le|ter|ten)$/i.test(x));
  if (i > 0) return w.slice(i).join(" ");
  return /^(Júnior|Junior|Jr\.?)$/.test(w.at(-1)) ? w.slice(-2).join(" ") : w.at(-1);
}
function feld(t, a, farbe) {
  if (!a) return el("div", { class: "elf" }, el("h5", {}, t.kurz), el("p", { class: "leise" }, "Nicht verfügbar: Für diesen Verein führt die Quelle keine aktuellen Startelfeinsätze."));
  const reihen = ["FW", "MF", "DF", "GK"].flatMap((g) => { const l = a.elf.filter((x) => x[1] === g); return l.length > 5 ? [l.slice(0, Math.floor(l.length / 2)), l.slice(Math.floor(l.length / 2))] : [l]; });
  return el("div", { class: "elf" }, el("h5", {}, t.kurz), el("div", { class: "rasen", style: `--f:${farbe}` }, reihen.map((r) => el("ul", {}, r.map(([n, , e]) => el("li", { title: `${n}: ${e} von ${a.spiele} Ligaspielen in der Startelf` }, el("i", {}), el("span", {}, nachname(n))))))));
}
async function startelf(ziel, s) {
  try { aufstellungen ||= await hole("daten/aufstellungen.json"); } catch { return ziel.replaceChildren(el("p", { class: "leise" }, "Die Aufstellungen konnten nicht geladen werden.")); }
  const v = aufstellungen.vereine, a = v[s.heim.kurz], b = v[s.gast.kurz], da = [a, b].filter(Boolean), [fa, fb] = teamfarben(s);
  if (!da.length) return ziel.replaceChildren(el("p", { class: "leise" }, "Nicht verfügbar: Für beide Vereine führt die Quelle keine aktuellen Startelfeinsätze."));
  const frisch = da.every((x) => x.zuletzt);
  ziel.replaceChildren(el("div", { class: "zwei elfen" }, feld(s.heim, a, fa), feld(s.gast, b, fb)),
    el("p", { class: "leise" }, `Eigene Schätzung nach den Startelfeinsätzen dieser Ligasaison${frisch ? ", die letzten Spiele zählen am meisten" : ""}. Es ist keine offizielle Aufstellung. ${s.ausfaelle ? "Berücksichtigt sind nur von Hand eingetragene Ausfälle" : "Verletzte und Gesperrte sind nicht berücksichtigt"}. Im Rückblick auf 1.120 Aufstellungen stimmten im Schnitt ${frisch ? "8 bis 9" : "7 bis 8"} von 11 Spielern. Quelle: `,
      ...da.flatMap((x, i) => [i ? " und " : "", wikilink(x.titel, x === a ? s.heim.kurz : s.gast.kurz)]), " in der englischen Wikipedia (CC BY-SA 4.0), Stand ", da.map((x) => F.kurz.format(new Date(x.stand + "T12:00:00Z")).replace(/^\S+ /, "").replace(/\.$/, "")).filter((x, i, l) => l.indexOf(x) === i).join(" und "), "."));
}

/* ---------- Vereinsfarben ---------- */
const rgb = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
const linear = (c) => (c /= 255) <= .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4;
const hell = (f) => { const [r, g, b] = f.map(linear); return .2126 * r + .7152 * g + .0722 * b; };
function aufgehellt(h) { let f = rgb(h); while (hell(f) < .17) f = f.map((c) => c + (255 - c) * .08); return f; }      // auf dem dunklen Grund mindestens 3,5:1
function lab(f) {
  const [r, g, b] = f.map(linear), l = Math.cbrt(.4122 * r + .5363 * g + .0815 * b), m = Math.cbrt(.2119 * r + .6807 * g + .1074 * b), s = Math.cbrt(.0883 * r + .2817 * g + .63 * b);
  return [.2105 * l + .7936 * m - .0041 * s, 1.978 * l - 2.4286 * m + .4506 * s, .0259 * l + .7828 * m - .8087 * s];
}
const abstand = (a, b) => Math.hypot(...lab(a).map((x, i) => x - lab(b)[i]));
const css = (f) => `rgb(${f.map(Math.round).join(" ")})`;
// Farben beider Teams. Sind sich die Hauptfarben zu ähnlich, nimmt das rechte Team seine Zweitfarbe. Kämpfer haben keine Vereinsfarbe
function teamfarben(s) {
  const T = FARBEN[s.liga === "nfl" || s.liga === "nba" ? s.liga : "fussball"], a = T[s.heim.kurz], b = T[s.gast.kurz];
  if (s.liga === "ufc" || !a || !b) return ["var(--heim)", "var(--gast)"];
  const paare = [[a[0], b[0]], [a[0], b[1]], [a[1], b[0]], [a[1], b[1]]].map((p) => p.map(aufgehellt));
  return (paare.find(([x, y]) => abstand(x, y) >= .16) || paare.sort((p, q) => abstand(...q) - abstand(...p))[0]).map(css);
}
