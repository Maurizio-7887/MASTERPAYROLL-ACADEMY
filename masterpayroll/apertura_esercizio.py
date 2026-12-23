from datetime import date
from decimal import Decimal
import json
from .models import AperturaEsercizioLab,PraticaTerziLab,RateoP8Lab,UtilizzoRateoP8Lab,CompetenzaP8Lab,LiquidazioneP8Lab,Payslip,ProgressivoAnnuo,db
from .chiusura_annuale import attiva,verifica
from .pratiche_terzi import rate_attive

def prospetto(ws,anno):
    if not 2001<=anno<=2100:
        raise ValueError("Anno non valido.")
    fine=date(anno-1,12,31)
    chiusura=attiva(ws,anno-1)
    anomalie=[]
    if not chiusura:
        anomalie.append("Esercizio precedente non consolidato.")
    elif not verifica(ws,anno-1)["idoneo"]:
        anomalie.append("Chiusura precedente non coerente.")
    terzi=[]
    for p in PraticaTerziLab.query.filter(PraticaTerziLab.workspace_id==ws,PraticaTerziLab.decorrenza<=fine).order_by(PraticaTerziLab.id):
        saldo=p.debito-sum((r.importo for r in rate_attive(ws,p.id) if r.mese<=fine),Decimal(0))
        if saldo<0:
            anomalie.append("Residuo P4 negativo.")
        if saldo>0:
            terzi.append(dict(id=p.id,employee_id=p.employee_id,creditore=p.creditore,residuo=saldo))
    ratei=[]
    for r in RateoP8Lab.query.filter(RateoP8Lab.workspace_id==ws,RateoP8Lab.mese<=fine).order_by(RateoP8Lab.id):
        utilizzato=Decimal(0)
        for u in UtilizzoRateoP8Lab.query.filter_by(workspace_id=ws,rateo_id=r.id):
            p=CompetenzaP8Lab.query.filter_by(workspace_id=ws,id=u.competenza_id).first()
            if not p or p.mese_pagamento>fine:
                continue
            l=LiquidazioneP8Lab.query.filter_by(workspace_id=ws,competenza_id=p.id).first()
            if not l:
                anomalie.append("Rateo P8 riservato ma non liquidato: "+str(p.id))
                continue
            storno=Payslip.query.filter_by(workspace_id=ws,id=l.storno_id).first() if l.storno_id else None
            if not storno or storno.date_to>fine:
                utilizzato+=u.importo
        saldo=r.importo-utilizzato
        if saldo<0:
            anomalie.append("Residuo P8 negativo.")
        if saldo>0:
            ratei.append(dict(id=r.id,employee_id=r.employee_id,residuo=saldo))
    if ProgressivoAnnuo.query.filter_by(workspace_id=ws,anno=anno).first():
        anomalie.append("Progressivi del nuovo anno già presenti: verificare origine.")
    if Payslip.query.filter(Payslip.workspace_id==ws,Payslip.date_from>=date(anno,1,1),Payslip.date_from<=date(anno,12,31),Payslip.state=="done").first():
        anomalie.append("Cedolini del nuovo anno già confermati.")
    return dict(anno=anno,chiusura_id=chiusura.id if chiusura else None,terzi=terzi,ratei=ratei,anomalie=anomalie,idoneo=not anomalie,avviso="Riporto documentale P4/P8: nessuna duplicazione dei registri. TFR e altri saldi non ancora riconciliati.")

def apri(ws,anno,autore):
    from .payroll import blocca_workspace
    blocca_workspace(ws)
    old=AperturaEsercizioLab.query.filter_by(workspace_id=ws,anno=anno).first()
    if old:
        return old
    p=prospetto(ws,anno)
    if not p["idoneo"]:
        raise ValueError("; ".join(p["anomalie"]))
    r=AperturaEsercizioLab(workspace_id=ws,anno=anno,chiusura_id=p["chiusura_id"],snapshot=json.dumps(p,default=str,sort_keys=True),autore=str(autore)[:120])
    db.session.add(r)
    db.session.flush()
    return r
