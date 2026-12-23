from decimal import Decimal
from datetime import date
from calendar import monthrange
from .models import Payslip
from .cedolino730 import VOCI

def prospetto(ws,anno,mese):
    d1=date(anno,mese,1)
    d2=date(anno,mese,monthrange(anno,mese)[1])
    righe=[]
    tot={c:Decimal(0) for c,_,_,_ in VOCI}
    for s in Payslip.query.filter(Payslip.workspace_id==ws,Payslip.state=="done",Payslip.date_from>=d1,Payslip.date_to<=d2):
        v={k:Decimal(0) for k in tot}
        for l in s.line_ids:
            if l.code in v:
                v[l.code]+=Decimal(str(l.total))*(-1 if s.credit_note else 1)
        if any(v.values()):
            for k in tot:
                tot[k]+=v[k]
            righe.append(dict(cedolino=s.id,dipendente=s.employee_id,voci=v,delta=sum(v.values())))
    return dict(righe=righe,totali=tot,credito_f24=tot["P6_RIMB"],debito_f24=-sum(tot[k] for k in ("P6_DEB","P6_ACC","P6_INT")),avviso="SIMULAZIONE DIDATTICA - NON INVIARE. Codici tributo e campi CU DA VERIFICARE.")
