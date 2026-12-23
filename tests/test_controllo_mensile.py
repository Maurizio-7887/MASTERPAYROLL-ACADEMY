from decimal import Decimal
from masterpayroll.controllo_mensile import quadratura

def test_quadratura():
    assert quadratura([dict(dare=100,avere=0),dict(dare=0,avere=100)])["quadrato"]

def test_sbilancio():
    assert quadratura([dict(dare=100,avere=99.99)])["differenza"]==Decimal(".01")

def test_storno():
    assert quadratura([dict(dare=-100,avere=-100)])["quadrato"]

def test_centesimi():
    assert quadratura([dict(dare=.1,avere=.3),dict(dare=.2,avere=0)])["quadrato"]
