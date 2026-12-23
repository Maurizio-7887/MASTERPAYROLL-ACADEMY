from decimal import Decimal
import pytest
from masterpayroll.permessi104 import calcola_permesso,prospetto_contabile

def caso(**kw):
    p=dict(modalita="giorni",richiesto=2,fruito=1,limite=3,ore_giornata=8,
        retribuzione_oraria=15,aliquota=100,anticipato=True,fonte="Scenario didattico")
    p.update(kw)
    return calcola_permesso(**p)

def test_giorni():
    r=caso()
    assert r["ore"]==16 and r["residuo"]==0
    assert r["riduzione"]==r["credito_inps"]==Decimal("240.00")
    c=prospetto_contabile(r)
    assert c["dare"]==c["avere"]==480

def test_ore():
    r=caso(modalita="ore",richiesto=4,fruito=8,limite=24)
    assert r["residuo"]==12 and r["indennita"]==60

def test_diretto():
    r=caso(anticipato=False)
    assert r["credito_inps"]==0 and r["pagamento_diretto"]==240

@pytest.mark.parametrize("kw",[dict(richiesto=3),dict(richiesto=0),dict(richiesto=1.5),
    dict(fruito=-1),dict(aliquota=101),dict(aliquota="NaN"),dict(fonte=""),dict(anticipato="si")])
def test_errori(kw):
    with pytest.raises(ValueError):
        caso(**kw)
