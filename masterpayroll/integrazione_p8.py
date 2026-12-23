import json
from decimal import Decimal
from calendar import monthrange
from .models import CompetenzaP8Lab,PayslipLine

def voci(slip):
    if slip.credit_note or not slip.struct or slip.struct.code!="IT_ORD":
        return {}
    mese=slip.date_from.replace(day=1)
    pratiche=CompetenzaP8Lab.query.filter_by(workspace_id=slip.workspace_id,employee_id=slip.employee_id,mese_pagamento=mese,stato="confermata").all()
    if not pratiche:
        return {}
    if slip.date_from!=mese or slip.date_to!=mese.replace(day=monthrange(mese.year,mese.month)[1]):
        raise ValueError("P8 richiede un cedolino mensile completo.")
    out={}
    from .models import LiquidazioneP8Lab
    for p in pratiche:
        legame=LiquidazioneP8Lab.query.filter_by(workspace_id=p.workspace_id,competenza_id=p.id).first()
        if legame and legame.storno_id:
            continue
        if legame and legame.cedolino_id!=slip.id:
            raise ValueError("Competenza P8 già liquidata.")
        r=json.loads(p.risultato)
        if p.tipo=="quattordicesima":
            from .models import UtilizzoRateoP8Lab
            utilizzato=sum((u.importo for u in UtilizzoRateoP8Lab.query.filter_by(workspace_id=p.workspace_id,competenza_id=p.id)),Decimal(0))
            if utilizzato!=Decimal(r["lordo"]):
                raise ValueError("Ratei P8 non riservati integralmente.")
        for k,segno in (("lordo",1),("contributi",-1),("imposta",-1)):
            a=Decimal(r[k])*segno
            if a:
                out["P8_"+k.upper()+"_"+str(p.id)]=a
        azienda=Decimal(r.get("azienda",{}).get("contributi_ditta","0"))
        if azienda:
            out["P8_DITTA_"+str(p.id)]=azienda
    return out

def applica(slip):
    att=voci(slip)
    if not att:
        return
    net=[l for l in slip.line_ids if l.code=="NET"]
    if len(net)!=1:
        raise ValueError("P8 richiede una sola voce NET.")
    n=net[0]
    for code,a in att.items():
        l=PayslipLine(employee_id=slip.employee_id,contract_id=n.contract_id,code=code,name="Competenza P8: "+code,sequence=498,quantity=1,rate=100,amount=float(a),appears_on_payslip=True)
        l.compute_total()
        slip.line_ids.append(l)
    n.amount=float(Decimal(str(n.total))+sum(a for code,a in att.items() if not code.startswith("P8_DITTA_")))
    n.quantity=1
    n.rate=100
    n.compute_total()

def verifica(slip):
    if slip.credit_note:
        return
    att=voci(slip)
    eff=[l for l in slip.line_ids if l.code and l.code.startswith("P8_")]
    if len(eff)!=len(att) or {l.code:Decimal(str(l.total)) for l in eff}!=att:
        raise ValueError("Competenze P8 modificate: ricalcolare il cedolino.")

def proteggi(slip):
    if slip.state=="done" and any(l.code and l.code.startswith("P8_") for l in slip.line_ids):
        raise ValueError("Cedolino P8 confermato: rettifica dedicata non disponibile.")


def registra_liquidazioni(slip):
    from .models import LiquidazioneP8Lab,db
    if slip.credit_note or not slip.struct or slip.struct.code!="IT_ORD":
        return
    att=voci(slip)
    ids={int(k.rsplit("_",1)[1]) for k in att}
    if not ids:
        return
    for ident in ids:
        p=CompetenzaP8Lab.query.filter_by(workspace_id=slip.workspace_id,id=ident,employee_id=slip.employee_id).one()
        old=LiquidazioneP8Lab.query.filter_by(workspace_id=slip.workspace_id,competenza_id=ident).first()
        if old:
            if old.cedolino_id!=slip.id or old.storno_id:
                raise ValueError("Competenza già liquidata o stornata.")
        else:
            db.session.add(LiquidazioneP8Lab(workspace_id=slip.workspace_id,competenza_id=ident,cedolino_id=slip.id,snapshot=p.risultato))
    db.session.flush()

def prepara_storno(slip):
    from .models import LiquidazioneP8Lab
    ids={int(l.code.rsplit("_",1)[1]) for l in slip.line_ids if l.code and l.code.startswith("P8_")}
    rows=LiquidazioneP8Lab.query.filter_by(workspace_id=slip.workspace_id,cedolino_id=slip.id).all()
    if {r.competenza_id for r in rows}!=ids or any(r.storno_id for r in rows):
        raise ValueError("Storico P8 incompleto o già stornato.")
    return rows

def registra_storno(slip,refund,rows):
    from .models import db
    if refund.workspace_id!=slip.workspace_id or not refund.credit_note or refund.state!="done":
        raise ValueError("Nota di credito P8 non valida.")
    for r in rows:
        r.storno_id=refund.id
    db.session.flush()
