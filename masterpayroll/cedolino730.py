"""Adattatore didattico: voci fiscali nette, non imponibili retributivi."""
import json
from decimal import Decimal
from .assistenza730 import denaro

VOCI=(("P6_RIMB","rimborso","Rimborso assistenza fiscale",1),
      ("P6_DEB","trattenuta","Debito assistenza fiscale",-1),
      ("P6_ACC","secondo_acconto","Secondo acconto",-1),
      ("P6_INT","interessi","Interessi assistenza fiscale",-1))

def voci_cedolino(risultato):
    r=json.loads(risultato) if isinstance(risultato,str) else risultato
    righe=[dict(codice=codice,descrizione=nome,importo=denaro(r[chiave])*segno)
            for codice,chiave,nome,segno in VOCI]
    delta=sum((v["importo"] for v in righe),Decimal(0))
    if delta!=Decimal(str(r["variazione_netto"])):
        raise ValueError("Conguaglio 730 non quadrato.")
    return righe

def riconcilia(risultato,netto_originario,netto_finale,voci_effettive):
    base=denaro(netto_originario)
    finale=denaro(netto_finale)
    attese={v["codice"]:v["importo"] for v in voci_cedolino(risultato)}
    effettive={}
    for v in voci_effettive:
        codice=v["codice"]
        if codice not in attese or codice in effettive:
            raise ValueError("Voce fiscale sconosciuta o duplicata.")
        effettive[codice]=Decimal(str(v["importo"]))
    delta=sum(attese.values(),Decimal(0))
    return dict(voci_quadrate=all(effettive.get(k,Decimal(0))==v for k,v in attese.items()),
                netto_quadrato=base+delta==finale,netto_atteso=base+delta,
                variazione_netto=delta)

def prospetto_fiscale(risultato):
    r=json.loads(risultato) if isinstance(risultato,str) else risultato
    return dict(credito_f24=denaro(r["rimborso"]),debito_f24=denaro(r["trattenuta"])+denaro(r["secondo_acconto"])+denaro(r["interessi"]),
        dettaglio_cu={k:denaro(r[k]) for k in ("rimborso","trattenuta","secondo_acconto","interessi")},
        avviso="SIMULAZIONE DIDATTICA - NON INVIARE. Codici tributo e campi CU DA VERIFICARE.")
