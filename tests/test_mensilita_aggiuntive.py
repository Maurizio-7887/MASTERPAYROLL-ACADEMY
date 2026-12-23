from decimal import Decimal as D
import pytest
from masterpayroll.mensilita_aggiuntive import quattordicesima,arretrati

def q(**kw):
    d=dict(prevista=True,base=2400,mesi_utili=9,gia_liquidato=300,fonte="CCNL didattico")
    d.update(kw)
    return quattordicesima(**d)

def a(**kw):
    d=dict(anno_competenza=2026,anno_pagamento=2027,lordo=1000,contributi=100,aliquota=23,regime="separato",fonte="Scenario didattico")
    d.update(kw)
    return arretrati(**d)

def test_ratei():
    assert q()["maturato"]==1800 and q()["residuo"]==1500

def test_non_prevista():
    assert q(prevista=False,gia_liquidato=0)["residuo"]==0

def test_arretrati():
    assert a()["imposta"]==207 and a()["netto"]==693

def test_corrente():
    assert a(anno_competenza=2027,regime="ordinario")["netto"]==693

@pytest.mark.parametrize("kw",[{"mesi_utili":13},{"gia_liquidato":2000},{"base":-1},{"fonte":""}])
def test_ratei_errori(kw):
    with pytest.raises(ValueError): q(**kw)

@pytest.mark.parametrize("kw",[{"anno_competenza":2027},{"aliquota":"NaN"},{"contributi":1100},{"regime":"altro"}])
def test_arretrati_errori(kw):
    with pytest.raises(ValueError): a(**kw)
