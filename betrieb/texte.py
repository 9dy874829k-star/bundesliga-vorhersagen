"""Kurze deutsche Texte, die ausschließlich aus berechneten Werten entstehen."""


def de(x, stellen=1):
    return f"{x:.{stellen}f}".replace(".", ",")


def gruende(heim, gast, h, g, p, markt, V, liga):
    """Zwei bis vier Gründe. heim/gast sind Kurznamen, h/g die Durchschnittswerte der Teams."""
    aus = []
    if markt and V["modellgewicht"] == 0:
        aus.append(f"Die Prozente sind der mittlere Wert (Median) aus den Quoten von {markt['anbieter']} Anbietern, ohne deren Marge.")
    elif markt:
        aus.append(f"Die Prozente verbinden Quoten von {markt['anbieter']} Anbietern mit {de(100 * V['modellgewicht'], 0)} % eigenem Modell.")
    else:
        aus.append("Es liegen keine aktuellen Quoten vor. Die Prozente stammen nur aus dem eigenen Modell.")
    if p["lam"] and h and g:
        art, a, b = ("xG", "xg", "xg_gegen") if h["xg"] is not None and g["xg"] is not None else ("Tore", "tore", "gegentore")
        verb = "erspielt" if art == "xG" else "schießt"
        kandidaten = [(abs(h[a] - g[a]), f"{heim} {verb} {de(h[a])} {art} pro Spiel, {gast} {de(g[a])}."),
                      (abs(h[b] - g[b]), f"{heim} lässt {de(h[b])} {art} pro Spiel zu, {gast} {de(g[b])}.")]
        aus += [t for _, t in sorted(kandidaten, reverse=True)]
        if h["ecken"] is not None and g["ecken"] is not None and abs(h["ecken"] - g["ecken"]) >= 2:
            besser, d = (heim, h["ecken"] - g["ecken"]) if h["ecken"] > g["ecken"] else (gast, g["ecken"] - h["ecken"])
            aus.append(f"{besser} hat das deutlich bessere Eckenverhältnis, im Schnitt um {de(d)} Ecken pro Spiel.")
        else:
            vorteil = 100 * (2.718281828 ** V["liga"][liga]["h0"] - 1)
            aus.append(f"Heimteams schießen in dieser Liga im langjährigen Mittel {de(vorteil, 0)} % mehr Tore als Auswärtsteams.")
    return aus[:4]
