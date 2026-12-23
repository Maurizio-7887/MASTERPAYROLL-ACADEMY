from decimal import Decimal
import pytest
from masterpayroll.contributi_p8 import calcola,giornale

@pytest.mark.parametrize("precedente,massimale,base,contributo",[(0,None,1500,450),(9500,10000,500,150),(10000,10000,0,0)])
def test_limiti(precedente,massimale,base,contributo):
    r=calcola(lordo=1500,imponibile_precedente=precedente,massimale=massimale,aliquota_ditta=30,fonte="Scenario didattico")
    assert r["imponibile"]==base
    assert r["contributi_ditta"]==contributo

def test_giornale():
    r=giornale(450)
    assert sum(x["dare"] for x in r)==sum(x["avere"] for x in r)==Decimal(450)

def test_aliquota_non_valida():
    with pytest.raises(ValueError):
        calcola(lordo=1500,imponibile_precedente=0,massimale=None,aliquota_ditta=101,fonte="Scenario")
