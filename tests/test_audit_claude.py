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


def test_safe_eval_formattazioni_e_assente_confermato(ws):
    from masterpayroll.safe_eval import safe_eval, SafeEvalError
    for expr in ('"%20000000d" % 1', 'f"{1:20000000}"','f"{1:{20000000}}"'):
        with pytest.raises(SafeEvalError): safe_eval(expr)
    assert safe_eval('7 % 3')==1
    assert safe_eval('f"{1.234:.2f}"')=='1.23'
    slip=Payslip.query.filter_by(workspace_id=ws.id,state='done',credit_note=False).first()
    with pytest.raises(payroll.UserError,match="cedolino confermato"):
        payroll.verifica_assenza_modificabile(ws.id,slip.employee_id,slip.date_from,slip.date_to)
