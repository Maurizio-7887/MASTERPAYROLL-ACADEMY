"""Verify real authenticated GET routes and Jinja rendering of specialist labs."""
import pytest


@pytest.mark.parametrize("path", [
    "/genitorialita/verifica",
    "/permessi104", "/permessi104/verifica",
    "/trattenute-terzi", "/trattenute-terzi/contabilita", "/trattenute-terzi/verifica",
    "/cassa-integrazione", "/cassa-integrazione/adempimenti", "/cassa-integrazione/verifica",
    "/unilav", "/unilav/verifica",
    "/assistenza-730", "/assistenza-730/verifica", "/assistenza-730/prospetto",
    "/autoliquidazione-inail", "/autoliquidazione-inail/verifica",
    "/competenze-p8", "/competenze-p8/prospetto", "/competenze-p8/verifica",
    "/competenze-p8/ratei", "/competenze-p8/riconciliazione",
    "/competenze-p8/registro", "/competenze-p8/giornale",
    "/controllo-mensile", "/chiusure-mensili", "/chiusure-annuali",
    "/progressivi-integrati", "/riconcilia-adempimenti", "/riconcilia-cu",
    "/apertura-esercizio",
])
def test_laboratorio_render(docente, path):
    response = docente.get(path, follow_redirects=True)
    assert response.status_code == 200, path
    assert response.mimetype == "text/html", path
    assert response.request.path != "/login", path
    assert len(response.data) > 500, path


def test_riconciliazione_p8_operativa(docente):
    response = docente.post("/competenze-p8/riconciliazione", data={
        "saldo_iniziale": "1200", "maturato": "600", "liquidato": "1500",
        "contributi": "150", "imposta": "310.50",
    }, follow_redirects=True)
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Residuo: 300.00" in html
    assert "Netto: 1039.50" in html
    assert "Costo quattordicesima" in html
    assert "Debiti previdenziali" in html
    assert html.count("2100.00") >= 2


def test_riconciliazione_p8_rifiuta_eccesso(docente):
    response = docente.post("/competenze-p8/riconciliazione", data={
        "saldo_iniziale": "1200", "maturato": "600", "liquidato": "1801",
        "contributi": "150", "imposta": "310.50",
    }, follow_redirects=True)
    assert response.status_code in (200, 400, 422)
    assert "Liquidazione superiore al debito maturato" in response.get_data(as_text=True)
