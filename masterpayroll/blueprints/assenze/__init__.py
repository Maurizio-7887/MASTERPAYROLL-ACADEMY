"""Blueprint «assenze» — Assenze, tipi di assenza e festività (hr.leave).

Una cartella per attività: le pagine HTML sono in templates/assenze/."""
from datetime import date
from flask import flash, g, redirect, render_template, request, url_for
from ... import payroll
from ...hr_service import leave_duration
from ...models import (Employee, Leave, LeaveType, PraticaIndennita, PraticaGenitorialita, ResourceCalendar, ResourceCalendarLeave, db)
from ..comune import (f_bool, f_date, f_float, f_id, f_int, f_str, handle_user_error, ws_get, ws_query)

from ..comune import area

bp = area("assenze")

QUALIFICHE = ["operaio", "impiegato", "apprendista", "quadro"]

CONTRACT_TYPES = ["indeterminato", "determinato", "apprendistato"]

def _calendars():
    return ws_query(ResourceCalendar).order_by(ResourceCalendar.name).all()


@bp.route("/leaves", methods=["GET", "POST"])
@handle_user_error
def leaves():
    if request.method == "POST":
        payroll.blocca_workspace(g.ws.id)
        lv = ws_get(Leave, f_id("leave_id"))
        payroll.verifica_assenza_modificabile(g.ws.id, lv.employee_id, lv.date_from, lv.date_to)
        action = request.form.get("action")
        if action in ("validate", "refuse", "confirm"):
            lv.state = action
        elif action == "delete":
            db.session.delete(lv)
        db.session.commit()
        flash("Assenza aggiornata. Nelle buste in bozza premi 'Riestrai dati busta paga'.", "success")
        return redirect(request.referrer or url_for("assenze.leaves"))
    q = ws_query(Leave)
    stato = request.args.get("state")
    if stato:
        q = q.filter(Leave.state == stato)
    emp_id = request.args.get("employee_id", type=int)
    if emp_id:
        q = q.filter(Leave.employee_id == emp_id)
    rows = q.order_by(Leave.date_from.desc()).all()
    durate = {lv.id: leave_duration(lv) for lv in rows}
    return render_template("assenze/leave_list.html", rows=rows, durate=durate, stato=stato, emp_id=emp_id,
                           employees=ws_query(Employee).order_by(Employee.last_name).all())


@bp.route("/leaves/new", methods=["GET", "POST"])
@bp.route("/leaves/<int:leave_id>", methods=["GET", "POST"])
@handle_user_error
def leave(leave_id=None):
    lv = ws_get(Leave, leave_id) if leave_id else None
    if request.method == "POST":
        payroll.blocca_workspace(g.ws.id)
        if lv is not None:
            db.session.refresh(lv)
            payroll.verifica_assenza_modificabile(g.ws.id, lv.employee_id, lv.date_from, lv.date_to)
        d1, d2 = f_date("date_from"), f_date("date_to") or f_date("date_from")
        if not d1 or d2 < d1:
            raise payroll.UserError("Controlla le date dell'assenza.")
        emp = ws_get(Employee, f_id("employee_id"))
        ltype = ws_get(LeaveType, f_id("holiday_status_id"))
        payroll.verifica_assenza_modificabile(g.ws.id, emp.id, d1, d2)
        if lv is None:
            lv = Leave(workspace_id=g.ws.id, state="confirm", date_from=d1, date_to=d2)
            db.session.add(lv)
        if lv.id and (ws_query(PraticaIndennita).filter_by(leave_id=lv.id).first() or ws_query(PraticaGenitorialita).filter_by(leave_id=lv.id).first()) and (
                lv.employee_id != emp.id or lv.holiday_status_id != ltype.id or lv.date_from != d1 or lv.date_to != d2):
            raise payroll.UserError("L'assenza ha già una pratica: mantieni dati e date, o crea una nuova assenza corretta.")
        lv.employee, lv.holiday_status = emp, ltype
        lv.date_from, lv.date_to = d1, d2
        lv.request_unit_hours = f_bool("request_unit_hours")
        lv.hour_from = f_float("hour_from") if lv.request_unit_hours else None
        lv.hour_to = f_float("hour_to") if lv.request_unit_hours else None
        if lv.request_unit_hours and (lv.hour_to or 0) <= (lv.hour_from or 0):
            raise payroll.UserError("L'ora di fine deve essere dopo l'ora di inizio.")
        lv.name = f_str("name")
        if f_bool("approva"):
            lv.state = "validate"
        db.session.commit()
        flash("Assenza salvata.", "success")
        if ltype.code in ("MAT_OBB", "PAT_OBB"):
            return redirect(url_for("assenze.genitorialita", leave_id=lv.id))
        if ltype.code in ("INF", "CONG"):
            return redirect(url_for("assenze.indennita", leave_id=lv.id))
        return redirect(url_for("assenze.leaves"))
    return render_template("assenze/leave_form.html", lv=lv, employees=ws_query(Employee).filter_by(active=True)
                           .order_by(Employee.last_name).all(),
                           types=ws_query(LeaveType).filter_by(active=True).order_by(LeaveType.sequence).all(),
                           emp_id=request.args.get("employee_id", type=int))


