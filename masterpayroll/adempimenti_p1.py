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


def prospetti_didattici(workspace_id, anno, mese):
    r = riepilogo_recuperi(workspace_id, anno, mese)
    per_dipendente = {}
    for x in r["righe"]:
        d = per_dipendente.setdefault(x["dipendente_id"],
            dict(anticipo=Decimal("0"), diretto=Decimal("0"), integrazione=Decimal("0")))
        for k in d:
            d[k] += x[k]
    return dict(avviso=r["avviso"], anno=anno, mese=mese,
        f24=dict(sezione="INPS", recupero=r["recupero"], causale="DA VERIFICARE"),
        cu=[dict(dipendente_id=k, **v, annotazione="Riconciliazione mensile, non CU annuale")
            for k,v in sorted(per_dipendente.items())],
        uniemens=[dict(**x, causale="DA VERIFICARE") for x in r["righe"]])
