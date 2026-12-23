"""SIMULAZIONE DIDATTICA - NON INVIARE. Non genera flussi ufficiali."""
from datetime import date
from calendar import monthrange
from decimal import Decimal
from .cassa_integrazione import euro

def riga(s):
    segno=-1 if s.credit_note else 1
    def t(k):
        return euro(Decimal(str(s.get_salary_line_total(k))))*segno
    rid=-t("P3_RID")
    ant=t("P3_INPS")
    diretto=t("P3_DIRETTO")
    if not any((rid,ant,diretto)):
        return None
    if any(v*segno<0 for v in (rid,ant,diretto)) or (ant and diretto) or abs(ant+diretto)>abs(rid):
        raise ValueError("Cedolino P3 incoerente.")
    return dict(cedolino_id=s.id,dipendente_id=s.employee_id,riduzione=rid,anticipo=ant,diretto=diretto,
        recupero=ant,netto_cedolino=t("NET"),storno=s.credit_note)

def prospetti(workspace_id,anno,mese):
    from .models import Payslip
    d1=date(anno,mese,1)
    d2=date(anno,mese,monthrange(anno,mese)[1])
    righe=[]
    for s in Payslip.query.filter(Payslip.workspace_id==workspace_id,Payslip.state=="done",Payslip.date_to>=d1,Payslip.date_to<=d2).all():
        if s.struct and s.struct.code=="IT_ORD":
            r=riga(s)
            if r:
                righe.append(r)
    zero=Decimal(0)
    credito=sum((r["recupero"] for r in righe),zero)
    return dict(f24=credito,uniemens=righe,credito_inps=credito,cu=righe,
        causale="DA VERIFICARE",avviso="SIMULAZIONE DIDATTICA - NON INVIARE",
        nota_cu="Importi di controllo, non campi CU ufficiali. Il pagamento diretto non è certificato dal datore in questo prospetto.",
        nota_netto="Il netto del cedolino non comprende il netto del pagamento diretto INPS, non determinabile senza i relativi dati fiscali.")
