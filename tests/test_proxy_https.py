def test_redirect_dietro_proxy_resta_https(app):
    risposta = app.test_client().get("/docente", headers={"X-Forwarded-Proto": "https"})
    assert risposta.status_code == 308
    assert risposta.headers["Location"] == "https://localhost/docente/"
