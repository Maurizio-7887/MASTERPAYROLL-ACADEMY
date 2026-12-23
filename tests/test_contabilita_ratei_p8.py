from decimal import Decimal
import pytest
from masterpayroll.contabilita_ratei_p8 import riconcilia

def run(**kw):
    d=dict(saldo_iniziale=1200,maturato=600,liquidato=1500,contributi=150,imposta="310.50")
    d.update(kw)
    return riconcilia(**d)

def test_quadratura():
    r=run()
    assert r["residuo"]==300
    assert r["netto"]==Decimal("1039.50")
    assert r["dare"]==r["avere"]==2100

def test_solo_maturazione():
    r=run(liquidato=0,contributi=0,imposta=0)
    assert r["residuo"]==1800 and r["dare"]==r["avere"]==600

def test_estinzione():
    assert run(liquidato=1800)["residuo"]==0

@pytest.mark.parametrize("kw",[{"liquidato":1801},{"imposta":1500},{"maturato":-1}])
def test_errori(kw):
    with pytest.raises(ValueError): run(**kw)
