"""Blueprint «f24» — Versamenti F24 dai registri contributi.

Una cartella per attività: le pagine HTML sono in templates/f24/."""
from collections import defaultdict
from datetime import date
from flask import Response, abort, render_template, request
from ...models import (ContributionRegister, Payslip, month_bounds)
from ..comune import ws_query

from ..comune import area

bp = area("f24")

STATE_FILTERS = [("draft", "Bozza"), ("verify", "Revisione in attesa"), ("done", "Completata"),
                 ("cancel", "Rifiutata")]

def _pdf_response(data, filename):
    return Response(data, mimetype="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="{filename}"'})


def _movimenti_registri(slips, regs):
    """Importi orientati secondo il registro; le rettifiche mantengono il proprio segno."""
    per_reg = defaultdict(float)
    for s in slips:
        sign = -1 if s.credit_note else 1
        for ln in s.line_ids:
            r = regs.get(ln.register_id)
            if not r:
                continue
            if r.f24_sezione == "erario":
                val = -ln.total if r.f24_tipo == "debito" else ln.total
            elif r.f24_sezione == "inps":
                # Trattenute dipendente negative, contributi azienda positivi.
                val = -ln.total if r.f24_tipo == "debito" and ln.code in ("INPS_DIP", "INPS_AGG") else ln.total
            elif r.f24_sezione == "inail":
                val = ln.total
            else:
                val = abs(ln.total)
            per_reg[ln.register_id] += sign * val
    return {rid: round(v, 2) for rid, v in per_reg.items()}


def _periodo():
    periodi = sorted({(s.date_from.year, s.date_from.month) for s in ws_query(Payslip).filter_by(state="done")},
                     reverse=True)
    anno = request.args.get("anno", type=int) or (periodi[0][0] if periodi else date.today().year)
    mese = request.args.get("mese", type=int) or (periodi[0][1] if periodi else date.today().month)
    if not 1900 <= anno <= 9998 or not 1 <= mese <= 12:
        abort(400, "Periodo non valido.")
    return anno, mese, periodi


@bp.route("/f24")
def f24():
    anno, mese, periodi = _periodo()
    d1, d2 = month_bounds(date(anno, mese, 1))
    slips = (ws_query(Payslip).filter(Payslip.state == "done", Payslip.date_from >= d1, Payslip.date_to <= d2)
             .all())
    regs = {r.id: r for r in ws_query(ContributionRegister)}
    per_reg = _movimenti_registri(slips, regs)
    erario_debito, erario_credito, altri = [], [], []
    inps = inail = inps_credito = 0.0
    for rid, tot in per_reg.items():
        r = regs.get(rid)
        if not r:
            continue
        imp = tot
        if r.f24_sezione == "erario":
            (erario_credito if r.f24_tipo == "credito" else erario_debito).append((r, imp))
        elif r.f24_sezione == "inps":
            if r.f24_tipo == "credito":
                inps_credito += imp   # indennità anticipate per conto dell'INPS: si recuperano nel DM10
            else:
                inps += imp
        elif r.f24_sezione == "inail":
            inail += imp
        else:
            altri.append((r, imp))
    tot_deb = sum(i for _, i in erario_debito)
    tot_cred = sum(i for _, i in erario_credito)
    scad = date(anno + (mese == 12), mese % 12 + 1, 16)
    riep = []
    for s in sorted(slips, key=lambda s: (s.employee.name, s.id)):
        riep.append(s)
    return render_template("f24/f24.html", anno=anno, mese=mese, periodi=periodi, erario_debito=erario_debito,
                           erario_credito=erario_credito, inps=inps, inail=inail, altri=altri, tot_deb=tot_deb,
                           tot_cred=tot_cred, saldo=tot_deb - tot_cred + inps - inps_credito, scadenza=scad, slips=riep,
                           inps_credito=inps_credito)


@bp.route("/adempimenti-lab")
def adempimenti_lab():
    """Simula il controllo dei dati di partenza per adempimenti previdenziali e fiscali, non il tracciato ufficiale."""
    anno, mese, _ = _periodo()
    d1, d2 = month_bounds(date(anno, mese, 1))
    base = ws_query(Payslip).filter_by(state="done")
    mensili = base.filter(Payslip.date_from >= d1, Payslip.date_to <= d2).all()
    annuali = base.filter(Payslip.date_from >= date(anno, 1, 1), Payslip.date_to <= date(anno, 12, 31)).all()
    regs = {r.id: r for r in ws_query(ContributionRegister)}
    righe = {}
    for slip in mensili:
        sign = -1 if slip.credit_note else 1
        r = righe.setdefault(slip.employee_id, {"matricola": slip.employee.registration_number or "",
                 "nome": slip.employee.name, "imponibile": 0., "dip": 0., "azienda": 0., "anticipi": 0.})
        for campo, codici in (("imponibile", ("IMP_PREV",)), ("dip", ("INPS_DIP", "INPS_AGG")),
                                ("azienda", ("INPS_DITTA",)), ("anticipi", ("MAL_INPS",))):
            r[campo] += sign * (-1 if campo == "dip" else 1) * sum(ln.total for ln in slip.line_ids if ln.code in codici)
    elenco = sorted(righe.values(), key=lambda r: (r["matricola"], r["nome"]))
    tot = {k: round(sum(r[k] for r in elenco), 2) for k in ("imponibile", "dip", "azienda", "anticipi")}
    tot["saldo"] = round(tot["dip"] + tot["azienda"] - tot["anticipi"], 2)
    movimenti = _movimenti_registri(annuali, regs)
    ritenute = [(regs[rid], val) for rid, val in sorted(movimenti.items()) if regs[rid].f24_sezione == "erario"]
    mesi_presenti = sorted({s.date_from.month for s in annuali})
    return render_template("f24/adempimenti_lab.html", anno=anno, mese=mese, elenco=elenco, tot=tot,
                           ritenute=ritenute, mesi_presenti=mesi_presenti, mensili=mensili, annuali=annuali)
