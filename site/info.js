"use strict";
const zeit = new Intl.DateTimeFormat("de-DE", { timeZone: "Europe/Berlin", weekday: "short", day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
const z = (x, n) => x.toLocaleString("de-DE", { minimumFractionDigits: n, maximumFractionDigits: n });
const p = (x) => z(100 * x, 0) + "\u00a0%";
const an = (id) => document.getElementById(id);
function fuelle(id, kopf, zeilen, haupt) {
  const reihe = (tag, werte, k) => { const tr = document.createElement("tr"); if (k) tr.className = "haupt"; werte.forEach((w, i) => { const c = document.createElement(i ? tag : "th"); c.scope = tag === "th" ? "col" : i ? "" : "row"; c.textContent = w; tr.append(c); }); return tr; };
  const h = document.createElement("thead"), b = document.createElement("tbody");
  h.append(reihe("th", kopf)); b.append(...zeilen.map((r, i) => reihe("td", r, i === haupt))); an(id).replaceChildren(h, b);
}
fetch("daten/info.json", { cache: "no-cache" }).then((a) => { if (!a.ok) throw 0; return a.json(); }).then((d) => {
  const w = d.werte.modellgewicht, r = d.rueckblick, l = d.live;
  an("gewicht").textContent = w === 0
    ? "Liegen aktuelle Quoten vor, zeigen die Prozente die Einschätzung des Wettmarkts ohne Marge. Das eigene Modell hat dabei das Gewicht 0, weil es die Vorhersagen im Test nicht verbessert hat. Es dient als Vergleich und als Ersatz."
    : `Die Prozente verbinden den Wettmarkt ohne Marge mit dem eigenen Modell, das ein Gewicht von ${p(w)} hat.`;
  if (r) {
    an("guete-text").textContent = `Getestet auf ${r.spiele} Spielen der Saison ${r.saison}, die vorher nicht zum Einstellen dienten, mit den Quoten kurz vor Anpfiff. Das Maß heißt Log-Loss: Je kleiner, desto besser.`;
    fuelle("guete", ["Variante", "Log-Loss"], [["Jeder Ausgang ein Drittel", "gleichverteilung"], ["Übliche Häufigkeit der Liga", "ligahaeufigkeit"], ["Nur eigenes Modell", "nur_modell"], ["Nur Markt", "nur_markt"], ["Angezeigte Prozente", "endvorhersage"]].map(([n, k]) => [n, z(r.logloss[k], 4)]), 4);
    fuelle("kalibrierung", ["Vorhergesagt", "Eingetreten", "Anzahl Ausgänge"], r.kalibrierung.map((c) => [p(c.vorhergesagt), p(c.eingetreten), z(c.n, 0)]));
  }
  const e = l.endwerte;
  an("live").textContent = l.p == null
    ? `Im laufenden Betrieb sind bisher ${l.spiele} Spiele ausgewertet. Ab 50 Spielen mit Quoten steht hier der Vergleich mit dem Markt.`
    : `Im laufenden Betrieb, ${l.mit_markt} Spiele: angezeigte Prozente ${z(l.p, 4)}, Markt ${z(l.markt, 4)}, eigenes Modell ${z(l.modell, 4)}, Ligahäufigkeit ${z(l.ligahaeufigkeit, 4)}. Abstand zum Markt ${z(l.minus_markt[0], 4)}, 95-%-Intervall ${z(l.minus_markt[1], 4)} bis ${z(l.minus_markt[2], 4)}.`;
  if (e.spiele) an("live").textContent += ` Der Endwert kam bei ${e.rechtzeitig} von ${e.spiele} Spielen rechtzeitig` + (e.minuten_im_mittel ? `, im Mittel ${z(e.minuten_im_mittel, 0)} Minuten vor Anpfiff.` : ".");
  fuelle("quellen", ["Quelle", "Letzter erfolgreicher Abruf"], d.quellen.map((q) => [q.name, (q.stand ? zeit.format(new Date(q.stand)) + " Uhr" : "noch keiner") + (q.fehler ? `. Zuletzt: ${q.fehler}` : "")]));
  an("meldungen").textContent = d.meldungen.length ? "Datenprüfung dieser Saison: " + d.meldungen.join(" ") : "Datenprüfung dieser Saison: Die Endstände beider Quellen stimmen überein.";
}).catch(() => { an("guete-text").textContent = "Die aktuellen Zahlen konnten nicht geladen werden. Lade die Seite neu."; });
Promise.all(["epl", "elc", "laliga", "laliga2", "nfl", "f1"].map((l) => fetch(`daten/ligen/${l}.json`, { cache: "no-cache" }).then((a) => { if (!a.ok) throw 0; return a.json(); }))).then((ligen) => {
  fuelle("ligentest", ["Liga", "Saison", "Fälle", "Zufall", "Eigenes Modell", "Markt"], ligen.map(({ name, test: t }) => [name, t.saison, z(t.spiele, 0), z(t.logloss.gleichverteilung, 3), z(t.logloss.modell, 3), t.logloss.markt == null ? "–" : z(t.logloss.markt, 3)]));
}).catch(() => { an("ligentest").textContent = "Die Testzahlen konnten nicht geladen werden."; });
fetch("daten/geruechte.json", { cache: "no-cache" }).then((a) => { if (!a.ok) throw 0; return a.json(); }).then((g) => {
  const S = [["Fußball", g.fussball], ["NBA", g.nba]], i = (t) => `${z(t.intervall_95[0], 3)} bis ${z(t.intervall_95[1], 3)}`;
  fuelle("geruechte", ["Sportart", "Angezeigt", "Eingetreten", "Meldungen"], S.flatMap(([n, { test }]) => test.stufen.map((s) => [n, p(s.angezeigt), p(s.eingetreten), z(s.meldungen, 0)])));
  an("geruechtetext").textContent = S.map(([n, { test: t }]) => `${n}: ${z(t.meldungen, 0)} Meldungen zu ${z(t.personen, 0)} Personen aus ${Object.keys(t.saisons).length} Saisons, jede Saison mit den Werten der anderen vorhergesagt. ` +
    (t.intervall_95[1] < 0 ? "Die Prozente waren nachweislich genauer als eine feste Durchschnittsquote" : "Die Prozente waren etwas genauer als eine feste Durchschnittsquote, sicher nachgewiesen ist das bei so wenigen Fällen aber nicht") + ` (Abstand im Log-Loss ${z(t.unterschied_logloss, 3)}, 95-%-Intervall ${i(t)}).`).join(" ") + " Spieler und Wechsel wurden automatisch zugeordnet, einzelne Fehler sind möglich.";
}).catch(() => { an("geruechtetext").textContent = "Die Testzahlen konnten nicht geladen werden."; });
