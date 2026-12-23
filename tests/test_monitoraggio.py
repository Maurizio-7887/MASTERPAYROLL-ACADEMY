"""Avanzamento per il pannello docente centrale: chiave, contenuto, sola lettura."""
from masterpayroll import ensure_workspace
from masterpayroll.models import Attivita, EsercizioSpunta, User, db

K = "chiave-di-prova-monitoraggio-1"


def _allievo():
    u = User(username="ada.rossi", display_name="Rossi Ada", role="allievo", classe="Firenze")
    u.set_password("prova-1234")
    db.session.add(u)
    db.session.commit()
    ensure_workspace(u)
    return u


def test_serve_la_chiave(app, monkeypatch):
    c = app.test_client()
    monkeypatch.delenv("MONITOR_API_KEY", raising=False)
    assert c.get("/api/monitoraggio-docente", headers={"X-Api-Key": ""}).status_code == 403
    monkeypatch.setenv("MONITOR_API_KEY", K)
    assert c.get("/api/monitoraggio-docente").status_code == 403
    assert c.get("/api/monitoraggio-docente", headers={"X-Api-Key": "sbagliata"}).status_code == 403
    assert c.get("/api/monitoraggio-docente", headers={"X-Api-Key": K}).json["allievi"] == []


def test_avanzamento(app, monkeypatch):
    monkeypatch.setenv("MONITOR_API_KEY", K)
    u = _allievo()
    h = {"X-Api-Key": K}
    c = app.test_client()
    a = c.get("/api/monitoraggio-docente", headers=h).json["allievi"][0]
    assert a["nome"] == "Rossi Ada" and a["ultima_attivita"] is None
    prima = a["percorsi"][0]
    s = app.test_client()
    s.post("/login", data={"username": "ada.rossi", "password": "prova-1234"})
    s.get("/")
    from masterpayroll.blueprints.esercizio import ESERCIZI, DEFAULT
    p = next(x for x in ESERCIZI[DEFAULT]["passi"] if x["check"] is None)
    db.session.add(EsercizioSpunta(workspace_id=u.workspace.id, esercizio=DEFAULT, passo=p["id"]))
    db.session.commit()
    n = Attivita.query.count()
    b = c.get(f"/api/monitoraggio-docente?allievo={u.id}", headers=h).json["allievi"][0]
    assert b["percorsi"][0]["fatti"] == prima["fatti"] + 1 and b["ultima_attivita"] and b["azioni"]
    assert len(b["percorsi"][0]["fasi"]) == b["percorsi"][0]["totale"]
    assert Attivita.query.count() == n
    assert c.get("/api/monitoraggio-docente?allievo=999", headers=h).status_code == 404