@bp.route("/leaves/<int:leave_id>/indennita", methods=["GET", "POST"])
@handle_user_error
def indennita(leave_id):
    from calendar import monthrange
    from math import isfinite
    lv = ws_get(Leave, leave_id)
    if lv.holiday_status.code not in ("INF", "CONG"):
        raise payroll.UserError("La pratica si usa solo per infortunio e congedo parentale.")
    if request.method == "POST":
        payroll.blocca_workspace(g.ws.id)
        db.session.refresh(lv)
        mese = f_date("mese")
        if not mese:
            raise payroll.UserError("Indica il primo giorno del mese di competenza.")
        mese = mese.replace(day=1)
        fine = mese.replace(day=monthrange(mese.year, mese.month)[1])
        payroll.verifica_assenza_modificabile(g.ws.id, lv.employee_id, mese, fine)
        giorni = (min(lv.date_to, fine) - max(lv.date_from, mese)).days + 1
        if giorni <= 0 or lv.request_unit_hours:
            raise payroll.UserError("Il mese deve intersecare l'assenza di giorni interi.")
        rmg, aliquota = f_float("rmg"), f_float("aliquota")
        carenza, integrazione = f_float("carenza_pct"), f_float("integrazione_pct")
        pagabili = f_int("giorni_indennizzabili")
        if not all(isfinite(x) for x in (rmg, aliquota, carenza, integrazione)) or not 0 < rmg <= 10000:
            raise payroll.UserError("Controlla la base giornaliera della pratica.")
        if not 60 <= carenza <= 100 or not 0 <= integrazione <= 100:
            raise payroll.UserError("Controlla percentuali carenza e integrazione.")
        if aliquota not in (0., 30., 80.) or not 0 <= pagabili <= giorni or (lv.holiday_status.code == "CONG" and aliquota > 0 and not pagabili):
            raise payroll.UserError("Aliquota e giorni indennizzabili non coerenti con il periodo.")
        if not f_bool("conferma_pratica"):
            raise payroll.UserError("Conferma di aver verificato il fascicolo didattico.")
        p = ws_query(PraticaIndennita).filter_by(leave_id=lv.id, mese=mese).first()
        if p is None:
            p = PraticaIndennita(workspace_id=g.ws.id, leave_id=lv.id, mese=mese)
            db.session.add(p)
        p.rmg, p.aliquota, p.giorni_indennizzabili = rmg, aliquota, pagabili
        p.carenza_pct, p.integrazione_pct = carenza, integrazione
        db.session.commit()
        flash("Pratica salvata. Ricalcola il cedolino del mese: le buste confermate non cambiano.", "success")
        return redirect(url_for("assenze.indennita", leave_id=lv.id))
    from ...models import Payslip
    precedente = (ws_query(Payslip).filter(Payslip.employee_id==lv.employee_id,
                   Payslip.date_to < lv.date_from.replace(day=1),Payslip.state=="done",Payslip.credit_note.is_(False))
                   .order_by(Payslip.date_to.desc()).first())
    return render_template("assenze/indennita.html", lv=lv, precedente=precedente, pratiche=ws_query(PraticaIndennita)
                           .filter_by(leave_id=lv.id).order_by(PraticaIndennita.mese).all())


@bp.route("/leave-types", methods=["GET", "POST"])
def leave_types():
    if request.method == "POST":
        for t in ws_query(LeaveType):
            t.name = f_str(f"n_{t.id}", t.name)
            t.code = f_str(f"c_{t.id}", t.code).upper()
            t.sequence = f_int(f"s_{t.id}", t.sequence)
            t.color = f_str(f"col_{t.id}", t.color)
            t.unpaid = f_bool(f"u_{t.id}")
            t.active = f_bool(f"a_{t.id}")
        if f_str("new_name") and f_str("new_code"):
            db.session.add(LeaveType(workspace_id=g.ws.id, name=f_str("new_name"), code=f_str("new_code").upper(),
                                     sequence=f_int("new_seq", 20), unpaid=f_bool("new_unpaid")))
        db.session.commit()
        flash("Tipi di assenza salvati.", "success")
        return redirect(url_for("assenze.leave_types"))
    return render_template("assenze/leave_types.html", rows=ws_query(LeaveType).order_by(LeaveType.sequence).all())


@bp.route("/holidays", methods=["GET", "POST"])
def holidays():
    if request.method == "POST":
        if request.form.get("action") == "delete":
            db.session.delete(ws_get(ResourceCalendarLeave, f_id("id")))
        elif f_date("date") and f_str("name"):
            cid = f_id("calendar_id")
            db.session.add(ResourceCalendarLeave(workspace_id=g.ws.id, name=f_str("name"), date=f_date("date"),
                                                 calendar_id=ws_get(ResourceCalendar, cid).id if cid else None))
        db.session.commit()
        return redirect(url_for("assenze.holidays", anno=request.form.get("anno")))
    anno = request.args.get("anno", type=int) or date.today().year
    rows = [h for h in ws_query(ResourceCalendarLeave).order_by(ResourceCalendarLeave.date) if h.date.year == anno]
    return render_template("assenze/holidays.html", rows=rows, anno=anno, calendars=_calendars())


@bp.route("/leaves/<int:leave_id>/genitorialita", methods=["GET", "POST"])
@handle_user_error
def genitorialita(leave_id):
    from ...genitorialita import calcola_obbligatorio
    from flask import abort
    from decimal import Decimal, InvalidOperation
    from calendar import monthrange
    lv = ws_get(Leave, leave_id)
    if lv.holiday_status.code not in ("MAT_OBB", "PAT_OBB"):
        raise payroll.UserError("Assenza non compatibile con P1.")
    evento = "maternita_obbligatoria" if lv.holiday_status.code == "MAT_OBB" else "paternita_obbligatoria"
    if request.method == "POST":
        if g.ws_altrui:
            abort(403)
        payroll.blocca_workspace(g.ws.id)
        db.session.refresh(lv)
        mese = f_date("mese")
        if not mese or mese.day != 1 or lv.request_unit_hours or lv.state != "validate":
            raise payroll.UserError("Indica il primo giorno del mese e approva l'assenza a giorni interi.")
        fine = mese.replace(day=monthrange(mese.year,mese.month)[1])
        payroll.verifica_assenza_modificabile(g.ws.id, lv.employee_id, mese, fine)
        try:
            numeri = {k: Decimal(request.form.get(k,"").replace(",",".")) for k in ("rmg","aliquota","integrazione_pct","giorni_indennizzabili")}
            if not all(v.is_finite() for v in numeri.values()) or numeri["giorni_indennizzabili"] != int(numeri["giorni_indennizzabili"]):
                raise ValueError()
        except (InvalidOperation, ValueError, OverflowError):
            raise payroll.UserError("Inserisci importi numerici e giorni interi validi.")
        dati = dict(rmg=numeri["rmg"], aliquota=numeri["aliquota"],
                    giorni_indennizzabili=int(numeri["giorni_indennizzabili"]),
                    integrazione_pct=numeri["integrazione_pct"],
                    anticipato=f_bool("anticipato"), fonte_parametri=f_str("fonte_parametri"))
        try:
            calcola_obbligatorio(evento=evento, inizio=lv.date_from, fine=lv.date_to,
                                 mese=mese, mensile=1, **dati)
        except ValueError as exc:
            raise payroll.UserError(str(exc)) from exc
        if len(dati["fonte_parametri"]) > 500 or dati["rmg"] > 10000:
            raise payroll.UserError("Parametri fuori limite.")
        p = ws_query(PraticaGenitorialita).filter_by(leave_id=lv.id,mese=mese).first()
        if p is None:
            p = PraticaGenitorialita(workspace_id=g.ws.id,leave_id=lv.id,mese=mese)
            db.session.add(p)
        p.evento = evento
        for k,v in dati.items():
            setattr(p,k,v)
        db.session.commit()
        flash("Fascicolo P1 salvato. Ricalcola il cedolino ordinario.", "success")
        return redirect(url_for("assenze.genitorialita",leave_id=lv.id))
    pratiche = ws_query(PraticaGenitorialita).filter_by(leave_id=lv.id).order_by(PraticaGenitorialita.mese).all()
    return render_template("assenze/genitorialita.html",lv=lv,pratiche=pratiche)


