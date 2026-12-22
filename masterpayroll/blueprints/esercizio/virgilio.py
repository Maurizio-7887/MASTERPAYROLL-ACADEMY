"""Presentazioni dei capitoli: non sono passi da verificare né alterano i progressi."""

COMPLETO = [
    ('Entriamo nello studio paghe', 'Benvenuto! Prima di elaborare una busta paga dobbiamo conoscere l’azienda, il suo contratto collettivo e le regole del gestionale.', ['Controllare l’ambiente senza cancellare il lavoro già fatto.', 'Leggere livelli, minimi e parametri CCNL.', 'Orientarsi nei sei laboratori AI.'], 'Capirai da dove provengono i dati che alimentano il cedolino.'),
    ('Dall’assunzione alla gestione HR', 'Adesso arriva Alessio Santini. Ti guiderò nella creazione della sua anagrafica, perché un dato mancante nel contratto può produrre una busta errata.', ['Creare dipendente e contratto in corso.', 'Archiviare un documento didattico.', 'Registrare visita medica e formazione.'], 'Il dipendente è pronto per entrare nel ciclo paghe di ottobre.'),
    ('Elaboriamo le paghe di ottobre', 'Ora diventiamo addetti paghe: trasformiamo presenze, assenze, straordinari e trasferte in cedolini da controllare e confermare.', ['Registrare le assenze e generare il gruppo.', 'Controllare gli apporti e le voci del cedolino.', 'Confermare le buste, verificare gli adempimenti e la contabilità.'], 'Saprai collegare il dato inserito al netto e al costo aziendale.'),
    ('Dal cedolino al controllo dei costi', 'Un responsabile non guarda soltanto il netto. Deve capire quanto costa davvero il personale e confrontare il costo con i piani aziendali.', ['Leggere il costo del personale.', 'Impostare e confrontare il budget.', 'Interpretare gli scostamenti disponibili.'], 'Saprai usare le paghe come fonte per il controllo di gestione.'),
    ('Novembre: paghe e intelligenza artificiale', 'Affrontiamo un nuovo mese e sperimentiamo strumenti AI che assistono l’operatore. Ricorda: il controllo professionale dei risultati rimane indispensabile.', ['Gestire variazioni ed elaborazione mensile.', 'Provare i laboratori AI con i dati didattici.', 'Riconoscere anomalie e limiti dei suggerimenti.'], 'Imparerai a verificare le risposte prima di usare un risultato.'),
    ('Chiudiamo dicembre e l’anno', 'Siamo alla verifica finale: tredicesima, conguaglio e adempimenti collegano tutti i mesi lavorati. Riconcilieremo i totali senza inviare dati reali.', ['Elaborare e controllare tredicesima e paghe di dicembre.', 'Verificare contabilità, riepiloghi e certificazioni.', 'Leggere i laboratori UniEmens e 770 e la copertura dei mesi.'], 'Saprai spiegare il ciclo completo e le verifiche di fine anno.'),
]
STORICO = [
    ('Conosciamo l’ambiente', 'Cominciamo dalle buste già presenti: osserviamo le voci del cedolino e ripartiamo dal lavoro salvato.', ['Controllare la situazione iniziale.', 'Leggere una busta di settembre.'], 'Saprai orientarti prima di inserire nuovi dati.'),
    ('Le assenze di ottobre', 'Ogni assenza ha un significato diverso: registriamola correttamente prima del calcolo delle paghe.', ['Registrare malattia, permessi e ferie.', 'Controllare date e approvazioni.'], 'Il gestionale dispone dei dati di presenza per ottobre.'),
    ('Le buste di ottobre', 'Passiamo dalle presenze ai cedolini: vedrai come gli apporti modificano i calcoli e perché bisogna controllare prima di chiudere.', ['Generare le buste.', 'Inserire straordinari, trasferte e premi.', 'Verificare, confermare e chiudere.'], 'Avrai completato l’elaborazione mensile.'),
    ('Dopo le paghe', 'Il lavoro non finisce con il netto: dobbiamo riconciliare i debiti, la contabilità e gli archivi del personale.', ['Leggere F24, contabilità e Libro unico.', 'Controllare ferie e visite mediche.'], 'Saprai collegare i cedolini agli obblighi e ai registri didattici.'),
    ('Novembre: variazioni e cessazioni', 'Oggi affrontiamo la trasformazione di un contratto e una dimissione, seguendo gli effetti sui calcoli mensili.', ['Registrare la trasformazione e la cessazione.', 'Elaborare e verificare paghe e liquidazione.', 'Controllare formazione e F24.'], 'Saprai distinguere un mese ordinario da uno con variazioni.'),
    ('Dicembre: tredicesima e conguaglio', 'Arriviamo alla parte conclusiva dell’anno: le retribuzioni extra e il conguaglio devono essere coerenti con i dati precedenti.', ['Elaborare tredicesima e paghe di dicembre.', 'Leggere il conguaglio.', 'Confermare e chiudere il gruppo.'], 'Saprai interpretare le differenze dai mesi ordinari.'),
    ('Verifiche di fine anno', 'Raccogliamo i risultati del lavoro e controlliamo le registrazioni finali prima di consegnare l’esercizio.', ['Contabilizzare dicembre.', 'Leggere Certificazione Unica e scadenziario.', 'Verificare il percorso e comunicare la conclusione.'], 'Il docente potrà verificare il lavoro effettivamente svolto.'),
]


def presentazioni(passi, completo):
    capitoli = list(dict.fromkeys(p['cap'] for p in passi))
    if capitoli == ["1 · Laboratorio specialistico"]:
        contenuti = [("I casi specialistici", "Esaminiamo tre casi con un nuovo cedolino, le imposte sostitutive del 2026, poi il dossier degli enti. Nessun dato storico sarà modificato.", ["Confrontare l’apprendistato con il rapporto ordinario.","Calcolare infortunio e congedo da fascicoli fittizi.","Verificare chi paga l’imposta al 5% e al 15% e calcolarla.","Controllare le quadrature del dossier."], "Sei verifiche operative, senza trasmissioni agli enti.")]
    else:
        contenuti = COMPLETO if completo else STORICO
    return {cap: dict(titolo=titolo, testo=testo, obiettivi=obiettivi, risultato=risultato)
            for cap, (titolo, testo, obiettivi, risultato) in zip(capitoli, contenuti)}
