"""Imposte sostitutive 2026: numeri verificati a mano."""
from datetime import date

import pytest

from masterpayroll import payroll
from masterpayroll.models import (ContributionRegister, Employee, EsercizioSpunta, Parametro, Payslip,
                                  RequisitoSostitutiva, SalaryRule, db)
from masterpayroll.riepiloghi import dati_cu, prima_nota
from masterpayroll.seed import FORMULE_V4, TRATT_COND, V3_TRATT_COND, upgrade_workspace


def _registra(c, e, **k):
    d = dict(employee_id=e.id, reddito_precedente="24000", incremento="53,17", gia_agevolato_15="0")
    d.update(k)
    return c.post("/imposte-sostitutive", data=d, follow_redirects=True).get_data(as_text=True)


def _dip(ws, m):
    return Employee.query.filter_by(workspace_id=ws.id, registration_number=m).one()


def _busta(c, ws, m, mese, struct="IT_ORD", **apporti):
    e = _dip(ws, m)
    from calendar import monthrange
    r = c.post("/payslips/new", data=dict(employee_id=e.id, date_from=f"2026-{mese:02d}-01",
                                          date_to=f"2026-{mese:02d}-{monthrange(2026, mese)[1]}"))
    s = db.session.get(Payslip, int(r.headers["Location"].split("?")[0].rstrip("/").split("/")[-1]))
    for i in s.input_line_ids:
        if i.code in apporti:
            i.amount = apporti[i.code]
    db.session.commit()
    payroll.compute_sheet(s)
    db.session.commit()
    return s


def T(s, k):
    return round(s.get_salary_line_total(k), 2)


def test_senza_requisiti_la_busta_non_cambia(docente, ws):
    s = _busta(docente, ws, "0004", 10, STR50=4)
    assert not T(s, "SOST5") and not T(s, "SOST15")
    assert T(s, "IMP_FISC") == round(T(s, "GROSS") + T(s, "INPS_DIP"), 2)


def test_cinque_e_quindici_per_cento(docente, ws):
    prima = _busta(docente, ws, "0004", 10, STR50=4)
    v = {k: T(prima, k) for k in ("IMP_FISC", "NET", "STR50", "GROSS", "INPS_DIP", "IMP_PREV")}
    assert "Requisiti salvati" in _registra(docente, _dip(ws, "0004"))
    payroll.compute_sheet(prima)
    db.session.commit()
    netto = 1 + v["INPS_DIP"] / v["IMP_PREV"]
    assert T(prima, "IMP_SOST5") == pytest.approx(53.17 * netto, abs=.01) == pytest.approx(48.28, abs=.01)
    assert T(prima, "SOST5") == -2.41
    assert T(prima, "IMP_SOST15") == pytest.approx(v["STR50"] * netto, abs=.01)
    assert T(prima, "SOST15") == pytest.approx(-v["STR50"] * netto * .15, abs=.01)
    assert T(prima, "IMP_FISC") == pytest.approx(v["IMP_FISC"] - T(prima, "IMP_SOST5") - T(prima, "IMP_SOST15"), abs=.01)
    assert (T(prima, "GROSS"), T(prima, "INPS_DIP")) == (v["GROSS"], v["INPS_DIP"])
    assert T(prima, "NET") > v["NET"]
    pn = prima_nota([prima])
    assert round(sum(r["dare"] - r["avere"] for r in pn), 2) == 0
    pagina = docente.get(f"/payslips/{prima.id}").get_data(as_text=True)
    assert "imposta sostitutiva del 5%" in pagina and "non sono implementate" not in pagina


def test_limiti_e_rinunce(docente, ws):
    e = _dip(ws, "0004")
    s = _busta(docente, ws, "0004", 10, STR50=4)
    def ricalcola(**k):
        _registra(docente, e, **k)
        payroll.compute_sheet(s)
        db.session.commit()
        return bool(T(s, "SOST5")), bool(T(s, "SOST15"))
    assert ricalcola(reddito_precedente="33000") == (True, True)
    assert ricalcola(reddito_precedente="33001") == (False, True)
    assert ricalcola(reddito_precedente="40001") == (False, False)
    assert ricalcola(rinuncia_5="on") == (False, True)
    assert ricalcola(rinuncia_15="on") == (True, False)
    ricalcola(gia_agevolato_15="1490")
    assert T(s, "IMP_SOST15") == 10
    assert ricalcola(gia_agevolato_15="1500") == (True, False)
    for sbagliato in ("", "abc", "-5"):
        assert "Reddito di lavoro 2025:" in _registra(docente, e, reddito_precedente=sbagliato)


