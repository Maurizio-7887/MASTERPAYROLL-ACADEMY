import pytest
from masterpayroll.riconcilia_cu import simulazione_conguaglio

def test_zero():
    assert simulazione_conguaglio(0,0,365)["saldo"]==0

def test_credito():
    assert simulazione_conguaglio(0,100,365)["credito"]==100

def test_debito():
    assert simulazione_conguaglio(40000,0,365)["debito"]>0

@pytest.mark.parametrize("giorni",[0,366,-1])
def test_giorni(giorni):
    with pytest.raises(ValueError):
        simulazione_conguaglio(1000,0,giorni)