@bp.route("/genitorialita/verifica", methods=["GET","POST"])
@handle_user_error
def verifica_p1():
    import json
    from ...models import Payslip, TentativoP1
    from ...correttore_p1 import valuta_p1
    from flask import abort
    if request.method == "POST":
        if g.ws_altrui:
            abort(403)
        payroll.blocca_workspace(g.ws.id)
        slip = ws_get(Payslip, f_id("cedolino_id"))
        try:
            esito = valuta_p1(slip, request.form)
        except ValueError as exc:
            raise payroll.UserError(str(exc)) from exc
        db.session.add(TentativoP1(workspace_id=g.ws.id, cedolino_id=slip.id,
                                   punti=esito["punti"], esiti=json.dumps(esito["esiti"])))
        db.session.commit()
        flash("Verifica P1: %s/100" % esito["punti"], "success")
        return redirect(url_for("assenze.verifica_p1"))
    slips = ws_query(Payslip).filter_by(state="done", credit_note=False).all()
    tentativi = ws_query(TentativoP1).order_by(TentativoP1.id.desc()).all()
    return render_template("assenze/verifica_p1.html", slips=slips, tentativi=tentativi)


@bp.route("/permessi104", methods=["GET","POST"])
@handle_user_error
def permessi104():
    from ...models import Autorizzazione104Lab
    from ...permessi104 import numero,calcola_permesso
    from calendar import monthrange
    from flask import abort
    if request.method=="POST":
        if g.ws_altrui:
            abort(403)
        payroll.blocca_workspace(g.ws.id)
        emp=ws_get(Employee,f_id("employee_id"))
        mese=f_date("mese")
        if not mese or mese.day!=1:
            raise payroll.UserError("Indicare il primo giorno del mese.")
        payroll.verifica_assenza_modificabile(g.ws.id,emp.id,mese,mese.replace(day=monthrange(mese.year,mese.month)[1]))
        try:
            dati={k:numero(request.form.get(k,"").replace(",",".")) for k in ("limite","ore_giornata","retribuzione_oraria","aliquota")}
            dati.update(modalita=request.form.get("modalita"),anticipato=request.form.get("pagamento")=="anticipo",fonte=f_str("fonte"))
            if request.form.get("pagamento") not in ("anticipo","diretto") or len(dati["fonte"])>500:
                raise ValueError("Pagamento o fonte non validi.")
            if dati["limite"]>744 or dati["ore_giornata"]>24 or dati["retribuzione_oraria"]>10000:
                raise ValueError("Parametri fuori limite.")
            calcola_permesso(richiesto=dati["limite"],fruito=0,**dati)
        except ValueError as exc:
            raise payroll.UserError(str(exc)) from exc
        a=ws_query(Autorizzazione104Lab).filter_by(employee_id=emp.id,mese=mese).first()
        if a is None:
            a=Autorizzazione104Lab(workspace_id=g.ws.id,employee_id=emp.id,mese=mese)
            db.session.add(a)
        for k,v in dati.items():
            setattr(a,k,v)
        db.session.commit()
        flash("Fascicolo P2 salvato. Registra le assenze L104 e ricalcola il cedolino.","success")
        return redirect(url_for("assenze.permessi104"))
    return render_template("assenze/permessi104.html",employees=ws_query(Employee).order_by(Employee.last_name).all(),
        pratiche=ws_query(Autorizzazione104Lab).order_by(Autorizzazione104Lab.mese.desc()).all())


@bp.route("/permessi104/verifica",methods=["GET","POST"])
@handle_user_error
def verifica_p2():
    import json
    from flask import abort
    from ...models import Payslip,TentativoP2
    from ...correttore_p2 import valuta
    from ...adempimenti_p2 import prospetti
    if request.method=="POST":
        if g.ws_altrui:
            abort(403)
        payroll.blocca_workspace(g.ws.id)
        s=ws_get(Payslip,f_id("cedolino_id"))
        try:
            e=valuta(s,request.form)
        except ValueError as exc:
            raise payroll.UserError(str(exc)) from exc
        db.session.add(TentativoP2(workspace_id=g.ws.id,cedolino_id=s.id,punti=e["punti"],esiti=json.dumps(e["esiti"])))
        db.session.commit()
        flash("Verifica P2: %s/100"%e["punti"],"success")
        return redirect(url_for("assenze.verifica_p2"))
    mese=request.args.get("mese",date.today().strftime("%Y-%m"))
    try:
        d=date.fromisoformat(mese+"-01")
        report=prospetti(g.ws.id,d.year,d.month)
    except ValueError as exc:
        raise payroll.UserError(str(exc)) from exc
    slips=ws_query(Payslip).filter_by(state="done",credit_note=False).all()
    return render_template("assenze/verifica_p2.html",mese=mese,report=report,slips=slips,
        tentativi=ws_query(TentativoP2).order_by(TentativoP2.id.desc()).all())


