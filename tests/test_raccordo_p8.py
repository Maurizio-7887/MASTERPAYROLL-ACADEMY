import pytest
from masterpayroll.raccordo_p8 import ripartisci

def test_ordinario():
    r=ripartisci(1500,150,310.50,"ordinario")
    assert r["imponibile_ordinario"]==1350
    assert r["imponibile_separato"]==0
    assert r["netto"]==1039.50

def test_separato():
    r=ripartisci(1000,100,207,"separato")
    assert r["imponibile_separato"]==900
    assert r["ritenute_ordinarie"]==0
    assert r["ritenute_separate"]==207

@pytest.mark.parametrize("args",[(100,101,0,"ordinario"),(100,0,101,"ordinario"),(100,0,0,"altro")])
def test_invalidi(args):
    with pytest.raises(ValueError):
        ripartisci(*args)