def test_il_tetto_vale_su_tutto_l_anno(docente, ws):
    e = _dip(ws, "0004")
    _registra(docente, e)
    ott = _busta(docente, ws, "0004", 10, STR50=70)
    assert 1200 < T(ott, "IMP_SOST15") <= 1500
    payroll.action_payslip_done(ott)
    db.session.commit()
    nov = _busta(docente, ws, "0004", 11, STR50=70)
    assert round(T(ott, "IMP_SOST15") + T(nov, "IMP_SOST15"), 2) == 1500
    payroll.action_payslip_done(nov)
    db.session.commit()
    dic = _busta(docente, ws, "0004", 12, STR50=4)
    assert not T(dic, "IMP_SOST15") and T(dic, "SOST5") == -2.41
    cu = dati_cu(e, 2026, ws.id)
    assert cu["IMP_SOST15"] == 1500 and cu["SOST15"] == pytest.approx(225, abs=.01) and cu["SOST5"] == 4.82


def test_ambiente_della_versione_precedente_si_aggiorna(docente, ws):
    for codice, (vecchia, _) in FORMULE_V4.items():
        SalaryRule.query.filter_by(workspace_id=ws.id, code=codice).one().amount_python_compute = vecchia
    SalaryRule.query.filter_by(workspace_id=ws.id, code="TRATT_INT").one().condition_python = V3_TRATT_COND
    for codice in ("SOST5", "SOST15", "IMP_SOST5", "IMP_SOST15"):
        r = SalaryRule.query.filter_by(workspace_id=ws.id, code=codice).one()
        r.struct_ids = []
        db.session.delete(r)
    ContributionRegister.query.filter(ContributionRegister.workspace_id == ws.id,
                                      ContributionRegister.f24_codice.in_(("1075", "1076"))).delete()
    Parametro.query.filter_by(workspace_id=ws.id, codice="AUDIT_2026_V4").delete()
    db.session.commit()
    n = {s.id: T(s, "NET") for s in Payslip.query.filter_by(workspace_id=ws.id)}
    upgrade_workspace(ws)
    for codice, (_, nuova) in FORMULE_V4.items():
        assert SalaryRule.query.filter_by(workspace_id=ws.id, code=codice).one().amount_python_compute == nuova
    assert SalaryRule.query.filter_by(workspace_id=ws.id, code="TRATT_INT").one().condition_python == TRATT_COND
    assert n == {s.id: T(s, "NET") for s in Payslip.query.filter_by(workspace_id=ws.id)}
    _registra(docente, _dip(ws, "0004"))
    assert T(_busta(docente, ws, "0004", 10, STR50=4), "SOST5") == -2.41


def test_passi_del_laboratorio(docente, ws):
    from masterpayroll.blueprints.esercizio import ESERCIZI, stato_passi
    lab = "laboratorio-specialistico"
    docente.post("/esercizio/scegli", data={"esercizio": lab})
    ids = [p["id"] for p in ESERCIZI[lab]["passi"]]
    stato = lambda i: stato_passi(ws, lab)[ids.index(i)]  # noqa: E731
    assert not stato("sost-requisiti")
    _registra(docente, _dip(ws, "0004"))
    assert stato("sost-requisiti")
    s = Payslip.query.filter_by(workspace_id=ws.id, employee_id=_dip(ws, "0004").id, date_from=date(2026, 9, 1)).one()
    lordo = T(s, "STR50")
    invia = lambda v: docente.post("/esercizio/spunta", data={"passo": "sost-calcolo", "azione": "fatto",  # noqa: E731
                                   "risposta": f"{v:.2f}".replace(".", ",")}, follow_redirects=True).get_data(as_text=True)
    assert "Prima togli i contributi" in invia(lordo * .15) and not stato("sost-calcolo")
    assert "Non torna ancora" in invia(1)
    assert "Esatto" in invia(lordo * (1 + T(s, "INPS_DIP") / T(s, "IMP_PREV")) * .15) and stato("sost-calcolo")
