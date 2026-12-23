"""P8: calcoli didattici parametrizzati, senza aliquote normative presunte."""
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from .assistenza730 import denaro

def arrotonda(v):
    return v.quantize(Decimal(".01"),rounding=ROUND_HALF_UP)

def quattordicesima(*,prevista,base,mesi_utili,divisore=12,gia_liquidato=0,fonte):
    if type(prevista) is not bool or type(mesi_utili) is not int or type(divisore) is not int or not 1<=divisore<=12 or not 0<=mesi_utili<=divisore or not str(fonte).strip():
        raise ValueError("Parametri contrattuali non validi.")
    b,g=map(denaro,(base,gia_liquidato))
    maturato=arrotonda(b*mesi_utili/divisore) if prevista else Decimal(0)
    if g>maturato:
        raise ValueError("Liquidato superiore al maturato: rettifica necessaria.")
    return dict(maturato=maturato,liquidato=g,residuo=maturato-g,fonte=fonte)

def arretrati(*,anno_competenza,anno_pagamento,lordo,contributi,aliquota,regime,fonte):
    if type(anno_competenza) is not int or type(anno_pagamento) is not int or not 2000<=anno_competenza<=anno_pagamento<=2100 or not str(fonte).strip():
        raise ValueError("Anno o fonte non validi.")
    if regime not in ("ordinario","separato") or (regime=="separato" and anno_competenza==anno_pagamento):
        raise ValueError("Regime fiscale non coerente.")
    l,c=map(denaro,(lordo,contributi))
    try:
        a=Decimal(str(aliquota))
        if not a.is_finite() or not 0<=a<=100 or c>l:
            raise ValueError("Aliquota o contributi non validi.")
    except InvalidOperation as exc:
        raise ValueError("Aliquota non valida.") from exc
    imponibile=l-c
    imposta=arrotonda(imponibile*a/100)
    return dict(lordo=l,contributi=c,imponibile=imponibile,imposta=imposta,netto=imponibile-imposta,regime=regime,fonte=fonte,avviso="Aliquota didattica: verificare condizioni di tassazione separata e calcolo IRPEF effettivo.")