@bp.route("/trattenute-terzi",methods=["GET","POST"])
@handle_user_error
def trattenute_terzi():
    from flask import abort
    from calendar import monthrange
    from ...models import PraticaTerziLab,LimiteTerziLab,RataTerziLab
    from ...permessi104 import numero,euro
    from ...pratiche_terzi import residuo
    if request.method=="POST":
        if g.ws_altrui:
            abort(403)
        payroll.blocca_workspace(g.ws.id)
        emp=ws_get(Employee,f_id("employee_id"))
        try:
            fonte=f_str("fonte")
            if not fonte or len(fonte)>500:
                raise ValueError("Fonte didattica obbligatoria.")
            if request.form.get("azione")=="limite":
                mese=f_date("mese")
                pct=numero(request.form.get("percentuale","").replace(",","."))
                if not mese or mese.day!=1 or pct>100:
                    raise ValueError("Mese o limite non valido.")
                payroll.verifica_assenza_modificabile(g.ws.id,emp.id,mese,mese.replace(day=monthrange(mese.year,mese.month)[1]))
                l=ws_query(LimiteTerziLab).filter_by(employee_id=emp.id,mese=mese).first()
                if not l:
                    l=LimiteTerziLab(workspace_id=g.ws.id,employee_id=emp.id,mese=mese)
                    db.session.add(l)
                l.percentuale,l.fonte=pct,fonte
            elif request.form.get("azione")=="pratica":
                tipo,creditore,rif=f_str("tipo"),f_str("creditore"),f_str("riferimento")
                decorrenza=f_date("decorrenza")
                debito,rata,pct=[numero(request.form.get(k,"").replace(",",".")) for k in ("debito","rata","limite_pct")]
                priorita=numero(request.form.get("priorita",""))
                if tipo not in ("cessione","delega","pignoramento") or not creditore or len(creditore)>160 or not rif or len(rif)>80 or not decorrenza or decorrenza.day!=1 or not 0<euro(debito)<=100000000 or not 0<euro(rata)<=100000000 or pct>100 or not 1<=priorita<=1000 or priorita!=int(priorita):
                    raise ValueError("Dati pratica non validi; decorrenza al primo del mese.")
                if ws_query(PraticaTerziLab).filter_by(employee_id=emp.id,riferimento=rif).first():
                    raise ValueError("Riferimento già presente.")
                from ...models import Payslip
                if ws_query(Payslip).filter(Payslip.employee_id==emp.id,Payslip.state=="done",Payslip.date_to>=decorrenza).first():
                    raise ValueError("Decorrenza incompatibile con cedolini già confermati.")
                db.session.add(PraticaTerziLab(workspace_id=g.ws.id,employee_id=emp.id,tipo=tipo,creditore=creditore,riferimento=rif,decorrenza=decorrenza,debito=euro(debito),rata=euro(rata),limite_pct=pct,priorita=int(priorita),fonte=fonte))
            else:
                raise ValueError("Azione non valida.")
        except ValueError as exc:
            raise payroll.UserError(str(exc)) from exc
        db.session.commit()
        flash("Dati P4 salvati.","success")
        return redirect(url_for("assenze.trattenute_terzi"))
    pratiche=ws_query(PraticaTerziLab).order_by(PraticaTerziLab.employee_id,PraticaTerziLab.priorita).all()
    return render_template("assenze/trattenute_terzi.html",employees=ws_query(Employee).order_by(Employee.last_name).all(),pratiche=pratiche,
        residui={p.id:residuo(p) for p in pratiche},limiti=ws_query(LimiteTerziLab).all(),rate=ws_query(RataTerziLab).order_by(RataTerziLab.mese.desc()).all())


@bp.route("/trattenute-terzi/contabilita",methods=["GET","POST"])
@handle_user_error
def contabilita_p4():
    from flask import abort
    from ...contabilita_p4 import registra,riconcilia
    if request.method=="POST":
        if g.ws_altrui:
            abort(403)
        try:
            registra(g.ws.id,f_id("rata_id"),f_date("data"),f_str("riferimento"),request.form.get("importo","").replace(",","."))
        except ValueError as exc:
            raise payroll.UserError(str(exc)) from exc
        db.session.commit()
        flash("Versamento P4 registrato.","success")
        return redirect(url_for("assenze.contabilita_p4"))
    return render_template("assenze/contabilita_p4.html",report=riconcilia(g.ws.id))


@bp.route("/trattenute-terzi/verifica",methods=["GET","POST"])
@handle_user_error
def verifica_p4():
    import json
    from flask import abort
    from ...models import Payslip,RataTerziLab,TentativoP4
    from ...correttore_p4 import valuta
    if request.method=="POST":
        if g.ws_altrui:
            abort(403)
        payroll.blocca_workspace(g.ws.id)
        s=ws_get(Payslip,f_id("cedolino_id"))
        try:
            e=valuta(s,request.form)
        except ValueError as exc:
            raise payroll.UserError(str(exc)) from exc
        db.session.add(TentativoP4(workspace_id=g.ws.id,cedolino_id=s.id,punti=e["punti"],esiti=json.dumps(e["esiti"])))
        db.session.commit()
        flash("Verifica P4: %s/100"%e["punti"],"success")
        return redirect(url_for("assenze.verifica_p4"))
    ids={r.cedolino_id for r in ws_query(RataTerziLab).all()}
    slips=ws_query(Payslip).filter(Payslip.id.in_(ids),Payslip.state=="done",Payslip.credit_note.is_(False)).all()
    return render_template("assenze/verifica_p4.html",slips=slips,tentativi=ws_query(TentativoP4).order_by(TentativoP4.id.desc()).all())


