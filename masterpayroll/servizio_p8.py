import json
from datetime import date
from .models import Employee,CompetenzaP8Lab,Payslip,db
from .payroll import blocca_workspace
from .mensilita_aggiuntive import quattordicesima,arretrati

def _calcola_base(tipo,dati,mese):
    if not isinstance(mese,date) or mese.day!=1:
        raise ValueError("Indicare il primo giorno del mese di pagamento.")
    if tipo=="quattordicesima":
        d=dict(dati)
        contributi=d.pop("contributi",None)
        aliquota=d.pop("aliquota",None)
        r=quattordicesima(**d)
        if contributi is None or aliquota is None:
            raise ValueError("Indicare contributi e aliquota didattica della quattordicesima.")
        fiscale=arretrati(anno_competenza=mese.year,anno_pagamento=mese.year,lordo=r["residuo"],contributi=contributi,aliquota=aliquota,regime="ordinario",fonte=d["fonte"])
        return dict(r,**fiscale)
    if tipo=="arretrati":
        if dati.get("anno_pagamento")!=mese.year:
            raise ValueError("Anno di pagamento non coerente.")
        return arretrati(**dati)
    raise ValueError("Tipo competenza non valido.")

def calcola(tipo,dati,mese):
    d=dict(dati)
    azienda=d.pop("azienda",None)
    r=_calcola_base(tipo,d,mese)
    if azienda is not None:
        from .contributi_p8 import calcola as calcola_azienda
        r["azienda"]=calcola_azienda(lordo=r["lordo"],**azienda)
    return r

def serializza(d):
    return json.dumps(d,default=str,sort_keys=True)

def salva(ws,employee_id,riferimento,tipo,mese,dati):
    blocca_workspace(ws)
    if not Employee.query.filter_by(workspace_id=ws,id=employee_id).first():
        raise ValueError("Dipendente non disponibile.")
    riferimento=riferimento.strip()
    if not riferimento or len(riferimento)>100:
        raise ValueError("Riferimento obbligatorio.")
    risultato=calcola(tipo,dati,mese)
    p=CompetenzaP8Lab.query.filter_by(workspace_id=ws,employee_id=employee_id,riferimento=riferimento).first()
    if p and p.stato=="confermata":
        if p.tipo==tipo and p.mese_pagamento==mese and p.dati==serializza(dati):
            return p
        raise ValueError("Competenza confermata: occorre una rettifica.")
    if not p:
        p=CompetenzaP8Lab(workspace_id=ws,employee_id=employee_id,riferimento=riferimento)
        db.session.add(p)
    p.tipo,p.mese_pagamento,p.dati,p.risultato=tipo,mese,serializza(dati),serializza(risultato)
    db.session.flush()
    return p

def conferma(ws,ident):
    blocca_workspace(ws)
    p=CompetenzaP8Lab.query.filter_by(workspace_id=ws,id=ident).first()
    if not p:
        raise ValueError("Competenza non disponibile.")
    if p.stato=="confermata":
        return p
    if Payslip.query.filter(Payslip.workspace_id==ws,Payslip.employee_id==p.employee_id,Payslip.state=="done",Payslip.date_from<=p.mese_pagamento,Payslip.date_to>=p.mese_pagamento).first():
        raise ValueError("Periodo già confermato: occorre una rettifica.")
    if serializza(calcola(p.tipo,json.loads(p.dati),p.mese_pagamento))!=p.risultato:
        raise ValueError("Calcolo non coerente.")
    with db.session.begin_nested():
        p.stato="confermata"
        db.session.flush()
        if p.tipo=="quattordicesima":
            from .registro_ratei_p8 import riserva
            riserva(ws,p.id)
    return p


def riapri(ws,ident,motivo):
    from .models import UtilizzoRateoP8Lab,LiquidazioneP8Lab
    blocca_workspace(ws)
    p=CompetenzaP8Lab.query.filter_by(workspace_id=ws,id=ident,stato="confermata").first()
    if p and LiquidazioneP8Lab.query.filter_by(workspace_id=ws,competenza_id=p.id).first():
        raise ValueError("Competenza già liquidata: utilizzare una nuova pratica dopo lo storno.")
    if not p or not motivo.strip():
        raise ValueError("Competenza o motivazione non valida.")
    if Payslip.query.filter(Payslip.workspace_id==ws,Payslip.employee_id==p.employee_id,Payslip.state.in_(("done","verify")),Payslip.date_from<=p.mese_pagamento,Payslip.date_to>=p.mese_pagamento).first():
        raise ValueError("Cedolino elaborato: rettifica dedicata necessaria.")
    from .models import RettificaP8Lab
    db.session.add(RettificaP8Lab(workspace_id=ws,competenza_id=p.id,motivo=motivo[:500],snapshot=serializza(dict(dati=json.loads(p.dati),risultato=json.loads(p.risultato)))))
    UtilizzoRateoP8Lab.query.filter_by(workspace_id=ws,competenza_id=p.id).delete()
    p.stato="bozza"
    db.session.flush()
    return p
