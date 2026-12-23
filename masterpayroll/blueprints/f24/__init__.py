"""Blueprint «f24» — Versamenti F24 dai registri contributi.

Una cartella per attività: le pagine HTML sono in templates/f24/."""
from collections import defaultdict
import csv
import io
import zipfile
from datetime import date, timedelta
from flask import Response, abort, g, render_template, request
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
    from ...raccordo_p8 import raccordo
    p8=raccordo(slips)
    p8_inps=float(p8["totali"]["contributi_dipendente"]+p8["totali"]["contributi_ditta"])
    p8_erario=float(p8["totali"]["ritenute_ordinarie"]+p8["totali"]["ritenute_separate"])
    tot_deb = sum(i for _, i in erario_debito)
    tot_cred = sum(i for _, i in erario_credito)
    scad = date(anno + (mese == 12), mese % 12 + 1, 16)
    from ...hr_service import italian_holidays
    festivita = {d for d, _ in italian_holidays(scad.year)}
    while scad.weekday() >= 5 or scad in festivita:
        scad += timedelta(days=1)
    riep = []
    for s in sorted(slips, key=lambda s: (s.employee.name, s.id)):
        riep.append(s)
    return render_template("f24/f24.html", anno=anno, mese=mese, periodi=periodi, erario_debito=erario_debito,
                           erario_credito=erario_credito, inps=inps, inail=inail, altri=altri, tot_deb=tot_deb,
                           tot_cred=tot_cred, saldo=tot_deb - tot_cred + inps - inps_credito, scadenza=scad, slips=riep,
                           inps_credito=inps_credito,p8=p8,p8_inps=p8_inps,p8_erario=p8_erario,saldo_integrato=tot_deb-tot_cred+inps-inps_credito+p8_inps+p8_erario)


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
                                ("azienda", ("INPS_DITTA",)), ("anticipi", ("MAL_INPS", "CONG_INPS", "P1_INPS", "P2_INPS", "P3_INPS"))):
            r[campo] += sign * (-1 if campo == "dip" else 1) * sum(ln.total for ln in slip.line_ids if ln.code in codici)
    elenco = sorted(righe.values(), key=lambda r: (r["matricola"], r["nome"]))
    tot = {k: round(sum(r[k] for r in elenco), 2) for k in ("imponibile", "dip", "azienda", "anticipi")}
    tot["saldo"] = round(tot["dip"] + tot["azienda"] - tot["anticipi"], 2)
    movimenti = _movimenti_registri(annuali, regs)
    ritenute = [(regs[rid], val) for rid, val in sorted(movimenti.items()) if regs[rid].f24_sezione == "erario"]
    mesi_presenti = sorted({s.date_from.month for s in annuali})
    from ...riepiloghi import dati_cu, dipendenti_anno
    cu = [(e, dati_cu(e, anno, g.ws.id)) for e in dipendenti_anno(g.ws.id, anno)]
    m_reg = _movimenti_registri(mensili, regs)
    f24_righe = [(regs[rid], val) for rid, val in sorted(m_reg.items()) if regs[rid].f24_sezione in ("inps", "erario")]
    f24_saldo = round(sum(v if r.f24_tipo == "debito" else -v for r,v in f24_righe), 2)
    inail = sum(val for rid,val in movimenti.items() if regs[rid].f24_sezione == "inail")
    inail_base = sum((-1 if s.credit_note else 1)*s.get_salary_line_total("IMP_PREV") for s in annuali
                     if s.contract and s.contract.contract_type != "apprendistato")
    from ...raccordo_p8 import raccordo
    p8_mese=raccordo(mensili)
    p8_anno=raccordo(annuali)
    p8t=p8_mese["totali"]
    integrati={eid:dict(r) for eid,r in righe.items()}
    for r in p8_mese["righe"]:
        dest=integrati[r["employee_id"]]
        for k,p in (("imponibile","imponibile_previdenziale"),("dip","contributi_dipendente"),("azienda","contributi_ditta")):
            dest[k]=round(dest[k]+float(r[p]),2)
    elenco_integrato=sorted(integrati.values(),key=lambda r:(r["matricola"],r["nome"]))
    tot_integrato=dict(tot)
    for k,p in (("imponibile","imponibile_previdenziale"),("dip","contributi_dipendente"),("azienda","contributi_ditta")):
        tot_integrato[k]=round(tot[k]+float(p8t[p]),2)
    tot_integrato["saldo"]=round(tot_integrato["dip"]+tot_integrato["azienda"]-tot_integrato["anticipi"],2)
    f24_integrato=round(f24_saldo+float(p8t["contributi_dipendente"]+p8t["contributi_ditta"]+p8t["ritenute_ordinarie"]+p8t["ritenute_separate"]),2)
    if request.args.get("formato") == "zip":
        def csv_bytes(headers, rows):
            out = io.StringIO()
            w = csv.writer(out, delimiter=";")
            w.writerow(headers)
            def cell(v):
                if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@")):
                    return "'" + v
                return v
            w.writerows([[cell(v) for v in row] for row in rows])
            return out.getvalue().encode("utf-8-sig")
        zbuf = io.BytesIO()
        with zipfile.ZipFile(zbuf, "w", zipfile.ZIP_DEFLATED) as z:
            fields = ("matricola", "nome", "imponibile", "dip", "azienda", "anticipi")
            z.writestr("01_uniemens_DATI_LAB.csv", csv_bytes(fields, ([r[k] for k in fields] for r in elenco)))
            z.writestr("01_uniemens_INTEGRATO_LAB.csv",csv_bytes(fields,([r[k] for k in fields] for r in elenco_integrato)))
            z.writestr("02_F24_DATI_LAB.csv", csv_bytes(["sezione","registro","codice","tipo","movimento"],
                     ([r.f24_sezione,r.name,r.f24_codice,r.f24_tipo,v] for r,v in f24_righe)))
            campi_cu = ("IMP_FISC","IRPEF","IMP_PREV","INPS","ADD_REG","ADD_COM","ADD","TRATT_INT","CUNEO","TFR","RIT_TFR","IMP_SOST5","SOST5","IMP_SOST15","SOST15","P6_RIMB","P6_DEB","P6_ACC","P6_INT")
            z.writestr("03_CU_DATI_LAB.csv", csv_bytes(["matricola","dipendente", *campi_cu],
                     ([e.registration_number,e.name,*(d.get(k,0) for k in campi_cu)] for e,d in cu)))
            z.writestr("04_770_DATI_LAB.csv", csv_bytes(["registro","codice","tipo","movimento_annuale"],
                     ([r.name,r.f24_codice,r.f24_tipo,v] for r,v in ritenute)))
            z.writestr("05_INAIL_DATI_LAB.csv", csv_bytes(["anno","imponibile_non_apprendisti","ratei_inail_registrati"],
                     [[anno,round(inail_base,2),round(inail,2)]]))
            z.writestr("06_LUL_RIGHE_CEDOLINI_LAB.csv", csv_bytes(["matricola","cedolino","dal","al","segno","codice_voce","descrizione","totale"],
                     ([s.employee.registration_number,s.number,s.date_from,s.date_to,-1 if s.credit_note else 1,ln.code,ln.name,
                       round(ln.total*(-1 if s.credit_note else 1),2)] for s in mensili for ln in s.line_ids)))
            campi_p8=("cedolino","employee_id","pratica","regime","imponibile_previdenziale","contributi_dipendente","imponibile_ordinario","imponibile_separato","ritenute_ordinarie","ritenute_separate","netto","contributi_ditta","costo_incrementale")
            for periodo,p8 in (("mensile",p8_mese),("annuale",p8_anno)):
                z.writestr("07_P8_"+periodo+"_DATI_LAB.csv",csv_bytes(campi_p8,([r[k] for k in campi_p8] for r in p8["righe"])))
                z.writestr("P8_"+periodo+"_AVVISI.txt",p8["avviso"]+"\n"+"\n".join(p8["anomalie"]))
            z.writestr("LEGGIMI.txt", f"SIMULAZIONE DIDATTICA - NON INVIARE. Anno {anno}, mese {mese}. Mesi con cedolini: {mesi_presenti}. "
                       f"Saldo F24 teorico: {f24_saldo:.2f}. Non contiene quietanze o pagamenti reali, dichiarazioni ufficiali o controlli ministeriali. "
                       "CU include i progressivi disponibili e le voci P6 separatamente; P8 richiede raccordo fiscale e previdenziale da verificare. 770 e INAIL includono solo cedolini confermati. LUL: righe di busta, non libro unico ufficiale. "
                       "Per INAIL occorrono basi di calcolo ufficiali, PAT, tasso, agevolazioni, rata e regolazione. "
                       "Controllare i mesi mancanti, i dati di identificazione e gli eventi particolari prima di simulare la consegna.")
        from ..esercizio import attivo
        if attivo() == "laboratorio-specialistico" and elenco:
            from ...models import EsercizioSpunta, db
            if not g.ws_altrui and not ws_query(EsercizioSpunta).filter_by(esercizio="laboratorio-specialistico",passo="dossier").first():
                db.session.add(EsercizioSpunta(workspace_id=g.ws.id,esercizio="laboratorio-specialistico",passo="dossier"))
                db.session.commit()
        return Response(zbuf.getvalue(), mimetype="application/zip", headers={"Content-Disposition": f'attachment; filename="dossier_paghe_LAB_{anno}_{mese:02d}.zip"'})
    # Verifica formativa del saldo riportato da una quietanza fittizia: nessun versamento registrato.
    import math
    prova = request.args.get("saldo_prova", "").replace(",", ".")
    esito = None
    if prova:
        try:
            v = float(prova)
            esito = "Quadratura corretta." if math.isfinite(v) and abs(v-f24_saldo) < .011 else "Saldo non coerente: ricontrolla debiti e crediti."
        except ValueError:
            esito = "Inserisci un importo numerico."
    return render_template("f24/adempimenti_lab.html", f24_saldo=f24_saldo, esito=esito, inail=inail, inail_base=inail_base, cu=cu,
                           anno=anno, mese=mese, elenco=elenco, tot=tot,
                           ritenute=ritenute, mesi_presenti=mesi_presenti, mensili=mensili, annuali=annuali,p8_mese=p8_mese,p8_anno=p8_anno,tot_integrato=tot_integrato,f24_integrato=f24_integrato,elenco_integrato=elenco_integrato)
