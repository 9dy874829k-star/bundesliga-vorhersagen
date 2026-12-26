# Testbericht: Modell gegen Markt

Stand 26.12.2026, Modellversion 1.0

## Ergebnis

Das eigene Modell verbessert die Marktquoten nicht. Das beste Modellgewicht ist **0**. Liegen Quoten vor, zeigt die Seite deshalb die Marktwahrscheinlichkeit ohne Marge. Das eigene Modell gilt nur, wenn Quoten fehlen, und dient sonst als Vergleich.

## Abschlusstest auf der zurückgehaltenen Saison 2025/26

Log-Loss, kleiner ist besser. Einmal ausgewertet, 612 Spiele, Schlussquoten.

| Variante | Log-Loss | Brier | 1. Liga | 2. Liga | Abstand zum Markt (95-%-Intervall) |
|---|---|---|---|---|---|
| Gleichverteilung | 1,0986 | 0,6667 | 1,0986 | 1,0986 | +0,108 [+0,076; +0,141] |
| Ligahäufigkeit | 1,0668 | 0,6450 | 1,0705 | 1,0631 | +0,077 [+0,052; +0,100] |
| Nur eigenes Modell | 1,0239 | 0,6124 | 0,9983 | 1,0496 | +0,034 [+0,018; +0,050] |
| Mischung mit 20 % Modell | 0,9939 | 0,5920 | 0,9563 | 1,0315 | +0,004 [+0,001; +0,007] |
| **Nur Markt = Endvorhersage** | **0,9903** | **0,5896** | 0,9507 | 1,0299 | 0 |

Mit den früheren Quoten (freitags und dienstags gesammelt, 607 Spiele) ist das Bild gleich: Markt 0,9924, eigenes Modell 1,0241, Mischung 0,9959. Fünf weitere Spiele hatten weniger als drei Anbieter und liefen nur mit dem Modell.

Das Abnahmekriterium „nicht nachweisbar schlechter als der Markt“ ist damit erfüllt, aber nur, weil die Endvorhersage der Markt ist.

## Kalibrierung der Endvorhersage 2025/26 (Schlussquoten)

| Vorhergesagt | Eingetreten | Ausgänge |
|---|---|---|
| 7 % | 6 % | 36 |
| 17 % | 14 % | 152 |
| 25 % | 24 % | 807 |
| 35 % | 35 % | 336 |
| 45 % | 47 % | 272 |
| 54 % | 58 % | 134 |
| 64 % | 71 % | 62 |
| 75 % | 81 % | 26 |
| 86 % | 80 % | 10 |
| 91 % | 100 % | 1 |

Die oberen Stufen enthalten wenige Fälle und schwanken stark.

## Gewählte Werte

Eingestellt auf 2020/21 bis 2024/25 (3.055 Spiele). 2019/20 lieferte nur Startwerte.

| Wert | Startwert | Gewählt | Grund |
|---|---|---|---|
| Halbwertszeit | 90 Tage | 365 Tage | Ohne jede Zeitgewichtung war es minimal besser (1,03797 gegen 1,03805). 365 Tage erhält deinen Wunsch, neuere Spiele stärker zu zählen. 90 Tage: 1,03936. |
| Dämpfung der Teamwerte | offen | 20 | bestes Ergebnis |
| Dämpfung Heimabweichung | offen | 150 | bestes Ergebnis, Einfluss sehr klein |
| Korrektur knapper Ergebnisse | offen | -0,10 | bestes Ergebnis |
| Modellgewicht | 0,2 | 0 | bestes Ergebnis, frühe und Schlussquoten |
| Anteil xG | 70 % | 70 % | Startwert behalten, Vorteil nicht nachgewiesen |

## Zusatzstatistiken

Verbesserung des eigenen Modells, gemessen auf Saisons, die nicht zur Einstellung dienten:

| Statistik | Verbesserung (95-%-Intervall) | Entscheidung |
|---|---|---|
| Ecken | 0,0094 [0,0043; 0,0142] | aufgenommen |
| Schüsse | 0,0066 [0,0023; 0,0108] | nicht aufgenommen, neben Ecken kein Zusatznutzen |
| Schüsse aufs Tor | 0,0029 [0,0000; 0,0058] | nicht aufgenommen, neben Ecken kein Zusatznutzen |
| Gelbe Karten | 0,0007 [-0,0011; 0,0025] | nicht aufgenommen |
| Platzverweise | -0,0005 [-0,0014; 0,0004] | nicht aufgenommen |
| Ruhetage (nur Ligaspiele) | -0,0002 [-0,0009; 0,0005] | nicht aufgenommen |

## xG

Ältere Dateien enthalten kein xG. Mit 270 Spielen dieser Saison: 70 % xG gegen nur Tore -0,0028 [-0,0151; +0,0094]. Der Unterschied ist nicht nachgewiesen. Der Abschlusstest lief ohne xG.

## Datenprüfung

4.554 beendete Spiele geprüft, 4.548 verwendet.

- Vier Widersprüche beim Endstand, alle 2. Liga: Aue - Sandhausen 2019/20, Regensburg - Würzburg 2020/21, Braunschweig - Nürnberg und Hannover - Paderborn 2024/25.
- Zwei abgebrochene oder gewertete Spiele: Bochum - Mönchengladbach 18.03.2022, Union Berlin - Bochum 14.12.2024.
- In der laufenden Saison gibt es keine Widersprüche.

## Ungeprüfte Annahmen

- Der genaue Zeitpunkt der „frühen“ Quoten je Spiel ist nicht bekannt, nur die Sammeltage Freitag und Dienstag.
- Die Grenzen der Sicherheitsstufen (Abstand 5 und 10 Punkte, Schwankung 2 und 5 Punkte) sind gesetzt, nicht getestet.
- Die Wirkung von Ausfällen ist programmiert und auf 10 % begrenzt, aber mangels Daten nicht getestet.
- The Odds API ist nicht getestet, weil der Schlüssel fehlt. Deren Anbieter können sich von denen im Test unterscheiden.
