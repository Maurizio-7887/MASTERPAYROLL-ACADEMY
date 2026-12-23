from datetime import date
from decimal import Decimal
import pytest
from masterpayroll.genitorialita import calcola_obbligatorio

def calcola(**kw):
    dati=dict(evento="maternita_obbligatoria", inizio=date(2027,4,1),
              fine=date(2027,4,15), mese=date(2027,4,1), mensile=2400,
              rmg=80, giorni_indennizzabili=15, aliquota=80,
              integrazione_pct=100, anticipato=True, fonte_parametri="Scenario LAB")
    dati.update(kw)
    return calcola_obbligatorio(**dati)

def test_maternita():
    r=calcola()
    assert r["riduzione"]==Decimal("1200")
    assert r["indennita"]==r["credito_inps"]==Decimal("960")
    assert r["integrazione"]==Decimal("240")
    assert r["pagamento_diretto"]==0

def test_paternita_diretta():
    r=calcola(evento="paternita_obbligatoria", aliquota=100, anticipato=False)
    assert r["pagamento_diretto"]==Decimal("1200")
    assert r["credito_inps"]==r["anticipo_inps"]==r["integrazione"]==0

def test_competenza():
    r=calcola(inizio=date(2027,3,28), fine=date(2027,4,2), giorni_indennizzabili=2)
    assert r["giorni_calendario"]==2
    assert r["riduzione"]==Decimal("160")
    assert r["indennita"]==Decimal("128")

@pytest.mark.parametrize("kw",[
    {"giorni_indennizzabili":16},{"giorni_indennizzabili":0},
    {"aliquota":101},{"rmg":"NaN"},{"mensile":-1},
    {"fonte_parametri":""},{"anticipato":"si"},
    {"mese":date(2027,4,2)},{"evento":"parentale"},
])
def test_errori(kw):
    with pytest.raises(ValueError):
        calcola(**kw)
