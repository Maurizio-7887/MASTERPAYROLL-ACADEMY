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
