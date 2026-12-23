"""Prospetto previdenziale didattico P1, senza generazione di flussi ufficiali."""
from decimal import Decimal, ROUND_HALF_UP
from calendar import monthrange
from datetime import date

def _euro(v):
    return Decimal(str(v)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

def riepilogo_recuperi(workspace_id, anno, mese):
    from .models import Payslip
    d1 = date(anno, mese, 1)
    d2 = date(anno, mese, monthrange(anno, mese)[1])
    slips = Payslip.query.filter(
        Payslip.workspace_id == workspace_id, Payslip.state == "done",
        Payslip.date_to >= d1, Payslip.date_to <= d2).order_by(Payslip.id).all()
    righe = []
    for s in slips:
        if not s.struct or s.struct.code != "IT_ORD":
            continue
        segno = -1 if s.credit_note else 1
        t = s.get_salary_line_total
        anticipo = _euro(t("P1_INPS")) * segno
        diretto = _euro(t("P1_DIRETTO")) * segno
        integrazione = _euro(t("P1_DITTA")) * segno
        if not any((anticipo, diretto, integrazione, t("P1_RID"))):
            continue
        righe.append(dict(cedolino_id=s.id, dipendente_id=s.employee_id,
                          anticipo=anticipo, diretto=diretto, integrazione=integrazione,
                          recupero=anticipo))
    totale = sum((r["recupero"] for r in righe), Decimal("0.00"))
    return dict(anno=anno, mese=mese, righe=righe, recupero=totale,
                codice_uniemens="DA VERIFICARE", codice_f24="DA VERIFICARE",
                avviso="SIMULAZIONE DIDATTICA - NON INVIARE")
