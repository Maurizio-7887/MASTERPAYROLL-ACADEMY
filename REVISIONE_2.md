# Seconda revisione – correzioni e collaudo
Ramo di revisione, non produzione. Nessuna cancellazione o riscrittura dei cedolini degli allievi. Le tabelle nuove sono additive.

- P1: avvio Gunicorn con un worker, 4 thread, senza preload.
- P2–P4: lock transazionale PostgreSQL per workspace; conferma e storno ricontrollano lo stato; numerazione atomica; protezione dei periodi confermati per assenze e pratiche.
- P5: l'apprendistato va elaborato in un mese nuovo; corretto il testo del caso standard.
- P6: scenario a partire dall'imponibile importato e mesi, senza inventare il credito erogato; registrazione da documento verificato.
- P7: voto, stato, commento, feedback in dashboard, CSV docente.
- P8: la formattazione Python via %, f-string con larghezze dinamiche ed operazioni composte pericolose viene rifiutata. Il modulo non è un isolamento di processo completo.
- P9: avviso esplicito sulle imposte sostitutive non modellate nel 2026.
- P10: confronto dipendente e periodo nella guida, in particolare la liquidazione di Esposito.
- P11: nuova guida specialistica separata, quattro controlli su cedolini/pratiche/esportazione; percorsi originali intatti.
- P12: Virgilio guida alla RMG e mostra il precedente cedolino disponibile come confronto, non come base certificata.
- P13–P14: menu compatto, tabelle, data 16/F24 slittata se non lavorativa, UniEmens scritto correttamente, nota CUNEO rimossa.

Collaudo locale: suite 68 test passati; ulteriori verifiche mirate sulle ultime modifiche. PostgreSQL di prova non avviabile in questo ambiente (socket vietati); Chromium non avviabile (binario effettivo mancante). Prima del merge ripetere su database PostgreSQL **isolato**: 8 login concorrenti, 2 conferme di cedolini concorrenti, 2 storni sullo stesso originale, assenza/pratica in parallelo con conferma; controllare una sola conferma/nota, numeri distinti e risposte formativamente comprensibili. Provare le guide e i menu su telefono reale. Il simulatore non produce adempimenti validi per gli enti.