@bp.route("/cassa-integrazione",methods=["GET","POST"])
@handle_user_error
def cassa_integrazione():
    from flask import abort
    from calendar import monthrange
    from ...models import AutorizzazioneCigLab
    from ...cassa_integrazione import numero,calcola_pratica
    if request.method=="POST":
        if g.ws_altrui:
            abort(403)
        payroll.blocca_workspace(g.ws.id)
        emp=ws_get(Employee,f_id("employee_id"))
        mese=f_date("mese")
        if not mese or mese.day!=1:
            raise payroll.UserError("Indicare il primo giorno del mese.")
        payroll.verifica_assenza_modificabile(g.ws.id,emp.id,mese,mese.replace(day=monthrange(mese.year,mese.month)[1]))
        try:
            dati={k:numero(request.form.get(k,"").replace(",",".")) for k in ("ore_previste","ore_autorizzate","ore_sospese","retribuzione_oraria","aliquota","massimale_orario")}
            dati.update(tipo=f_str("tipo"),modalita=f_str("modalita"),riferimento=f_str("riferimento"),fonte=f_str("fonte"))
            if len(dati["riferimento"])>100 or len(dati["fonte"])>500:
                raise ValueError("Riferimento o fonte troppo lunghi.")
            for k in ("ore_previste","ore_autorizzate","ore_sospese","aliquota"):
                if dati[k]!=dati[k].quantize(__import__("decimal").Decimal(".01")):
                    raise ValueError("Massimo due decimali per ore e aliquota.")
            for k in ("retribuzione_oraria","massimale_orario"):
                if dati[k]!=dati[k].quantize(__import__("decimal").Decimal(".0001")):
                    raise ValueError("Massimo quattro decimali per importi orari.")
            from types import SimpleNamespace
            calcola_pratica(SimpleNamespace(mese=mese,**dati))
        except (ValueError,ArithmeticError) as exc:
            raise payroll.UserError(str(exc)) from exc
        a=ws_query(AutorizzazioneCigLab).filter_by(employee_id=emp.id,mese=mese).first()
        if a is None:
            a=AutorizzazioneCigLab(workspace_id=g.ws.id,employee_id=emp.id,mese=mese)
            db.session.add(a)
        for k,v in dati.items():
            setattr(a,k,v)
        db.session.commit()
        flash("Autorizzazione P3 salvata.","success")
        return redirect(url_for("assenze.cassa_integrazione"))
    rows=ws_query(AutorizzazioneCigLab).order_by(AutorizzazioneCigLab.mese.desc()).all()
    return render_template("assenze/cassa_integrazione.html",employees=ws_query(Employee).order_by(Employee.last_name).all(),
        rows=rows,risultati={a.id:calcola_pratica(a) for a in rows})


@bp.route("/cassa-integrazione/adempimenti")
@handle_user_error
def adempimenti_p3():
    from ...adempimenti_p3 import prospetti
    mese=request.args.get("mese",date.today().strftime("%Y-%m"))
    try:
        d=date.fromisoformat(mese+"-01")
        report=prospetti(g.ws.id,d.year,d.month)
    except ValueError as exc:
        raise payroll.UserError(str(exc)) from exc
    return render_template("assenze/adempimenti_p3.html",mese=mese,report=report)


@bp.route("/cassa-integrazione/verifica",methods=["GET","POST"])
@handle_user_error
def verifica_p3():
    import json
    from flask import abort
    from ...models import Payslip,TentativoP3
    from ...correttore_p3 import valuta
    if request.method=="POST":
        if g.ws_altrui:
            abort(403)
        payroll.blocca_workspace(g.ws.id)
        s=ws_get(Payslip,f_id("cedolino_id"))
        try:
            e=valuta(s,request.form)
        except ValueError as exc:
            raise payroll.UserError(str(exc)) from exc
        db.session.add(TentativoP3(workspace_id=g.ws.id,cedolino_id=s.id,punti=e["punti"],esiti=json.dumps(e["esiti"])))
        db.session.commit()
        flash("Verifica P3: %s/100"%e["punti"],"success")
        return redirect(url_for("assenze.verifica_p3"))
    slips=[s for s in ws_query(Payslip).filter_by(state="done",credit_note=False).all() if s.get_salary_line_total("P3_RID") and not (s.refunded and s.refunded.state!="cancel")]
    return render_template("assenze/verifica_p3.html",slips=slips,tentativi=ws_query(TentativoP3).order_by(TentativoP3.id.desc()).all())


@bp.route("/unilav",methods=["GET","POST"])
@handle_user_error
def unilav():
    import json
    from flask import abort
    from ...models import Contract,ComunicazioneUnilavLab
    from ...servizio_unilav import crea,accetta,annulla
    if request.method=="POST":
        if g.ws_altrui:
            abort(403)
        try:
            azione=request.form.get("azione")
            if azione=="crea":
                crea(g.ws.id,f_id("contract_id"),f_str("evento"),f_date("decorrenza"),
                    f_date("nuova_fine") if request.form.get("nuova_fine") else None,
                    request.form.get("nuovo_tipo") or None,
                    int(request.form["precedente_id"]) if request.form.get("precedente_id") else None)
            elif azione=="accetta":
                accetta(g.ws.id,f_id("comunicazione_id"))
            elif azione=="annulla":
                annulla(g.ws.id,f_id("comunicazione_id"),f_str("motivo"))
            else:
                raise ValueError("Azione non valida.")
        except ValueError as exc:
            raise payroll.UserError(str(exc)) from exc
        db.session.commit()
        flash("Operazione UniLav simulata registrata.","success")
        return redirect(url_for("assenze.unilav"))
    rows=ws_query(ComunicazioneUnilavLab).order_by(ComunicazioneUnilavLab.id.desc()).all()
    return render_template("assenze/unilav.html",contratti=ws_query(Contract).order_by(Contract.id).all(),rows=rows,
        dati={r.id:json.loads(r.dati) for r in rows},ricevute={r.id:json.loads(r.ricevuta) for r in rows if r.ricevuta})

@bp.route("/unilav/<int:ident>/ricevuta")
@handle_user_error
def ricevuta_unilav(ident):
    import json
    from flask import abort
    from ...models import ComunicazioneUnilavLab
    c=ws_get(ComunicazioneUnilavLab,ident)
    if not c.ricevuta:
        abort(404)
    return render_template("assenze/ricevuta_unilav.html",c=c,dati=json.loads(c.dati),ricevuta=json.loads(c.ricevuta))


@bp.route("/unilav/verifica",methods=["GET","POST"])
@handle_user_error
def verifica_p5():
    import json
    from flask import abort
    from ...models import Contract,TentativoP5
    from ...correttore_p5 import valuta
    if request.method=="POST":
        if g.ws_altrui:
            abort(403)
        payroll.blocca_workspace(g.ws.id)
        c=ws_get(Contract,f_id("contract_id"))
        e=valuta(g.ws.id,c.id,request.form)
        db.session.add(TentativoP5(workspace_id=g.ws.id,contract_id=c.id,punti=e["punti"],esiti=json.dumps(e["esiti"])))
        db.session.commit()
        flash("Verifica P5: %s/100"%e["punti"],"success")
        return redirect(url_for("assenze.verifica_p5"))
    return render_template("assenze/verifica_p5.html",contratti=ws_query(Contract).all(),tentativi=ws_query(TentativoP5).order_by(TentativoP5.id.desc()).all())


