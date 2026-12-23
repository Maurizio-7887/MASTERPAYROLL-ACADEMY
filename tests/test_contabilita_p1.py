from datetime import date
from decimal import Decimal
import pytest
from masterpayroll.genitorialita import calcola_obbligatorio, riconcilia_cedolino
from masterpayroll.contabilita_p1 import prospetto_contabile

def scenario(anticipato=True):
    return calcola_obbligatorio(evento="maternita_obbligatoria",
        inizio=date(2027,4,1), fine=date(2027,4,15), mese=date(2027,4,1),
        mensile=2400, rmg=80, giorni_indennizzabili=15, aliquota=80,
        integrazione_pct=100, anticipato=anticipato, fonte_parametri="LAB")

def test_quadratura_anticipo():
    p=prospetto_contabile(scenario())
    assert p["dare"]==p["avere"]==Decimal("2400")
    assert p["credito_inps"]==Decimal("960")
    assert sum(r["dare"] for r in p["righe"] if r["conto"]=="INPS c/anticipazioni")==Decimal("960")

def test_quadratura_diretto():
    r=scenario(False)
    p=prospetto_contabile(r)
    assert p["dare"]==p["avere"]==Decimal("1440")
    assert p["credito_inps"]==0
    assert not any(x["conto"]=="INPS c/anticipazioni" for x in p["righe"])
    assert riconcilia_cedolino(r)["variazione_lordo_aziendale"]==Decimal("-960")

def test_credito_incoerente():
    r=scenario()
    r["credito_inps"]=Decimal("1920")
    with pytest.raises(ValueError):
        prospetto_contabile(r)
