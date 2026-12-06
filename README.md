# eizo-marktdata

Haalt elke ochtend (06:17 Brussel) automatisch marktdata op via GitHub Actions:

- `data/prices/<ticker>.csv`: dagkoersen (volledige historie) van alles in `tickers.txt`
- `data/latest.csv`: laatste slotkoers per ticker, met datum en dagverandering
- `data/onchain/<metric>.csv`: BTC on-chain data van BGeometrics (gratis, ca. 7 dagen vertraagd)
- `data/status.json`: wat er bij de laatste run gelukt en mislukt is

Tickers toevoegen of weghalen: pas `tickers.txt` aan (Yahoo Finance-symbolen).
Handmatig draaien: tab Actions > Dagelijkse marktdata > Run workflow.

Deze repository bevat alleen openbare marktdata, geen posities of bedragen.
