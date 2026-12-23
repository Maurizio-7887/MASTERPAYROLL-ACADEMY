from datetime import date
import json
from .models import ChiusuraMensileLab,db,now
from .controllo_mensile import controllo

def attiva(ws,mese):
    return ChiusuraMensileLab.query.filter_by(workspace_id=ws,mese=mese,riaperta_il=None).first()

def verifica_aperto(ws,inizio,fine):
    if not inizio or not fine:
        return
    if ChiusuraMensileLab.query.filter(ChiusuraMensileLab.workspace_id==ws,ChiusuraMensileLab.riaperta_il.is_(None),ChiusuraMensileLab.mese>=inizio.replace(day=1),ChiusuraMensileLab.mese<=fine.replace(day=1)).first():
        raise ValueError("Periodo paghe chiuso: riapertura motivata necessaria.")

def chiudi(ws,anno,mese,autore):
    from .payroll import blocca_workspace
    blocca_workspace(ws)
    periodo=date(anno,mese,1)
    old=attiva(ws,periodo)
    if old:
        return old
    p=controllo(ws,anno,mese)
    if not p["idoneo"]:
        raise ValueError("Chiusura non consentita: "+"; ".join(p["anomalie"]))
    r=ChiusuraMensileLab(workspace_id=ws,mese=periodo,snapshot=json.dumps(p,default=str,sort_keys=True),autore=str(autore)[:120])
    db.session.add(r)
    db.session.flush()
    return r

def riapri(ws,ident,autore,motivo):
    from .payroll import blocca_workspace
    blocca_workspace(ws)
    r=ChiusuraMensileLab.query.filter_by(workspace_id=ws,id=ident).first()
    if not r or r.riaperta_il or len(motivo.strip())<10:
        raise ValueError("Chiusura non disponibile o motivazione troppo breve.")
    from .chiusura_annuale import attiva as annuale_attiva
    if annuale_attiva(ws,r.mese.year):
        raise ValueError("Riaprire prima la chiusura annuale.")
    r.riaperta_il=now()
    r.riaperta_da=str(autore)[:120]
    r.motivo=motivo.strip()[:1000]
    db.session.flush()
    return r
