from decimal import Decimal
import pytest
from masterpayroll.cassa_integrazione import calcola,scritture_incrementali

BASE=dict(tipo="CIGO",anno=2027,ore_previste=160,ore_sospese=40,retribuzione_oraria=15,aliquota=80,massimale_orario=10,modalita="anticipo",fonte="Scenario didattico DA VERIFICARE")
def caso(**kw):
    return calcola(**(BASE|kw))

def test_massimale():
    r=caso()
    assert r["retribuzione_persa"]==600
    assert r["teorico"]==480
    assert r["trattamento"]==400
    assert r["recupero"]==400
    assert r["variazione_lorda_cedolino"]==-200
    assert r["ore_lavorate"]==120
    righe=scritture_incrementali(r)
    assert sum(x["dare"] for x in righe)==sum(x["avere"] for x in righe)==400

def test_diretto():
    r=caso(modalita="diretto")
    assert r["diretto"]==400 and r["recupero"]==0
    assert r["variazione_lorda_cedolino"]==-600
    assert not scritture_incrementali(r)

@pytest.mark.parametrize("tipo",["CIGO","CIGS","FIS"])
def test_sospensione_totale(tipo):
    assert caso(tipo=tipo,ore_sospese=160)["ore_lavorate"]==0

def test_zero():
    assert caso(ore_sospese=0)["trattamento"]==0

@pytest.mark.parametrize("kw",[{"ore_sospese":161},{"ore_sospese":-1},{"aliquota":101},{"massimale_orario":"NaN"},{"fonte":""},{"tipo":"altro"},{"modalita":"altro"}])
def test_errori(kw):
    with pytest.raises(ValueError):
        caso(**kw)
