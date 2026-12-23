from collections import defaultdict
from datetime import date
from decimal import Decimal
from .models import Employee,Payslip,ProgressivoAnnuo
from .riepiloghi import dati_cu
from .controllo_mensile import cent

def prospetto(ws,anno):
    if not 2000<=anno<=2100:
        raise ValueError("Anno non valido.")
    d1,d2=date(anno,1,1),date(anno,12,31)
    slips=Payslip.query.filter(Payslip.workspace_id==ws,Payslip.state=="done",Payslip.date_from>=d1,Payslip.date_to<=d2).all()
    ids={s.employee_id for s in slips}|{p.employee_id for p in ProgressivoAnnuo.query.filter_by(workspace_id=ws,anno=anno)}
    per=defaultdict(lambda:defaultdict(Decimal))
    for s in slips:
        segno=-1 if s.credit_note else 1
        for l in s.line_ids:
            k=l.code or ""
            v=cent(l.total)*segno
            if k.startswith("P8_"):
                k=k.rsplit("_",1)[0]
            if k in ("P8_LORDO","P8_CONTRIBUTI","P8_IMPOSTA","P6_RIMB","P6_DEB","P6_ACC","P6_INT","NET","IMP_FISC","IMP_PREV","INPS_DIP","INPS_AGG","IRPEF","IRPEF13","IRPEF_CESS","CONG_IRPEF"):
                per[s.employee_id][k]+=v
    righe=[]
    tot=defaultdict(Decimal)
    for e in Employee.query.filter(Employee.workspace_id==ws,Employee.id.in_(ids)).order_by(Employee.last_name,Employee.first_name):
        cu=dati_cu(e,anno,ws)
        p=per[e.id]
        r=dict(employee_id=e.id,nome=e.name,imponibile_fiscale=cent(cu.get("IMP_FISC",0)),imponibile_previdenziale=cent(cu.get("IMP_PREV",0)),inps=cent(cu.get("INPS",0)),irpef=cent(cu.get("IRPEF",0)),netto=p["NET"],p8_lordo=p["P8_LORDO"],p8_contributi=-p["P8_CONTRIBUTI"],p8_imposta=-p["P8_IMPOSTA"],rimborso730=p["P6_RIMB"],trattenute730=-sum(p[k] for k in ("P6_DEB","P6_ACC","P6_INT")))
        for k,v in r.items():
            if isinstance(v,Decimal): tot[k]+=v
        righe.append(r)
    return dict(anno=anno,righe=righe,totali=dict(tot),avviso="SIMULAZIONE DIDATTICA - NON INVIARE. P8 separato dagli imponibili CU esistenti: integrazione normativa da verificare. Netto riferito ai soli cedolini presenti.")
