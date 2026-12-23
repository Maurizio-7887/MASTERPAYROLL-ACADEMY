from datetime import date
from decimal import Decimal
import json
from .models import ChiusuraAnnualeLab,ChiusuraMensileLab,db,now
from .controllo_mensile import controllo

def attiva(ws,anno):
    return ChiusuraAnnualeLab.query.filter_by(workspace_id=ws,anno=anno,riaperta_il=None).first()

def verifica(ws,anno):
    if not 2000<=anno<=2100:
        raise ValueError("Anno non valido.")
    mesi=[]
    anomalie=[]
    dare=avere=Decimal(0)
    for m in range(1,13):
        rows=ChiusuraMensileLab.query.filter_by(workspace_id=ws,mese=date(anno,m,1),riaperta_il=None).all()
        if len(rows)!=1:
            anomalie.append("Mese %02d: manca una chiusura univoca."%m)
            mesi.append(dict(mese=m,stato="da verificare"))
            continue
        r=rows[0]
        p=json.loads(r.snapshot)
        corrente=controllo(ws,anno,m)
        if p!=json.loads(json.dumps(corrente,default=str)):
            anomalie.append("Mese %02d: dati diversi dalla chiusura."%m)
        if not p["idoneo"] or not corrente["idoneo"]:
            anomalie.append("Mese %02d: anomalie contabili."%m)
        d,a=Decimal(p["totale"]["dare"]),Decimal(p["totale"]["avere"])
        dare+=d
        avere+=a
        mesi.append(dict(mese=m,stato="consolidato",chiusura_id=r.id,dare=d,avere=a))
    if dare!=avere:
        anomalie.append("Esercizio non quadrato.")
    return dict(anno=anno,mesi=mesi,dare=dare,avere=avere,differenza=dare-avere,anomalie=anomalie,idoneo=not anomalie)

def chiudi(ws,anno,autore):
    from .payroll import blocca_workspace
    blocca_workspace(ws)
    old=attiva(ws,anno)
    if old:
        return old
    p=verifica(ws,anno)
    if not p["idoneo"]:
        raise ValueError("; ".join(p["anomalie"]))
    r=ChiusuraAnnualeLab(workspace_id=ws,anno=anno,autore=str(autore)[:120],snapshot=json.dumps(p,default=str,sort_keys=True))
    db.session.add(r)
    db.session.flush()
    return r

def riapri(ws,ident,autore,motivo):
    from .payroll import blocca_workspace
    blocca_workspace(ws)
    r=ChiusuraAnnualeLab.query.filter_by(workspace_id=ws,id=ident,riaperta_il=None).first()
    if not r or len(motivo.strip())<10:
        raise ValueError("Chiusura non disponibile o motivazione insufficiente.")
    from .models import AperturaEsercizioLab
    if AperturaEsercizioLab.query.filter_by(workspace_id=ws,chiusura_id=r.id).first():
        raise ValueError('Esercizio successivo già aperto: rettifica controllata non ancora disponibile.')
    r.riaperta_il=now()
    r.riaperta_da=str(autore)[:120]
    r.motivo=motivo.strip()[:1000]
    db.session.flush()
    return r
