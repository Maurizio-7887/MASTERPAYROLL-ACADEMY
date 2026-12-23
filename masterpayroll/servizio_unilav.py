import json
from datetime import date
from .models import Contract,ComunicazioneUnilavLab,db
from .unilav import prepara,impronta,ricevuta
from .payroll import blocca_workspace

def trova(ws,ident):
    c=ComunicazioneUnilavLab.query.filter_by(workspace_id=ws,id=ident).first()
    if not c:
        raise ValueError("Comunicazione non disponibile.")
    return c

def crea(ws,contract_id,evento,decorrenza,nuova_fine=None,nuovo_tipo=None,precedente_id=None):
    blocca_workspace(ws)
    contratto=Contract.query.filter_by(workspace_id=ws,id=contract_id).first()
    if not contratto:
        raise ValueError("Contratto non disponibile.")
    precedente=trova(ws,precedente_id) if precedente_id else None
    if precedente and (precedente.stato!="accettata" or precedente.contract_id!=contract_id or precedente.evento!=evento):
        raise ValueError("Rettifica non consentita.")
    dati=prepara(evento,contratto.date_start,contratto.date_end,contratto.contract_type,decorrenza,nuova_fine,nuovo_tipo)
    dati.update(contract_id=contratto.id,employee_id=contratto.employee_id,precedente_id=precedente_id)
    h=impronta(dati)
    esistente=ComunicazioneUnilavLab.query.filter_by(workspace_id=ws,contract_id=contract_id,impronta=h).first()
    if esistente:
        return esistente
    if precedente and ComunicazioneUnilavLab.query.filter_by(workspace_id=ws,precedente_id=precedente.id,stato="bozza").first():
        raise ValueError("Esiste già una rettifica in bozza.")
    c=ComunicazioneUnilavLab(workspace_id=ws,contract_id=contract_id,evento=evento,decorrenza=decorrenza,
        dati=json.dumps(dati,ensure_ascii=False),impronta=h,stato="bozza",precedente_id=precedente_id)
    db.session.add(c)
    db.session.flush()
    return c

def accetta(ws,ident):
    blocca_workspace(ws)
    c=trova(ws,ident)
    if c.stato=="accettata":
        return c
    if c.stato!="bozza":
        raise ValueError("Solo le bozze possono essere accettate.")
    d=json.loads(c.dati)
    if impronta(d)!=c.impronta:
        raise ValueError("Integrità comunicazione non verificata.")
    contratto=Contract.query.filter_by(workspace_id=ws,id=c.contract_id).first()
    if not contratto or contratto.employee_id!=d["employee_id"]:
        raise ValueError("Contratto non disponibile.")
    if (contratto.date_start.isoformat(),contratto.date_end.isoformat() if contratto.date_end else None,contratto.contract_type)!=(d["inizio"],d["fine"],d["tipo"]):
        raise ValueError("Contratto modificato: predisporre una nuova comunicazione.")
    if c.precedente_id:
        p=trova(ws,c.precedente_id)
        if p.stato!="accettata":
            raise ValueError("Comunicazione precedente non rettificabile.")
        p.stato="rettificata"
    else:
        if ComunicazioneUnilavLab.query.filter_by(workspace_id=ws,contract_id=c.contract_id,evento=c.evento,decorrenza=c.decorrenza,stato="accettata").first():
            raise ValueError("Evento già comunicato: utilizzare rettifica.")
    c.ricevuta=json.dumps(ricevuta(d,c.id),ensure_ascii=False)
    c.stato="accettata"
    db.session.flush()
    return c

def annulla(ws,ident,motivo):
    blocca_workspace(ws)
    c=trova(ws,ident)
    motivo=str(motivo or "").strip()
    if c.stato=="annullata":
        return c
    if c.stato not in ("bozza","accettata") or not motivo or len(motivo)>500:
        raise ValueError("Annullamento non consentito o motivo mancante.")
    if ComunicazioneUnilavLab.query.filter_by(workspace_id=ws,precedente_id=c.id,stato="bozza").first():
        raise ValueError("Annullare prima la rettifica in bozza.")
    c.motivo_annullamento=motivo
    c.stato="annullata"
    db.session.flush()
    return c