@bp.route("/assistenza-730",methods=["GET","POST"])
@handle_user_error
def assistenza_730():
    import json
    from flask import abort
    from ...models import Pratica730Lab,Conguaglio730Lab,Payslip
    from ...pratiche730 import crea,calcola
    if request.method=="POST":
        if g.ws_altrui:
            abort(403)
        payroll.blocca_workspace(g.ws.id)
        try:
            if request.form.get("azione")=="crea":
                emp=ws_get(Employee,f_id("employee_id"))
                primo=f_date("primo_mese")
                if ws_query(Payslip).filter(Payslip.employee_id==emp.id,Payslip.state=="done",Payslip.date_to>=primo).first():
                    raise ValueError("Esistono cedolini confermati nel periodo: pratica non inseribile.")
                crea(g.ws.id,emp.id,f_int("anno"),f_str("riferimento"),primo,f_date("mese_acconto"),
                     f_str("credito"),f_str("debito"),f_str("acconto"),f_int("numero_rate"),f_str("fonte"))
            elif request.form.get("azione")=="calcola":
                p=ws_get(Pratica730Lab,f_id("pratica_id"))
                mese=f_date("mese")
                if ws_query(Payslip).filter(Payslip.employee_id==p.employee_id,Payslip.state=="done",Payslip.date_from<=mese,Payslip.date_to>=mese).first():
                    raise ValueError("Cedolino già confermato.")
                calcola(g.ws.id,p.id,mese,f_str("capienza_netto"),f_str("capienza_rimborso"),f_str("interessi"))
            else:
                raise ValueError("Azione non valida.")
        except ValueError as exc:
            raise payroll.UserError(str(exc)) from exc
        db.session.commit()
        flash("Assistenza fiscale didattica registrata.","success")
        return redirect(url_for("assenze.assistenza_730"))
    rows=ws_query(Conguaglio730Lab).order_by(Conguaglio730Lab.mese).all()
    return render_template("assenze/assistenza730.html",employees=ws_query(Employee).all(),
        pratiche=ws_query(Pratica730Lab).all(),rows=rows,risultati={r.id:json.loads(r.risultato) for r in rows})


@bp.route("/assistenza-730/verifica",methods=["GET","POST"])
@handle_user_error
def verifica_p6():
    import json
    from flask import abort
    from ...models import Pratica730Lab,TentativoP6
    from ...correttore_p6 import valuta
    if request.method=="POST":
        if g.ws_altrui:
            abort(403)
        payroll.blocca_workspace(g.ws.id)
        p=ws_get(Pratica730Lab,f_id("pratica_id"))
        e=valuta(p,request.form)
        db.session.add(TentativoP6(workspace_id=g.ws.id,pratica_id=p.id,punti=e["punti"],esiti=json.dumps(e["esiti"])))
        db.session.commit()
        flash("Verifica P6: %s/100"%e["punti"],"success")
        return redirect(url_for("assenze.verifica_p6"))
    return render_template("assenze/verifica_p6.html",pratiche=ws_query(Pratica730Lab).all(),tentativi=ws_query(TentativoP6).order_by(TentativoP6.id.desc()).all())

@bp.route("/assistenza-730/prospetto")
@handle_user_error
def prospetto_p6():
    from ...prospetti730 import prospetto
    anno=request.args.get("anno",2027,type=int)
    mese=request.args.get("mese",7,type=int)
    if not 2000<=anno<=2100 or not 1<=mese<=12:
        raise payroll.UserError("Periodo non valido.")
    return render_template("assenze/prospetto_p6.html",anno=anno,mese=mese,p=prospetto(g.ws.id,anno,mese))


@bp.route("/autoliquidazione-inail",methods=["GET","POST"])
@handle_user_error
def autoliquidazione_inail():
    import json
    from flask import abort
    from ...models import AutoliquidazioneInailLab
    from ...servizio_inail import basi_annuali,salva,conferma
    anno=request.args.get("anno",2027,type=int)
    if request.method=="POST":
        if g.ws_altrui:
            abort(403)
        try:
            if request.form.get("azione")=="salva":
                anno=f_int("anno")
                salva(g.ws.id,f_str("pat"),f_str("rischio"),anno=anno,fonte=f_str("fonte"),
                      **{k:f_str(k) for k in ("retribuzioni","tasso","anticipo_precedente","base_previsionale","tasso_nuovo","accantonamenti")})
            elif request.form.get("azione")=="conferma":
                p=conferma(g.ws.id,f_id("ident"))
                anno=p.anno
            else:
                raise ValueError("Azione non valida.")
        except ValueError as exc:
            raise payroll.UserError(str(exc)) from exc
        db.session.commit()
        return redirect(url_for("assenze.autoliquidazione_inail",anno=anno))
    try:
        basi=basi_annuali(g.ws.id,anno)
    except ValueError as exc:
        raise payroll.UserError(str(exc)) from exc
    rows=ws_query(AutoliquidazioneInailLab).filter_by(anno=anno).all()
    return render_template("assenze/autoliquidazione_inail.html",anno=anno,basi=basi,rows=rows,risultati={r.id:json.loads(r.risultato) for r in rows})


@bp.route("/autoliquidazione-inail/<int:ident>/contabilita",methods=["GET","POST"])
@handle_user_error
def contabilita_p7(ident):
    from flask import abort
    from ...contabilita_p7 import prospetto,versa
    try:
        if request.method=="POST":
            if g.ws_altrui:
                abort(403)
            versa(g.ws.id,ident,f_str("riferimento"),f_date("data"),f_str("importo"))
            db.session.commit()
            return redirect(url_for("assenze.contabilita_p7",ident=ident))
        p=prospetto(g.ws.id,ident)
    except ValueError as exc:
        raise payroll.UserError(str(exc)) from exc
    return render_template("assenze/contabilita_p7.html",p=p)


