from decimal import Decimal
from .models import RateoP8Lab

def accantonamenti(ws,inizio,fine):
    if inizio>fine:
        raise ValueError("Periodo non valido.")
    rows=[]
    for r in RateoP8Lab.query.filter(RateoP8Lab.workspace_id==ws,RateoP8Lab.mese>=inizio,RateoP8Lab.mese<=fine).order_by(RateoP8Lab.mese,RateoP8Lab.id):
        if not r.importo:
            continue
        for conto,dare,avere in (("Costo quattordicesima",r.importo,Decimal(0)),("Debiti per quattordicesima maturata",Decimal(0),r.importo)):
            rows.append(dict(riferimento="RATEO-P8-"+str(r.id),mese=r.mese,employee_id=r.employee_id,conto=conto,dare=dare,avere=avere))
    return rows
