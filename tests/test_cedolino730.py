from decimal import Decimal as D
import pytest
from masterpayroll.cedolino730 import voci_cedolino,riconcilia,prospetto_fiscale

R=dict(rimborso="250",trattenuta="400",secondo_acconto="50",interessi="0",variazione_netto="-200")

def test_quadratura():
    v=voci_cedolino(R)
    r=riconcilia(R,1800,1600,v)
    assert r["voci_quadrate"] and r["netto_quadrato"]
    assert r["netto_atteso"]==D("1600")

def test_errore():
    with pytest.raises(ValueError):
        voci_cedolino(dict(R,variazione_netto=0))

def test_duplicato():
    v=voci_cedolino(R)
    with pytest.raises(ValueError):
        riconcilia(R,1800,1600,v+v)

def test_fiscale():
    r=prospetto_fiscale(R)
    assert r["credito_f24"]==250 and r["debito_f24"]==450

def test_netto_errato():
    assert not riconcilia(R,1800,1700,voci_cedolino(R))["netto_quadrato"]