@bp.route("/autoliquidazione-inail/verifica",methods=["GET","POST"])
@handle_user_error
def verifica_p7():
    import json
    from flask import abort
    from ...models import AutoliquidazioneInailLab,TentativoP7
    from ...correttore_p7 import valuta
    if request.method=="POST":
        if g.ws_altrui:
            abort(403)
        payroll.blocca_workspace(g.ws.id)
        p=ws_get(AutoliquidazioneInailLab,f_id("ident"))
        e=valuta(p,request.form)
        db.session.add(TentativoP7(workspace_id=g.ws.id,autoliquidazione_id=p.id,punti=e["punti"],esiti=json.dumps(e["esiti"])))
        db.session.commit()
        return redirect(url_for("assenze.verifica_p7"))
    return render_template("assenze/verifica_p7.html",pratiche=ws_query(AutoliquidazioneInailLab).all(),tentativi=ws_query(TentativoP7).order_by(TentativoP7.id.desc()).all())


@bp.route("/competenze-p8",methods=["GET","POST"])
@handle_user_error
def competenze_p8():
    import json
    from flask import abort
    from ...models import CompetenzaP8Lab
    from ...servizio_p8 import salva,conferma,riapri
    if request.method=="POST":
        if g.ws_altrui:
            abort(403)
        try:
            if request.form.get("azione")=="conferma":
                conferma(g.ws.id,f_id("ident"))
            elif request.form.get("azione")=="riapri":
                riapri(g.ws.id,f_id("ident"),f_str("motivo"))
            else:
                tipo=f_str("tipo")
                mese=f_date("mese")
                dati=dict(fonte=f_str("fonte"),contributi=f_str("contributi"),aliquota=f_str("aliquota"))
                if tipo=="quattordicesima":
                    dati.update(prevista=f_bool("prevista"),base=f_str("base"),mesi_utili=f_int("mesi_utili"),gia_liquidato=f_str("gia_liquidato"))
                else:
                    dati.update(anno_competenza=f_int("anno_competenza"),anno_pagamento=mese.year if mese else 0,lordo=f_str("lordo"),regime=f_str("regime"))
                if f_bool("calcola_azienda"):
                    dati["azienda"]=dict(imponibile_precedente=f_str("imponibile_precedente"),massimale=f_str("massimale") or None,aliquota_ditta=f_str("aliquota_ditta"),fonte=f_str("fonte_azienda"))
                salva(g.ws.id,f_id("employee_id"),f_str("riferimento"),tipo,mese,dati)
        except ValueError as exc:
            raise payroll.UserError(str(exc)) from exc
        db.session.commit()
        return redirect(url_for("assenze.competenze_p8"))
    rows=ws_query(CompetenzaP8Lab).all()
    return render_template("assenze/competenze_p8.html",rows=rows,risultati={p.id:json.loads(p.risultato) for p in rows},employees=ws_query(Employee).order_by(Employee.last_name).all())

@bp.route("/competenze-p8/prospetto")
@handle_user_error
def prospetto_p8():
    from ...prospetti_p8 import prospetto
    anno=request.args.get("anno",2027,type=int)
    mese=request.args.get("mese",7,type=int)
    if not 2000<=anno<=2100 or not 1<=mese<=12:
        raise payroll.UserError("Periodo non valido.")
    return render_template("assenze/prospetto_p8.html",p=prospetto(g.ws.id,anno,mese),anno=anno,mese=mese)


@bp.route("/competenze-p8/verifica",methods=["GET","POST"])
@handle_user_error
def verifica_p8():
    import json
    from flask import abort
    from ...models import Payslip,TentativoP8
    from ...correttore_p8 import valuta
    if request.method=="POST":
        if g.ws_altrui:
            abort(403)
        payroll.blocca_workspace(g.ws.id)
        s=ws_get(Payslip,f_id("ident"))
        try:
            e=valuta(s,request.form)
        except ValueError as exc:
            raise payroll.UserError(str(exc)) from exc
        db.session.add(TentativoP8(workspace_id=g.ws.id,cedolino_id=s.id,punti=e["punti"],esiti=json.dumps(e["esiti"])))
        db.session.commit()
        return redirect(url_for("assenze.verifica_p8"))
    return render_template("assenze/verifica_p8.html",slips=ws_query(Payslip).filter_by(state="done",credit_note=False).all(),tentativi=ws_query(TentativoP8).order_by(TentativoP8.id.desc()).all())


@bp.route("/competenze-p8/ratei",methods=["GET","POST"])
@handle_user_error
def ratei_p8():
    from ...ratei_p8 import da_contratti
    risultato=None
    if request.method=="POST":
        try:
            risultato=da_contratti(g.ws.id,f_id("employee_id"),f_date("inizio"),f_date("fine"),f_int("soglia"),f_str("fonte"))
        except (ValueError,AttributeError) as exc:
            raise payroll.UserError(str(exc)) from exc
    return render_template("assenze/ratei_p8.html",risultato=risultato,employees=ws_query(Employee).order_by(Employee.last_name).all())


@bp.route("/competenze-p8/riconciliazione",methods=["GET","POST"])
@handle_user_error
def riconciliazione_p8():
    from ...contabilita_ratei_p8 import riconcilia
    risultato=None
    if request.method=="POST":
        try:
            risultato=riconcilia(**{k:f_str(k) for k in ("saldo_iniziale","maturato","liquidato","contributi","imposta")})
        except ValueError as exc:
            raise payroll.UserError(str(exc)) from exc
    return render_template("assenze/riconciliazione_p8.html",risultato=risultato)


@bp.route("/competenze-p8/registro",methods=["GET","POST"])
@handle_user_error
def registro_p8():
    from flask import abort
    from ...registro_ratei_p8 import registra,saldo
    ident=request.args.get("employee_id",type=int)
    if request.method=="POST":
        if g.ws_altrui:
            abort(403)
        ident=f_id("employee_id")
        ws_get(Employee,ident)
        try:
            registra(g.ws.id,ident,f_date("inizio"),f_date("fine"),f_int("soglia"),f_str("fonte"))
        except (ValueError,AttributeError) as exc:
            raise payroll.UserError(str(exc)) from exc
        db.session.commit()
        return redirect(url_for("assenze.registro_p8",employee_id=ident))
    if ident:
        ws_get(Employee,ident)
    return render_template("assenze/registro_p8.html",employees=ws_query(Employee).order_by(Employee.last_name).all(),ident=ident,registro=saldo(g.ws.id,ident) if ident else None)


