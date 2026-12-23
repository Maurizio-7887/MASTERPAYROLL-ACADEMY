from decimal import Decimal
from types import SimpleNamespace
import pytest
from masterpayroll import correttore_p1

@pytest.fixture
def caso(monkeypatch):
    dati=dict(riduzione=Decimal("1200"), integrazione=Decimal("240"),
              anticipo_inps=Decimal("960"), pagamento_diretto=Decimal("0"))
    monkeypatch.setattr(correttore_p1,"pratiche_obbligatorie_periodo",lambda *a:[dati])
    v=dict(P1_RID=-1200,P1_DITTA=240,P1_INPS=960,P1_DIRETTO=0)
    slip=SimpleNamespace(id=1,state="done",credit_note=False,
        struct=SimpleNamespace(code="IT_ORD"),contract=object(),employee=object(),
        date_from=None,date_to=None,get_salary_line_total=lambda k:v[k])
    return slip,dati,v

def test_tutto_corretto(caso):
    s,d,v=caso
    assert correttore_p1.valuta_p1(s,d)["punti"]==100

def test_errore_manuale(caso):
    s,d,v=caso
    assert correttore_p1.valuta_p1(s,dict(d,anticipo_inps="950"))["punti"]==75

def test_errore_cedolino(caso):
    s,d,v=caso
    v["P1_INPS"]=950
    assert correttore_p1.valuta_p1(s,d)["punti"]==75

@pytest.mark.parametrize("risposta",["NaN","Infinity","", "abc"])
def test_input_non_valido(caso,risposta):
    s,d,v=caso
    assert correttore_p1.valuta_p1(s,dict(d,riduzione=risposta))["punti"]==75

def test_bozza_non_valutabile(caso):
    s,d,v=caso
    s.state="draft"
    with pytest.raises(ValueError):
        correttore_p1.valuta_p1(s,d)
