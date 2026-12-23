from datetime import date
from decimal import Decimal
import json
from .models import RateoP8Lab,UtilizzoRateoP8Lab,CompetenzaP8Lab,db
from .payroll import blocca_workspace
from .ratei_p8 import da_contratti
from .assistenza730 import denaro

def registra(ws,employee_id,inizio,fine,soglia,fonte):
    blocca_workspace(ws)
    from .chiusura_mensile import verifica_aperto
    verifica_aperto(ws,inizio,fine)
    p=da_contratti(ws,employee_id,inizio,fine,soglia,fonte)
    for r in p["righe"]:
        mese=date.fromisoformat(r["mese"])
        old=RateoP8Lab.query.filter_by(workspace_id=ws,employee_id=employee_id,mese=mese).first()
        if old:
            if old.importo!=r["rateo"] or old.fonte!=fonte:
                raise ValueError("Rateo già registrato con valori diversi: rettifica necessaria.")
        else:
            db.session.add(RateoP8Lab(workspace_id=ws,employee_id=employee_id,mese=mese,importo=r["rateo"],fonte=fonte))
    db.session.flush()
    return p

def saldo(ws,employee_id,fino=None):
    q=RateoP8Lab.query.filter_by(workspace_id=ws,employee_id=employee_id)
    if fino:
        q=q.filter(RateoP8Lab.mese<=fino)
    righe=[]
    for r in q.order_by(RateoP8Lab.mese).all():
        from .models import LiquidazioneP8Lab
        usati=sum((u.importo for u in UtilizzoRateoP8Lab.query.filter_by(workspace_id=ws,rateo_id=r.id) if not LiquidazioneP8Lab.query.filter(LiquidazioneP8Lab.workspace_id==ws,LiquidazioneP8Lab.competenza_id==u.competenza_id,LiquidazioneP8Lab.storno_id.isnot(None)).first()),Decimal(0))
        righe.append(dict(id=r.id,mese=r.mese,maturato=r.importo,utilizzato=usati,residuo=r.importo-usati))
    return dict(righe=righe,**{k:sum((r[k] for r in righe),Decimal(0)) for k in ("maturato","utilizzato","residuo")})

def riserva(ws,ident):
    blocca_workspace(ws)
    p=CompetenzaP8Lab.query.filter_by(workspace_id=ws,id=ident,tipo="quattordicesima",stato="confermata").first()
    if not p:
        raise ValueError("Competenza confermata non disponibile.")
    importo=denaro(json.loads(p.risultato)["lordo"])
    old=UtilizzoRateoP8Lab.query.filter_by(workspace_id=ws,competenza_id=p.id).all()
    if old:
        if sum((u.importo for u in old),Decimal(0))!=importo:
            raise ValueError("Utilizzo già registrato con importo differente.")
        return old
    s=saldo(ws,p.employee_id,p.mese_pagamento)
    if s["residuo"]<importo:
        raise ValueError("Ratei disponibili insufficienti.")
    residuo=importo
    rows=[]
    for r in s["righe"]:
        quota=min(residuo,r["residuo"])
        if quota>0:
            u=UtilizzoRateoP8Lab(workspace_id=ws,competenza_id=p.id,rateo_id=r["id"],importo=quota)
            db.session.add(u)
            rows.append(u)
            residuo-=quota
    db.session.flush()
    return rows
