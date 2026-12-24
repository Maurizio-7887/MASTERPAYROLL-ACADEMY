from datetime import date
import io
import zipfile
import pytest
from masterpayroll import payroll
from masterpayroll.indennita import aliquote_apprendista, pratiche_periodo
from masterpayroll.models import Contract, Employee, Leave, LeaveType, Payslip, PraticaIndennita, db


def _busta(ws, emp, dal, al):
    c=emp.contract_ids[0]
    s=Payslip(workspace_id=ws.id,employee=emp,contract=c,struct=c.struct,date_from=dal,date_to=al)
    db.session.add(s);db.session.flush()
    payroll.onchange_employee(s,keep_contract=True,keep_struct=True)
    return s


def _assenza(ws,e,code,dal,al):
    t=LeaveType.query.filter_by(workspace_id=ws.id,code=code).one()
    lv=Leave(workspace_id=ws.id,employee=e,holiday_status=t,date_from=dal,date_to=al,state="validate")
    db.session.add(lv);db.session.flush()
    return lv


def test_apprendista_aliquote_busta(ws):
    c=Contract.query.filter_by(workspace_id=ws.id,contract_type="apprendistato").first()
    assert c
    assert aliquote_apprendista(c,date(2025,9,1),{}) == pytest.approx((5.84,3.11))
    assert aliquote_apprendista(c,date(2026,10,1),{}) == pytest.approx((5.84,4.61))
    assert aliquote_apprendista(c,date(2027,10,1),{}) == pytest.approx((5.84,11.61))
    s=_busta(ws,c.employee,date(2026,10,1),date(2026,10,31))
    payroll.compute_sheet(s)
    imp=s.get_salary_line_total("IMP_PREV")
    assert s.get_salary_line_total("INPS_DIP") == pytest.approx(-imp*.0584,abs=.01)
    assert s.get_salary_line_total("INPS_DITTA") == pytest.approx(imp*.0461,abs=.01)
    assert s.get_salary_line_total("INAIL")==0


def test_infortunio_e_parentale_cedolino(docente,ws):
    e=Employee.query.filter_by(workspace_id=ws.id,qualifica="operaio").first()
    c=e.contract_ids[0]
    dal,al=date(2026,11,1),date(2026,11,30)
    lv=_assenza(ws,e,"INF",date(2026,11,3),date(2026,11,8))
    s=_busta(ws,e,dal,al)
    with pytest.raises(payroll.UserError,match="Compila la pratica"):
        payroll.compute_sheet(s)
    r=docente.post(f"/leaves/{lv.id}/indennita",data=dict(mese="2026-11-01",rmg="100",aliquota="0",giorni_indennizzabili="0",carenza_pct="60",integrazione_pct="0",conferma_pratica="on"))
    assert r.status_code==302
    assert b"Pratiche" in docente.get(f"/leaves/{lv.id}/indennita").data
    # App context is the same; new practice now stored.
    p=PraticaIndennita.query.filter_by(leave_id=lv.id).one()
    out=pratiche_periodo(e,c,dal,al)
    assert out["inf_inail"] == 120
    assert out["inf_ditta"] == pytest.approx(c.retribuzione_mensile/30*2.8,abs=.01)
    payroll.compute_sheet(s)
    assert s.get_salary_line_total("INF_INAIL")==120
    assert s.get_salary_line_total("INF_RID")<0
    assert s.get_salary_line_total("TFR")>0
    # A changed practice cannot be confirmed with stale lines.
    p.rmg=120;db.session.flush()
    with pytest.raises(payroll.UserError,match="ricalcola"):
        payroll.action_payslip_done(s,without_compute_sheet=True)
    cong=_assenza(ws,e,"CONG",date(2026,11,18),date(2026,11,22))
    db.session.add(PraticaIndennita(workspace_id=ws.id,leave_id=cong.id,mese=dal,rmg=100,aliquota=80,
                                  giorni_indennizzabili=5,carenza_pct=60,integrazione_pct=0))
    db.session.flush()
    payroll.compute_sheet(s)
    assert s.get_salary_line_total("CONG_INPS")==400
    assert s.get_salary_line_total("CONG_RID")<0
    payroll.action_payslip_done(s,without_compute_sheet=True)
    assert s.state=="done"


def test_dossier(docente,ws):
    r=docente.get("/adempimenti-lab?anno=2026&mese=9&formato=zip")
    assert r.status_code==200
    with zipfile.ZipFile(io.BytesIO(r.data)) as z:
        expected = {
            "01_uniemens_DATI_LAB.csv", "01_uniemens_INTEGRATO_LAB.csv",
            "02_F24_DATI_LAB.csv", "03_CU_DATI_LAB.csv",
            "04_770_DATI_LAB.csv", "05_INAIL_DATI_LAB.csv",
            "06_LUL_RIGHE_CEDOLINI_LAB.csv", "LEGGIMI.txt",
            "07_P8_mensile_DATI_LAB.csv", "07_P8_annuale_DATI_LAB.csv",
            "P8_mensile_AVVISI.txt", "P8_annuale_AVVISI.txt",
        }
        assert set(z.namelist()) == expected
        assert len(z.namelist()) == len(expected)
        assert z.testzip() is None
        for periodo in ("mensile", "annuale"):
            header = z.read(f"07_P8_{periodo}_DATI_LAB.csv").decode("utf-8-sig").splitlines()[0]
            assert "contributi_ditta" in header.split(";")
            assert "ritenute_separate" in header.split(";")
            assert z.read(f"P8_{periodo}_AVVISI.txt").strip()
        assert b"imponibile" in z.read("01_uniemens_INTEGRATO_LAB.csv")
        assert b"NON INVIARE" in z.read("LEGGIMI.txt")
        assert b"imponibile" in z.read("01_uniemens_DATI_LAB.csv")
    assert docente.get("/static/virgilio.webp").status_code==200
