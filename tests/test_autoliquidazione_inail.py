from decimal import Decimal as D
import pytest
from masterpayroll.autoliquidazione_inail import premio,autoliquidazione

def scenario(**kw):
    d=dict(retribuzioni=200000,tasso=15,anticipo_precedente=2700,base_previsionale=210000,tasso_nuovo=15,accantonamenti=2900,anno=2027,fonte="Scenario didattico")
    d.update(kw)
    return autoliquidazione(**d)

def test_normale():
    r=scenario()
    assert r["premio_effettivo"]==3000
    assert r["regolazione"]==300 and r["rata_anticipata"]==3150
    assert r["saldo"]==3450 and r["scostamento_accantonamenti"]==100

def test_credito():
    r=scenario(anticipo_precedente=7000)
    assert r["credito"]==850 and r["debito"]==0

def test_centesimi():
    assert premio("123.45","12.5")==D("1.54")

@pytest.mark.parametrize("kw",[{"tasso":-1},{"tasso_nuovo":"NaN"},{"retribuzioni":-1},{"fonte":""},{"anno":True}])
def test_errori(kw):
    with pytest.raises(ValueError):
        scenario(**kw)
