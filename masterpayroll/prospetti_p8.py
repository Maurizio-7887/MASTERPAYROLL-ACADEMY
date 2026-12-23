from datetime import date
from calendar import monthrange
from decimal import Decimal
import json
from .models import Payslip,CompetenzaP8Lab

def prospetto(ws,anno,mese):
    righe=[]
    for s in Payslip.query.filter(Payslip.workspace_id==ws,Payslip.state=="done",Payslip.date_from>=date(anno,mese,1),Payslip.date_from<=date(anno,mese,monthrange(anno,mese)[1])):
        for p in CompetenzaP8Lab.query.filter_by(workspace_id=ws,employee_id=s.employee_id,mese_pagamento=date(anno,mese,1),stato="confermata"):
            r=json.loads(p.risultato)
            sg=-1 if s.credit_note else 1
            v={k:sg*Decimal(str(s.get_salary_line_total("P8_"+k.upper()+"_"+str(p.id))))*segno for k,segno in (("lordo",1),("contributi",-1),("imposta",-1))}
            if not any(v.values()):
                continue
            righe.append(dict(cedolino=s.id,pratica=p.id,regime=r["regime"],tipo=p.tipo,**v,netto=v["lordo"]-v["contributi"]-v["imposta"]))
    return dict(righe=righe,totali={k:sum((r[k] for r in righe),Decimal(0)) for k in ("lordo","contributi","imposta","netto")},avviso="SIMULAZIONE DIDATTICA - NON INVIARE. Tracciati F24, CU e UniEmens DA VERIFICARE.")
