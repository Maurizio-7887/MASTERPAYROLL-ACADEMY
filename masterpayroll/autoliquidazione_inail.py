"""Calcolo didattico, non sostituisce le basi di calcolo ufficiali INAIL."""
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from .assistenza730 import denaro

def premio(retribuzioni,tasso_per_mille):
    base=denaro(retribuzioni)
    try:
        t=Decimal(str(tasso_per_mille))
        if not t.is_finite() or not 0<=t<=1000:
            raise ValueError("Tasso per mille non valido.")
        return (base*t/1000).quantize(Decimal(".01"),rounding=ROUND_HALF_UP)
    except InvalidOperation as exc:
        raise ValueError("Tasso non valido.") from exc

def autoliquidazione(*,retribuzioni,tasso,anticipo_precedente,base_previsionale,tasso_nuovo,accantonamenti,anno,fonte):
    if type(anno) is not int or not 2000<=anno<=2100 or not str(fonte).strip():
        raise ValueError("Anno e fonte dei parametri obbligatori.")
    eff=premio(retribuzioni,tasso)
    anticipo=denaro(anticipo_precedente)
    rata=premio(base_previsionale,tasso_nuovo)
    acc=denaro(accantonamenti)
    regolazione=eff-anticipo
    saldo=regolazione+rata
    return dict(premio_effettivo=eff,regolazione=regolazione,rata_anticipata=rata,saldo=saldo,
        debito=max(saldo,Decimal(0)),credito=max(-saldo,Decimal(0)),scostamento_accantonamenti=eff-acc,
        anno=anno,fonte=fonte,avviso="SIMULAZIONE DIDATTICA - NON INVIARE. Riduzioni, addizionali, rate e basi ufficiali DA VERIFICARE.")
