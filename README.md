# Strompreise

Endpreise eines dynamischen Stromtarifs zum Durchblättern nach Tag, Woche, Monat und Jahr.

- `index.html`: die Seite
- `tarif.json`: Aufpreise (brutto, ct/kWh, aus der Preismitteilung von Tibber), Fixpreis zum Vergleich und Nachtstunden. **Bei jeder Preismitteilung von Tibber prüfen** und einen neuen Block mit `ab`-Datum ergänzen.
- `scripts/update.py`: holt die Börsenpreise und ergänzt `data/`
- `.github/workflows/update.yml`: läuft täglich und veröffentlicht die Seite

Endpreis in ct/kWh = Börsenpreis in €/MWh ÷ 10 × 1,19 + Summe der Aufpreise. Monatliche Grundgebühren sind nicht enthalten. Die gesenkte Stromsteuer (0,12 statt 2,44 ct) ist bis Ende 2027 befristet. Für Tage vor dem ersten `ab`-Datum gelten die ältesten Aufpreise.

Einmalig einschalten: **Settings → Pages → Source: GitHub Actions**, danach unter **Actions** den Ablauf mit „Run workflow“ starten.

Lokal ansehen: `python3 -m http.server`, dann `http://localhost:8000`. Tests: `python3 -m unittest discover tests`.

Preisdaten: Bundesnetzagentur | SMARD.de über [Energy-Charts](https://www.energy-charts.info) (CC BY 4.0).
