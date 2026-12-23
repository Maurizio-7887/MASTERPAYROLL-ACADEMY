import pytest
from masterpayroll.trattenute_terzi import piano_trattenute,contabilita

def pratica(i=1,**kw):
    p=dict(id=i,tipo="cessione",creditore="Finanziaria Demo",priorita=i,residuo=1000,rata=300,limite_pct=20,fonte="Scenario didattico")
    p.update(kw)
    return p

def test_priorita():
    p=piano_trattenute(1500,[pratica(2,tipo="delega"),pratica()],30)
    assert [r["trattenuta"] for r in p["righe"]]==[300,150]
    assert p["netto_finale"]==1050
    assert contabilita(p)["dare"]==contabilita(p)["avere"]==450

def test_estinzione():
    p=piano_trattenute(1500,[pratica(residuo=80)],30)
    assert p["righe"][0]["estinto"] and p["totale"]==80

def test_limite():
    assert piano_trattenute(1000,[pratica()],10)["totale"]==100

@pytest.mark.parametrize("kw",[dict(rata=-1),dict(limite_pct=101),dict(fonte=""),dict(priorita=0)])
def test_errori(kw):
    with pytest.raises(ValueError):
        piano_trattenute(1000,[pratica(**kw)],30)

def test_duplicato():
    with pytest.raises(ValueError):
        piano_trattenute(1000,[pratica(),pratica()],30)
