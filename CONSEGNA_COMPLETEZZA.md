# Consegna parziale — Master Payroll Academy, 23 dicembre 2026

Ramo: `feature/completezza-gestionale`. Base verificata: `86d2b2025818bd4982cc702c337892b9331d90da` (`feature/academy-5-0-chatgpt`).

## Stato delle funzioni
| Funzione | Stato | File / test |
|---|---|---|
| P1 Maternità/paternità | Non fatta | Ripartire da indennita.py, senza duplicare il congedo parentale |
| P2 Permessi 104 | Non fatta | — |
| P4 Trattenute per terzi | Non fatta | — |
| P3 CIG/FIS | Non fatta | — |
| P5 UniLav | Non fatta | — |
| P6 730 | Non fatta | — |
| P7 Autoliquidazione INAIL | Non fatta | — |
| P8 Quattordicesima e arretrati | Non fatta | — |
| Collaudo preesistente | Eseguito | tests/test_esercizio_completo.py rafforzato con i tre totali Dare/Avere; commit che contiene questo documento |

## Prove reali
- Python 3.12.16; dipendenze disponibili in ambiente isolato (non reinstallate esattamente dalle versioni requirements); SQLite in memoria dei fixture, nessun accesso a Railway.
- `python -m pytest -q`: **79 passed**, una deprecazione, 114,67 secondi, sul ramo prima di aggiungere gli assert.
- `pytest -q tests/test_esercizio_completo.py` con i nuovi assert: **2 passed**, 20,29 secondi.
- Esecuzione dedicata del percorso completo: 1 passed; calcolo prima nota: somma Dare e somma Avere delle voci restituite da `prima_nota(buste_del_mese(...))`.

| Mese | Dare | Avere | Differenza |
|---|---:|---:|---:|
| ottobre 2026 | 28.966,44 | 28.966,44 | 0,00 |
| novembre 2026 | 29.848,10 | 29.848,10 | 0,00 |
| dicembre 2026 | 56.118,90 | 56.118,90 | 0,00 |

- PostgreSQL (ambiente nuovo, da main, da base, accessi simultanei): **NON ESEGUITA**. Server e driver psycopg non disponibili nell'ambiente locale isolato.
- Browser a 1366×768 e 390×844: **NON ESEGUITA**. Il binario Chromium non è installato nella destinazione del collegamento di sistema.
- Nessun ricalcolo di cedolini confermati reali, nessuna modifica alle tabelle o alle formule, nessuna nuova pratica. Dati di prova solo nei fixture.

## Fonti e parametri
Nessun nuovo valore normativo implementato. Tutti i valori normativi delle nuove P1–P8 (limiti, indennità, recuperi, tassi) sono **DA VERIFICARE** su fonti ufficiali prima del rispettivo blocco, con anno e URL.

## Ripresa per Claude
Completare prima H3 in Hospitality secondo l'ordine del capitolato. Poi P1 usando `masterpayroll/indennita.py`, P2 e P4. Verificare anche la regressione PostgreSQL e browser prima di qualsiasi deploy. Gli assert di contabilità vanno mantenuti. Nessun merge, nessun deploy, nessun intervento su main.
