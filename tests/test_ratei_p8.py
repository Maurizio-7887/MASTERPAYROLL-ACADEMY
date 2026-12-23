from datetime import date
from decimal import Decimal
import pytest
from masterpayroll.ratei_p8 import maturazione

def c(start=date(2027,1,1),end=None,base=2400,mensilita=14):
    return dict(inizio=start,fine=end,base=base,mensilita=mensilita)

def run(cs):
    return maturazione(cs,date(2027,1,1),date(2027,6,30),15,"CCNL didattico")

def test_intero():
    assert run([c()])["maturato"]==1200

def test_assunzione():
    assert run([c(date(2027,3,18))])["maturato"]==600

def test_cessazione():
    assert run([c(end=date(2027,3,15))])["maturato"]==600

def test_tredici():
    assert run([c(mensilita=13)])["maturato"]==0

def test_sovrapposizione():
    with pytest.raises(ValueError): run([c(),c()])

def test_part_time():
    assert run([c(base=1200)])["maturato"]==600
