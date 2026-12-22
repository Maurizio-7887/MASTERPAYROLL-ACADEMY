"""Quarta revisione: B1 costi orari mancanti, B3 confronto dell'apprendista, indennità dopo la conferma."""
from datetime import date

from masterpayroll.models import (Contract, Employee, EsercizioSpunta, PayrollStructure, Payslip, PayslipRun, SalaryRule,
                                  db)
from masterpayroll.blueprints.esercizio import stato_passi

LAB = "laboratorio-specialistico"


def _gruppo(c, ws, matricole, inizio, fine, conferma=False):
    ids = [Employee.query.filter_by(workspace_id=ws.id, registration_number=m).one().id for m in matricole]
    r = c.post("/runs/new", data={"name": inizio, "date_start": inizio, "date_end": fine})
    rid = int(r.headers["Location"].rstrip("/").split("/")[-1])
    c.post(f"/runs/{rid}", data={"action": "generate", "employee_ids": ids})
    slips = [s.id for s in db.session.get(PayslipRun, rid).slip_ids]
    if conferma:
        c.post("/payslips/bulk", data={"ids": slips, "action": "done"})
    db.session.expire_all()
    return slips


def test_reparti_con_contratto_storico_senza_orario(docente, ws):
    """Un contratto attivato prima del controllo non deve più mandare in errore la pagina."""
    st = PayrollStructure.query.filter_by(workspace_id=ws.id, code="IT_ORD").one()
    emp = Employee(workspace_id=ws.id, registration_number="0099", first_name="Orario", last_name="Senza", active=True)
    db.session.add(emp)
    db.session.flush()
    db.session.add(Contract(workspace_id=ws.id, employee=emp, name="storico", contract_type="indeterminato", state="open",
                            date_start=date(2026, 10, 1), wage=2000, struct=st, part_time=100, mensilita=13))
    db.session.commit()
    _gruppo(docente, ws, ["0001", "0099"], "2026-10-01", "2026-10-31", conferma=True)
    r = docente.get("/controllo/reparti?anno=2026&da=10&a=10")
    assert r.status_code == 200 and "Costo orario non calcolabile per" in r.get_data(as_text=True)


def test_reparti_corretti_senza_avviso(docente, ws):
    r = docente.get("/controllo/reparti")
    assert r.status_code == 200 and "non calcolabile" not in r.get_data(as_text=True)


def _conta(ws):
    return EsercizioSpunta.query.filter_by(workspace_id=ws.id, esercizio=LAB, passo="app").count()


def test_apprendista_chiede_un_confronto_vero(docente, ws):
    docente.post("/esercizio/scegli", data={"esercizio": LAB})
    invia = lambda v: docente.post("/esercizio/spunta", data={"passo": "app", "azione": "fatto", "risposta": v},
                                   follow_redirects=True).get_data(as_text=True)
    assert "Prima calcola" in invia("65,33") and not _conta(ws)      # settembre storico non vale
    slips = _gruppo(docente, ws, ["0001", "0006"], "2026-10-01", "2026-10-31")
    assert stato_passi(ws, LAB)[0] == ""                             # calcolare non basta
    a = next(s for s in (db.session.get(Payslip, i) for i in slips) if s.employee.registration_number == "0006")
    aliquota = abs(SalaryRule.query.filter_by(workspace_id=ws.id, code="INPS_DIP").one().amount_percentage) / 100
    giusto = a.get_salary_line_total("IMP_PREV") * aliquota - abs(a.get_salary_line_total("INPS_DIP"))
    assert abs(abs(a.get_salary_line_total("INPS_DIP")) / a.get_salary_line_total("IMP_PREV") - .0584) < .001
    for errata in ("", "ciao", "nan", "1", str(abs(a.get_salary_line_total("INPS_DIP")))):
        assert "Non torna ancora" in invia(errata) and not _conta(ws)
    assert "Esatto" in invia(f"{giusto:.2f}".replace(".", ",")) and _conta(ws) == 1
    docente.post("/payslips/bulk", data={"ids": slips, "action": "done"})
    db.session.expire_all()
    assert stato_passi(ws, LAB)[0] == "mano"                         # la conferma non fa regredire il passo


def test_confronto_apprendista_vale_anche_dopo_la_conferma(docente, ws):
    docente.post("/esercizio/scegli", data={"esercizio": LAB})
    slips = _gruppo(docente, ws, ["0001", "0006"], "2026-10-01", "2026-10-31", conferma=True)
    a = next(s for s in (db.session.get(Payslip, i) for i in slips) if s.employee.registration_number == "0006")
    v = a.get_salary_line_total("IMP_PREV") * .0919 - abs(a.get_salary_line_total("INPS_DIP"))
    assert "Esatto" in docente.post("/esercizio/spunta", data={"passo": "app", "azione": "fatto", "risposta": f"{v:.2f}"},
                                    follow_redirects=True).get_data(as_text=True)
