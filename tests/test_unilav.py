from datetime import date
import pytest
from masterpayroll.unilav import prepara,impronta,ricevuta
I=date(2027,1,1)
F=date(2027,6,30)

@pytest.mark.parametrize("evento,decorrenza,extra",[("assunzione",I,{}),("proroga",F,{"nuova_fine":date(2027,12,31)}),("trasformazione",F,{"nuovo_tipo":"indeterminato"}),("cessazione",F,{})])
def test_eventi(evento,decorrenza,extra):
    d=prepara(evento,I,F,"determinato",decorrenza,**extra)
    assert ricevuta(d,1)["impronta"]==impronta(d)
    assert d["evento"]==evento

@pytest.mark.parametrize("evento,decorrenza,extra",[("assunzione",F,{}),("proroga",F,{"nuova_fine":I}),("trasformazione",F,{}),("cessazione",date(2026,1,1),{})])
def test_errori(evento,decorrenza,extra):
    with pytest.raises(ValueError):
        prepara(evento,I,F,"determinato",decorrenza,**extra)
