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
    for p in pratiche:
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
    n.amount=float(Decimal(str(n.total))+sum(att.values()))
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
