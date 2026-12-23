from masterpayroll.models import Employee, PayslipRun, db


def test_lotto_non_si_chiude_senza_cedolini_confermati(docente, ws):
    r = docente.post('/runs/new', data={'name': 'Collaudo', 'date_start': '2026-10-01', 'date_end': '2026-10-31'})
    url = r.headers['Location']
    rid = int(url.rsplit('/', 1)[-1])
    docente.post(url, data={'action': 'close_payslip_run'})
    assert db.session.get(PayslipRun, rid).state == 'draft'
    emp = Employee.query.filter_by(workspace_id=ws.id, active=True).first()
    dati = {'action': 'generate', 'employee_ids': [emp.id, emp.id]}
    docente.post(url, data=dati)
    docente.post(url, data=dati)
    db.session.expire_all()
    run = db.session.get(PayslipRun, rid)
    assert len(run.slip_ids) == 1
    assert b'Controllo prima della chiusura' in docente.get(url).data
    docente.post(url, data={'action': 'close_payslip_run'})
    db.session.expire_all()
    assert db.session.get(PayslipRun, rid).state == 'draft'
    sid = run.slip_ids[0].id
    docente.post('/payslips/bulk', data={'action': 'done', 'ids': [sid]})
    docente.post(url, data={'action': 'close_payslip_run'})
    db.session.expire_all()
    assert db.session.get(PayslipRun, rid).state == 'close'


def test_accesso_academy(app):
    c = app.test_client()
    r = c.get('/login')
    assert r.status_code == 200 and b'Paghe e Personale' in r.data
    assert b'Entra nel gestionale' in r.data
    assert c.get('/static/accesso-payroll.webp').status_code == 200


def test_guida_non_consente_di_spuntare_operazioni(docente, ws):
    from masterpayroll.blueprints.esercizio import stato_passi, ESERCIZI, DEFAULT
    p = next(p for p in ESERCIZI[DEFAULT]["passi"] if p["id"] == "assunto")
    assert p["check"] is not None
    r = docente.post('/esercizio/spunta', data={'passo': 'assunto', 'azione': 'fatto'})
    assert r.status_code == 400
    i = ESERCIZI[DEFAULT]["passi"].index(p)
    assert stato_passi(ws, DEFAULT)[i] == ""


def test_laboratorio_adempimenti_reale(docente, ws):
    from flask import template_rendered
    from masterpayroll.models import Payslip
    viste = []
    def raccogli(sender, template, context, **extra):
        if template.name == "f24/adempimenti_lab.html":
            viste.append(context)
    from flask import current_app
    with template_rendered.connected_to(raccogli, current_app._get_current_object()):
        r = docente.get('/adempimenti-lab?anno=2026&mese=9')
    assert r.status_code == 200 and b'UniEmens' in r.data and b'770' in r.data
    s = Payslip.query.filter_by(workspace_id=ws.id, state='done').all()
    assert len(viste[-1]['elenco']) == 8
    assert abs(viste[-1]['tot']['imponibile'] - sum(x.get_salary_line_total('IMP_PREV') for x in s)) < 0.01
    assert viste[-1]['mesi_presenti'] == [9]
    assert docente.get('/adempimenti-lab?anno=2026&mese=13').status_code == 400


def test_rettifiche_registri_conservano_segno():
    from types import SimpleNamespace as N
    from masterpayroll.blueprints.f24 import _movimenti_registri
    regs = {1:N(f24_sezione='erario',f24_tipo='debito')}
    normale = N(credit_note=False,line_ids=[N(register_id=1,total=-300,code='IRPEF'),
                        N(register_id=1,total=100,code='CONG_IRPEF')])
    storno = N(credit_note=True,line_ids=[N(register_id=1,total=-50,code='IRPEF')])
    assert _movimenti_registri([normale,storno],regs) == {1:150}


def test_guida_contesto_isolato(ws):
    import pytest
    from masterpayroll.blueprints.esercizio import stato_passi, _W
    with pytest.raises(LookupError):
        _W.get()
    stato_passi(ws)
    with pytest.raises(LookupError):
        _W.get()
