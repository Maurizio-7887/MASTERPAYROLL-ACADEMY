import json
from datetime import date
from decimal import Decimal
from .models import Payslip,AutoliquidazioneInailLab,db
from .payroll import blocca_workspace
from .autoliquidazione_inail import autoliquidazione

def basi_annuali(ws,anno):
    if type(anno) is not int or not 2000<=anno<=2100:
        raise ValueError("Anno non valido.")
    righe={}
    for s in Payslip.query.filter(Payslip.workspace_id==ws,Payslip.state=="done",Payslip.date_from>=date(anno,1,1),Payslip.date_to<=date(anno,12,31)):
        r=righe.setdefault(s.employee_id,dict(imponibile=Decimal(0),premi=Decimal(0),cedolini=[]))
        sg=-1 if s.credit_note else 1
        for l in s.line_ids:
            if l.code=="IMP_PREV":
                r["imponibile"]+=sg*Decimal(str(l.total))
            elif l.code=="INAIL":
                r["premi"]+=sg*Decimal(str(l.total))
        r["cedolini"].append(s.id)
    return dict(righe=righe,imponibile_previdenziale=sum((r["imponibile"] for r in righe.values()),Decimal(0)),accantonamenti=sum((r["premi"] for r in righe.values()),Decimal(0)),avviso="Imponibile previdenziale indicativo: verificare la distinta base INAIL e la ripartizione PAT.")

def salva(ws,pat,rischio,**dati):
    blocca_workspace(ws)
    pat,rischio=pat.strip(),rischio.strip()
    if not pat or len(pat)>40 or not rischio or len(rischio)>100:
        raise ValueError("PAT e classificazione rischio obbligatorie.")
    r=autoliquidazione(**dati)
    p=AutoliquidazioneInailLab.query.filter_by(workspace_id=ws,anno=dati["anno"],pat=pat,rischio=rischio).first()
    if p and p.stato=="confermata":
        raise ValueError("Autoliquidazione confermata: rettifica dedicata necessaria.")
    if not p:
        p=AutoliquidazioneInailLab(workspace_id=ws,anno=dati["anno"],pat=pat,rischio=rischio)
        db.session.add(p)
    p.dati=json.dumps(dati,default=str,sort_keys=True)
    p.risultato=json.dumps(r,default=str,sort_keys=True)
    db.session.flush()
    return p

def conferma(ws,ident):
    blocca_workspace(ws)
    p=AutoliquidazioneInailLab.query.filter_by(workspace_id=ws,id=ident).first()
    if not p:
        raise ValueError("Autoliquidazione non disponibile.")
    r=autoliquidazione(**json.loads(p.dati))
    if json.loads(json.dumps(r,default=str))!=json.loads(p.risultato):
        raise ValueError("Risultato non coerente.")
    p.stato="confermata"
    db.session.flush()
    return p
