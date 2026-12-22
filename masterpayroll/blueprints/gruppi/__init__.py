"""Blueprint «gruppi» — Gruppi buste paga (hr.payslip.run).

Una cartella per attività: le pagine HTML sono in templates/gruppi/."""
from datetime import date
from collections import Counter
from flask import Response, flash, g, redirect, render_template, request, url_for
from ... import payroll
from ...models import (Employee, PayrollStructure, PayslipRun, db, month_bounds)
from ..comune import (author, f_bool, f_date, f_id, f_str, handle_user_error, messages_for, post_note, ws_get,
                     ws_query)

from ..comune import area

bp = area("gruppi")

STATE_FILTERS = [("draft", "Bozza"), ("verify", "Revisione in attesa"), ("done", "Completata"),
                 ("cancel", "Rifiutata")]

def _pdf_response(data, filename):
    return Response(data, mimetype="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="{filename}"'})


def controllo_lotto(run):
    """Controlli sui dati realmente salvati nello spazio: nessuna modifica alle buste."""
    valide = [s for s in run.slip_ids if s.state != "cancel"]
    sospese = [s for s in valide if s.state != "done"]
    conteggi = Counter(s.employee_id for s in valide)
    duplicati = [s for s in valide if conteggi[s.employee_id] > 1]
    periodo_errato = [s for s in valide if s.date_from != run.date_start or s.date_to != run.date_end]
    non_calcolate = [s for s in valide if not s.line_ids]
    problemi = []
    if not valide:
        problemi.append("Non ci sono buste valide: genera almeno una busta.")
    if sospese:
        problemi.append(f"{len(sospese)} buste ancora in bozza o da confermare: calcola e conferma prima della chiusura.")
    if duplicati:
        problemi.append("Dipendenti con più buste non annullate nel lotto: verifica i duplicati.")
    if periodo_errato:
        problemi.append("Alcune buste hanno date diverse dal lotto: controlla il periodo.")
    conflitti = [s for s in valide if payroll.buste_in_conflitto(s, soli_confermati=True)]
    if conflitti:
        problemi.append("Esistono buste confermate sovrapposte in altri gruppi: verifica i dipendenti e il periodo.")
    if non_calcolate:
        problemi.append("Alcune buste non contengono righe calcolate: ricalcola e verifica.")
    return {"problemi": problemi, "pronto": not problemi, "valide": len(valide),
            "confermate": sum(s.state == "done" for s in valide),
            "rifiutate": len(run.slip_ids) - len(valide),
            "duplicati": sorted({s.employee.name for s in duplicati}),
            "sospese": sospese, "periodo_errato": periodo_errato, "non_calcolate": non_calcolate}


@bp.route("/runs")
def runs():
    rows = ws_query(PayslipRun).order_by(PayslipRun.date_start.desc(), PayslipRun.id.desc()).all()
    stato = request.args.get("state")
    if stato:
        rows = [r for r in rows if r.state == stato]
    return render_template("gruppi/run_list.html", rows=rows, stato=stato)


@bp.route("/runs/new", methods=["GET", "POST"])
def run_new():
    if request.method == "POST":
        d1, d2 = f_date("date_start"), f_date("date_end")
        if not f_str("name") or not d1 or not d2 or d1 > d2:
            flash("Nome e periodo (dalla data ≤ alla data) sono obbligatori.", "danger")
            return redirect(url_for("gruppi.run_new"))
        sid = f_id("struct_id")
        run = PayslipRun(workspace_id=g.ws.id, name=f_str("name"), date_start=d1, date_end=d2,
                         credit_note=f_bool("credit_note"), struct_id=ws_get(PayrollStructure, sid).id if sid else None)
        db.session.add(run)
        db.session.flush()
        payroll.log_message(g.ws.id, "hr.payslip.run", run.id, body="Gruppo creato", author=author())
        db.session.commit()
        return redirect(url_for("gruppi.run", run_id=run.id))
    d1, d2 = month_bounds(date.today())
    nome = f"{payroll.MESI[d1.month].capitalize()} {d1.year}"
    return render_template("gruppi/run_new.html", d1=d1, d2=d2, nome=nome, structures=ws_query(PayrollStructure).all())


@bp.route("/runs/<int:run_id>", methods=["GET", "POST"])
@handle_user_error
def run(run_id):
    run = ws_get(PayslipRun, run_id)
    if request.method == "POST":
        payroll.blocca_workspace(g.ws.id)
        db.session.refresh(run)
        action = request.form.get("action")
        a = author()
        if action == "note":
            post_note("hr.payslip.run", run.id)
            return redirect(url_for("gruppi.run", run_id=run.id) + "#chatter")
        if action == "close_payslip_run":
            if run.state != "draft":
                raise payroll.UserError("Il lotto è già chiuso.")
            controllo = controllo_lotto(run)
            if not controllo["pronto"]:
                raise payroll.UserError("Chiusura non consentita. " + " ".join(controllo["problemi"]))
            run.state = "close"
            payroll.log_message(g.ws.id, "hr.payslip.run", run.id, tracking=["Stato: Bozza → Chiuso"], author=a)
        elif action == "draft_payslip_run":
            run.state = "draft"
            payroll.log_message(g.ws.id, "hr.payslip.run", run.id, tracking=["Stato: Chiuso → Bozza"], author=a)
        elif action == "generate":
            if run.state != "draft":
                raise payroll.UserError("Il gruppo è chiuso.")
            ids = request.form.getlist("employee_ids", type=int)
            # Una seconda pressione su Genera non deve raddoppiare le paghe.
            esistenti = {s.employee_id for s in run.slip_ids if s.state != "cancel"}
            emps = [ws_get(Employee, i) for i in dict.fromkeys(ids) if i not in esistenti]
            if not emps and ids:
                flash("I dipendenti selezionati hanno già una busta valida in questo lotto.", "warning")
                return redirect(url_for("gruppi.run", run_id=run.id))
            slips, errors = payroll.generate_payslips(run, emps, a)
            db.session.commit()
            flash(f"Generate {len(slips)} buste paga.", "success")
            for e in errors:
                flash(e, "danger")
            return redirect(url_for("gruppi.run", run_id=run.id))
        elif action == "save":
            if run.state == "draft":
                run.name = f_str("name") or run.name
                d1, d2 = f_date("date_start") or run.date_start, f_date("date_end") or run.date_end
                if d1 > d2:
                    raise payroll.UserError("Periodo non valido: la data iniziale deve precedere quella finale.")
                if run.slip_ids and (d1 != run.date_start or d2 != run.date_end):
                    raise payroll.UserError("Non modificare il periodo di un lotto che contiene già cedolini. Crea un nuovo lotto.")
                run.date_start, run.date_end = d1, d2
                sid = f_id("struct_id")
                run.struct_id = ws_get(PayrollStructure, sid).id if sid else None
                run.credit_note = f_bool("credit_note")
            flash("Salvato.", "success")
        elif action == "delete":
            if run.state != "draft":
                raise payroll.UserError("Riapri il gruppo prima di eliminarlo.")
            if any(s.state not in ("draft", "cancel") for s in run.slip_ids):
                raise payroll.UserError("Il gruppo contiene buste non in bozza o rifiutate.")
            for s in list(run.slip_ids):
                db.session.delete(s)
            db.session.delete(run)
            db.session.commit()
            flash("Gruppo eliminato.", "success")
            return redirect(url_for("gruppi.runs"))
        db.session.commit()
        return redirect(url_for("gruppi.run", run_id=run.id))
    slips = sorted(run.slip_ids, key=lambda s: s.employee.name)
    in_run = {s.employee_id for s in slips if s.state != "cancel"}
    employees = ws_query(Employee).filter_by(active=True).order_by(Employee.last_name).all()
    tot = {k: sum(s.get_salary_line_total(k) * (-1 if s.credit_note else 1) for s in slips if s.state != "cancel")
           for k in ("GROSS", "NET", "COSTO")}
    return render_template("gruppi/run_form.html", run=run, slips=slips, employees=employees, in_run=in_run,
                           structures=ws_query(PayrollStructure).all(), tot=tot, controllo=controllo_lotto(run),
                           messages=messages_for("hr.payslip.run", run.id))
