from masterpayroll.control_tower_docente import sintetizza

def test_non_affrontato():
    assert sintetizza([])["ultimo"] is None

def test_completo():
    assert sintetizza([25,100])["stato"]=="Completo"

def test_regressione():
    s=sintetizza([100,50])
    assert s["migliore"]==100 and s["ultimo"]==50 and s["stato"]=="Da perfezionare"

def test_zero_non_assente():
    assert sintetizza([0])["tentativi"]==1