@bp.route("/competenze-p8/giornale",methods=["GET","POST"])
@handle_user_error
def giornale_p8():
    from ...giornale_ratei_p8 import accantonamenti
    righe=[]
    if request.method=="POST":
        inizio,fine=f_date("inizio"),f_date("fine")
        if not inizio or not fine or inizio>fine:
            raise payroll.UserError("Periodo non valido.")
        righe=accantonamenti(g.ws.id,inizio,fine)
    return render_template("assenze/giornale_p8.html",righe=righe,dare=sum(r["dare"] for r in righe),avere=sum(r["avere"] for r in righe))


@bp.route("/controllo-mensile")
@handle_user_error
def controllo_mensile():
    from ...controllo_mensile import controllo
    anno=request.args.get("anno",2027,type=int)
    mese=request.args.get("mese",7,type=int)
    if not 2000<=anno<=2100 or not 1<=mese<=12:
        raise payroll.UserError("Periodo non valido.")
    return render_template("assenze/controllo_mensile.html",p=controllo(g.ws.id,anno,mese))


@bp.route("/chiusure-mensili",methods=["GET","POST"])
@handle_user_error
def chiusure_mensili():
    from flask import abort,session
    from ...chiusura_mensile import chiudi,riapri
    from ...models import ChiusuraMensileLab
    if request.method=="POST":
        if g.ws_altrui:
            abort(403)
        autore="Workspace "+str(g.ws.id)+" / utente "+str(session.get("user_id",""))
        try:
            if request.form.get("azione")=="riapri":
                riapri(g.ws.id,f_id("ident"),autore,f_str("motivo"))
            else:
                chiudi(g.ws.id,f_int("anno"),f_int("mese"),autore)
        except ValueError as exc:
            db.session.rollback()
            raise payroll.UserError(str(exc)) from exc
        db.session.commit()
        return redirect(url_for("assenze.chiusure_mensili"))
    return render_template("assenze/chiusure_mensili.html",rows=ChiusuraMensileLab.query.filter_by(workspace_id=g.ws.id).order_by(ChiusuraMensileLab.mese.desc(),ChiusuraMensileLab.id.desc()).all(),sola_lettura=g.ws_altrui)


@bp.route("/chiusure-annuali",methods=["GET","POST"])
@handle_user_error
def chiusure_annuali():
    from flask import abort,session
    from ...chiusura_annuale import verifica,chiudi,riapri
    from ...models import ChiusuraAnnualeLab
    anno=request.args.get("anno",2027,type=int)
    if request.method=="POST":
        if g.ws_altrui:
            abort(403)
        anno=f_int("anno")
        autore="Workspace "+str(g.ws.id)+" / utente "+str(session.get("user_id",""))
        try:
            if request.form.get("azione")=="riapri":
                riapri(g.ws.id,f_id("ident"),autore,f_str("motivo"))
            else:
                chiudi(g.ws.id,anno,autore)
        except ValueError as exc:
            db.session.rollback()
            raise payroll.UserError(str(exc)) from exc
        db.session.commit()
        return redirect(url_for("assenze.chiusure_annuali",anno=anno))
    if not 2000<=anno<=2100:
        raise payroll.UserError("Anno non valido.")
    return render_template("assenze/chiusure_annuali.html",p=verifica(g.ws.id,anno),rows=ChiusuraAnnualeLab.query.filter_by(workspace_id=g.ws.id,anno=anno).order_by(ChiusuraAnnualeLab.id.desc()).all(),sola_lettura=g.ws_altrui)


@bp.route("/progressivi-integrati")
@handle_user_error
def progressivi_integrati():
    from ...progressivi_integrati import prospetto
    anno=request.args.get("anno",2027,type=int)
    if not 2000<=anno<=2100:
        raise payroll.UserError("Anno non valido.")
    return render_template("assenze/progressivi_integrati.html",p=prospetto(g.ws.id,anno))


@bp.route("/riconcilia-adempimenti")
@handle_user_error
def riconcilia_adempimenti():
    from ...riconcilia_adempimenti import mensile
    anno=request.args.get("anno",2027,type=int)
    mese=request.args.get("mese",7,type=int)
    if not 2000<=anno<=2100 or not 1<=mese<=12:
        raise payroll.UserError("Periodo non valido.")
    return render_template("assenze/riconcilia_adempimenti.html",p=mensile(g.ws.id,anno,mese))


@bp.route("/riconcilia-cu")
@handle_user_error
def riconcilia_cu():
    from ...riconcilia_cu import verifica,simulazione_conguaglio
    anno=request.args.get("anno",2027,type=int)
    ident=request.args.get("employee_id",type=int)
    giorni=request.args.get("giorni",365,type=int)
    p=sim=None
    try:
        if ident:
            p=verifica(g.ws.id,ident,anno)
            sim=simulazione_conguaglio(p["imponibile_integrato"],p["ritenute_integrate"],giorni,request.args.get("determinato")=="1") if not p["anomalie_p8"] else None
    except ValueError as exc:
        raise payroll.UserError(str(exc)) from exc
    return render_template("assenze/riconcilia_cu.html",p=p,sim=sim,anno=anno,ident=ident,giorni=giorni,determinato=request.args.get("determinato")=="1",employees=ws_query(Employee).order_by(Employee.last_name).all())


@bp.route("/apertura-esercizio",methods=["GET","POST"])
@handle_user_error
def apertura_esercizio():
    from flask import abort
    from flask_login import current_user
    from ...apertura_esercizio import prospetto,apri
    from ...models import AperturaEsercizioLab
    anno=request.args.get("anno",2028,type=int)
    try:
        if request.method=="POST":
            if g.ws_altrui:
                abort(403)
            anno=f_int("anno")
            apri(g.ws.id,anno,current_user.username)
            db.session.commit()
            return redirect(url_for("assenze.apertura_esercizio",anno=anno))
        p=prospetto(g.ws.id,anno)
    except ValueError as exc:
        db.session.rollback()
        raise payroll.UserError(str(exc)) from exc
    r=AperturaEsercizioLab.query.filter_by(workspace_id=g.ws.id,anno=anno).first()
    return render_template("assenze/apertura_esercizio.html",p=p,r=r,sola_lettura=g.ws_altrui)
