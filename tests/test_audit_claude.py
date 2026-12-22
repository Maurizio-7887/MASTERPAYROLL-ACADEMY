"""Regressioni sui rilievi della revisione indipendente."""
from datetime import date
import pytest
from masterpayroll import fiscale, payroll
from masterpayroll.models import PayslipRun, Payslip, db
from masterpayroll.blueprints.esercizio import pagina_del_passo


def test_fisco_periodo_non_intero():
    assert fiscale.detrazione_lavoro_periodo(6000, 92) == 690
    assert fiscale.detrazione_lavoro_periodo(6000, 92, True) == 1380
    assert fiscale.detrazione_lavoro_periodo(6000, 0) == 0
    assert fiscale.cuneo_indennita(6000, 92) == pytest.approx(288)
    assert fiscale.trattamento_integrativo_annuo(6000, 92) == pytest.approx(1200 * 92 / 365)


def test_guida_dettaglio_non_rimanda_al_menu():
    assert pagina_del_passo("gruppi.runs", "gruppi.run")
    assert pagina_del_passo("gruppi.runs", "buste_paga.payslip")
    assert not pagina_del_passo("gruppi.runs", "dipendenti.employees")


def test_lotto_chiuso_duplicato_storno_e_busta_vuota(ws):
    run = PayslipRun.query.filter_by(workspace_id=ws.id, state="close").first()
    assert run and len(run.slip_ids) > 1
    originale, altra = run.slip_ids[:2]
    with pytest.raises(payroll.UserError):
        payroll.action_payslip_draft(originale)
    duplicata = payroll.copy_payslip(altra)
    with pytest.raises(payroll.UserError, match="già una busta"):
        payroll.action_payslip_done(duplicata, without_compute_sheet=True)
    storno = payroll.refund_sheet(originale)
    assert storno.state == "done" and originale.refunded_id == storno.id
    with pytest.raises(payroll.UserError, match="già uno storno"):
        payroll.refund_sheet(originale)
    vuota = Payslip(workspace_id=ws.id, employee_id=altra.employee_id, struct_id=altra.struct_id,
                   contract_id=altra.contract_id, date_from=date(2027, 1, 1), date_to=date(2027, 1, 31))
    db.session.add(vuota)
    db.session.flush()
    with pytest.raises(payroll.UserError, match="non contiene righe"):
        payroll.action_payslip_done(vuota, without_compute_sheet=True)
