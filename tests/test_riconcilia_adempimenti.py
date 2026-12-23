from decimal import Decimal
from masterpayroll.riconcilia_adempimenti import confronta

def test_uguali():
    assert confronta("INPS",100,100)["quadrato"]

def test_differenza():
    assert confronta("INPS",100,99.99)["differenza"]==Decimal(".01")

def test_storno():
    assert confronta("Storno",-100,-100)["quadrato"]

def test_credito():
    assert not confronta("Credito",100,-100)["quadrato"]
