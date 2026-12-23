from decimal import Decimal as D
import pytest
from masterpayroll.assistenza730 import rate,piano_mese,giornale

def test_rate():
    assert rate("100",3)==[D("33.34"),D("33.33"),D("33.33")]
    assert sum(rate("0.01",3))==D(".01")

def scenario(**kw):
    d=dict(credito_residuo=600,debito_residuo=900,rata=300,arretrato=100,secondo_acconto=200,capienza_netto=450,capienza_rimborso=250,interessi=10)
    d.update(kw)
    return piano_mese(**d)

def test_incapienza():
    r=scenario()
    assert r["trattenuta"]==400 and r["secondo_acconto"]==50
    assert r["acconto_residuo"]==150 and r["interessi_residui"]==10
    assert r["rimborso"]==250 and r["credito_residuo"]==350
    assert r["variazione_netto"]==-200
    j=giornale(r)
    assert sum(x["dare"] for x in j)==sum(x["avere"] for x in j)==700

def test_zero():
    r=scenario(capienza_netto=0,capienza_rimborso=0)
    assert r["variazione_netto"]==0 and r["arretrato"]==400

@pytest.mark.parametrize("kw",[{"rata":1000},{"capienza_netto":-1},{"interessi":"NaN"},{"credito_residuo":"1.001"}])
def test_errori(kw):
    with pytest.raises(ValueError):
        scenario(**kw)
