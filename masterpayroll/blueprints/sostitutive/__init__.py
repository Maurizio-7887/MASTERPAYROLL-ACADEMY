"""Blueprint «sostitutive» — requisiti per le imposte sostitutive 2026 del 5% e del 15%.

Una cartella per attività: le pagine HTML sono in templates/sostitutive/."""
from flask import abort, flash, g, redirect, render_template, request, url_for

from ... import sostitutive as S
from ...models import Employee, Payslip, RequisitoSostitutiva, db
from ...payroll import UserError
from ..comune import area, f_bool, f_id, handle_user_error, parse_float, ws_get, ws_query

bp = area("sostitutive")


def _importo(nome, etichetta, massimo, obbligatorio=False):
    grezzo = (request.form.get(nome) or "").strip()
    if obbligatorio and not grezzo:
        raise UserError(f"{etichetta}: scrivi l'importo. Se non lo conosci, chiedi al lavoratore la CU: non inventarlo.")
    v = parse_float(grezzo, 0.0 if not grezzo else -1.0)
    if not 0 <= v <= massimo:
        raise UserError(f"{etichetta}: scrivi un importo in euro da 0 a {massimo:,.0f}.".replace(",", "."))
    return v


@bp.route("/imposte-sostitutive", methods=["GET", "POST"])
@handle_user_error
def requisiti():
    if request.method == "POST":
        if g.ws_altrui:
            abort(403)
        e = ws_get(Employee, f_id("employee_id"))
        r = S.requisito(g.ws.id, e.id)
        if request.form.get("action") == "elimina":
            if r:
                db.session.delete(r)
                db.session.commit()
            flash("Requisiti tolti: le prossime buste useranno la tassazione ordinaria.", "success")
            return redirect(url_for("sostitutive.requisiti", dipendente=e.id))
        reddito = _importo("reddito_precedente", "Reddito di lavoro 2025", 1000000, True)
        incremento = _importo("incremento", "Aumento mensile del rinnovo", 5000)
        gia = _importo("gia_agevolato_15", "Importi già tassati al 15%", S.TETTO_15)
        if r is None:
            r = RequisitoSostitutiva(workspace_id=g.ws.id, employee_id=e.id, anno=S.ANNO)
            db.session.add(r)
        r.reddito_precedente, r.incremento, r.gia_agevolato_15 = reddito, incremento, gia
        r.rinuncia_5, r.rinuncia_15 = f_bool("rinuncia_5"), f_bool("rinuncia_15")
        db.session.commit()
        flash("Requisiti salvati. Valgono per le buste che calcoli da adesso: quelle confermate non cambiano.", "success")
        return redirect(url_for("sostitutive.requisiti", dipendente=e.id))
    dipendenti = ws_query(Employee).filter(Employee.active.is_(True)).order_by(Employee.registration_number).all()
    per_id = {e.id: e for e in dipendenti}
    e = per_id.get(request.args.get("dipendente", type=int))
    registrati = {r.employee_id: r for r in ws_query(RequisitoSostitutiva).filter_by(anno=S.ANNO)}
    buste = []
    if e:
        buste = [s for s in ws_query(Payslip).filter_by(employee_id=e.id, credit_note=False).order_by(Payslip.date_from)
                 if s.state in ("verify", "done") and s.date_from.year == S.ANNO and s.get_salary_line_total("IMP_PREV")]
    return render_template("sostitutive/requisiti.html", dipendenti=dipendenti, e=e, r=registrati.get(e.id) if e else None,
                           registrati=registrati, esito=S.esito, buste=buste)
