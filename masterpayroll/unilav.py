"""SIMULAZIONE DIDATTICA - NON INVIARE. Nessuna trasmissione esterna."""
from datetime import date
import hashlib
import json

EVENTI=("assunzione","proroga","trasformazione","cessazione")

def prepara(evento,inizio,fine,tipo,decorrenza,nuova_fine=None,nuovo_tipo=None):
    if evento not in EVENTI or not isinstance(inizio,date) or not isinstance(decorrenza,date):
        raise ValueError("Evento o date non validi.")
    if fine and fine<inizio:
        raise ValueError("Fine contratto precedente all'inizio.")
    if evento=="assunzione":
        if decorrenza!=inizio or nuova_fine or nuovo_tipo:
            raise ValueError("Assunzione: decorrenza uguale all'inizio contrattuale.")
    elif evento=="proroga":
        if not fine or tipo!="determinato" or not nuova_fine or nuova_fine<=fine or decorrenza!=fine or nuovo_tipo:
            raise ValueError("Proroga: contratto a termine e nuova fine successiva alla precedente; decorrenza tecnica uguale alla fine precedente.")
    elif evento=="trasformazione":
        if tipo!="determinato" or nuovo_tipo!="indeterminato" or nuova_fine or decorrenza<inizio or (fine and decorrenza>fine):
            raise ValueError("Trasformazione didattica: da determinato a indeterminato nel periodo contrattuale.")
    elif evento=="cessazione":
        if decorrenza<inizio or (fine and decorrenza>fine) or nuova_fine or nuovo_tipo:
            raise ValueError("Cessazione fuori dal periodo contrattuale.")
    return dict(evento=evento,inizio=inizio.isoformat(),fine=fine.isoformat() if fine else None,tipo=tipo,
        decorrenza=decorrenza.isoformat(),nuova_fine=nuova_fine.isoformat() if nuova_fine else None,
        nuovo_tipo=nuovo_tipo,avviso="SIMULAZIONE DIDATTICA - NON INVIARE",termini="DA VERIFICARE")

def impronta(dati):
    return hashlib.sha256(json.dumps(dati,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()

def ricevuta(dati,identificativo):
    return dict(protocollo="LAB-UNILAV-"+str(identificativo),impronta=impronta(dati),esito="ACCETTATA IN SIMULAZIONE",
        avviso="SIMULAZIONE DIDATTICA - NON INVIARE")
