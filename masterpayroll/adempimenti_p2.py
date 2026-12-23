"""Riconciliazione didattica, non flussi ufficiali."""
from datetime import date
from calendar import monthrange
from decimal import Decimal
from .permessi104 import euro

def prospetti(workspace_id,anno,mese):
    from .models import Payslip
    d1=date(anno,mese,1)
    d2=date(anno,mese,monthrange(anno,mese)[1])
    righe=[]
    for s in Payslip.query.filter(Payslip.workspace_id==workspace_id,Payslip.state=="done",Payslip.date_to>=d1,Payslip.date_to<=d2).all():
        if not s.struct or s.struct.code!="IT_ORD":
            continue
        t=s.get_salary_line_total
        # Importi delle righe; per gli storni si richiede verifica esplicita.
        if s.credit_note and any(t(k) for k in ("P2_RID","P2_INPS","P2_DIRETTO")):
            raise ValueError("Storno P2: riconciliazione manuale necessaria.")
        anticipo=euro(Decimal(str(t("P2_INPS"))))
        diretto=euro(Decimal(str(t("P2_DIRETTO"))))
        riduzione=-euro(Decimal(str(t("P2_RID"))))
        if any((anticipo,diretto,riduzione)):
            righe.append(dict(cedolino_id=s.id,dipendente_id=s.employee_id,anticipo=anticipo,diretto=diretto,riduzione=riduzione,recupero=anticipo))
    return dict(f24=sum((r["recupero"] for r in righe),Decimal(0)),uniemens=righe,
        causale="DA VERIFICARE",avviso="SIMULAZIONE DIDATTICA - NON INVIARE")
