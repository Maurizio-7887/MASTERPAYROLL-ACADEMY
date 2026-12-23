import json
from .unilav import impronta
from .models import ComunicazioneUnilavLab

def valuta(ws,contract_id,risposte):
    rows=ComunicazioneUnilavLab.query.filter_by(workspace_id=ws,contract_id=contract_id).all()
    def valida(r):
        if r.stato!="accettata" or not r.ricevuta:
            return False
        d=json.loads(r.dati)
        ric=json.loads(r.ricevuta)
        return impronta(d)==r.impronta==ric.get("impronta") and ric.get("protocollo")=="LAB-UNILAV-"+str(r.id)
    ass=[r for r in rows if r.evento=="assunzione" and valida(r) and json.loads(r.dati)["inizio"]=="2027-01-01"]
    pro=[r for r in rows if r.evento=="proroga" and valida(r) and json.loads(r.dati)["nuova_fine"]=="2027-12-31"]
    rett=[r for r in rows if valida(r) and r.precedente_id and any(p.id==r.precedente_id and p.stato=="rettificata" for p in rows)]
    ann=[r for r in rows if r.stato=="annullata" and r.motivo_annullamento and r.ricevuta]
    esiti=[]
    for campo,ok,attesi in [
        ("assunzione",bool(ass),[json.loads(r.ricevuta)["protocollo"] for r in ass]),
        ("proroga",bool(pro),[json.loads(r.ricevuta)["protocollo"] for r in pro]),
        ("nuova_fine",bool(pro),["2027-12-31"]),
        ("rettifica_annullamento",bool(rett or ann),[str(r.id) for r in rett+ann])]:
        risposta=str(risposte.get(campo,"")).strip()[:100]
        esiti.append(dict(campo=campo,risposta=risposta,atteso=" / ".join(attesi),effettivo="Registrato" if ok else "Non registrato",punti=25 if ok and risposta in attesi else 0))
    return dict(punti=sum(e["punti"] for e in esiti),esiti=esiti)
