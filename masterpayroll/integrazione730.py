from datetime import date
from calendar import monthrange
from decimal import Decimal
from .models import Pratica730Lab,Conguaglio730Lab,PayslipLine,Payslip
from .cedolino730 import voci_cedolino

def conguaglio(slip):
    if slip.credit_note or not slip.struct or slip.struct.code!="IT_ORD":
        return None
    mese=slip.date_from.replace(day=1)
    p=Pratica730Lab.query.filter_by(workspace_id=slip.workspace_id,employee_id=slip.employee_id,anno=mese.year).first()
    if not p or mese<p.primo_mese:
        return None
    if slip.date_from!=mese or slip.date_to!=date(mese.year,mese.month,monthrange(mese.year,mese.month)[1]):
        raise ValueError("P6 richiede un cedolino mensile intero.")
    r=Conguaglio730Lab.query.filter_by(workspace_id=slip.workspace_id,pratica_id=p.id,mese=mese).first()
    if not r:
        raise ValueError("Registrare prima il conguaglio 730 del mese.")
    return r

def applica(slip):
    r=conguaglio(slip)
    if not r:
        return
    net=[l for l in slip.line_ids if l.code=="NET"]
    if len(net)!=1:
        raise ValueError("P6 richiede una sola voce NET.")
    v=voci_cedolino(r.risultato)
    base=Decimal(str(net[0].total))
    delta=sum(x["importo"] for x in v)
    if base<r.capienza_netto or base+delta<0:
        raise ValueError("Capienza 730 superiore al netto disponibile dopo P4.")
    for x in v:
        if x["importo"]:
            l=PayslipLine(code=x["codice"],name=x["descrizione"],sequence=499,quantity=1,rate=100,amount=float(x["importo"]))
            l.compute_total()
            slip.line_ids.append(l)
    net[0].amount=float(base+delta)
    net[0].compute_total()

def verifica(slip):
    if slip.credit_note:
        return
    r=conguaglio(slip)
    eff=[l for l in slip.line_ids if l.code.startswith("P6_")]
    att={x["codice"]:x["importo"] for x in voci_cedolino(r.risultato) if x["importo"]} if r else {}
    if len(eff)!=len(att) or {l.code:Decimal(str(l.total)) for l in eff}!=att:
        raise ValueError("Conguaglio 730 modificato: ricalcolare il cedolino.")
    if r:
        net=[l for l in slip.line_ids if l.code=="NET"]
        if len(net)!=1 or Decimal(str(net[0].total))-sum(att.values())<r.capienza_netto:
            raise ValueError("Capienza 730 non coerente con il cedolino.")

def proteggi(slip):
    if slip.state=="done" and any(l.code.startswith("P6_") for l in slip.line_ids):
        raise ValueError("Cedolino P6 confermato: rettifica fiscale dedicata non ancora disponibile.")
