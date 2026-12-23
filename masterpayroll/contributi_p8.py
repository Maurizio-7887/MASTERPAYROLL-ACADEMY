"""Calcolo incrementale didattico: nessuna aliquota o soglia normativa implicita."""
from decimal import Decimal
from .assistenza730 import denaro
from .mensilita_aggiuntive import arrotonda

def calcola(*,lordo,imponibile_precedente,massimale,aliquota_ditta,fonte):
    l,p=map(denaro,(lordo,imponibile_precedente))
    a=Decimal(str(aliquota_ditta))
    if not a.is_finite() or not 0<=a<=100 or not str(fonte or "").strip():
        raise ValueError("Aliquota aziendale e fonte obbligatorie.")
    m=denaro(massimale) if massimale is not None else None
    base=l if m is None else min(l,max(Decimal(0),m-p))
    contributo=arrotonda(base*a/100)
    return dict(imponibile=base,escluso=l-base,contributi_ditta=contributo,
        costo_incrementale=l+contributo,fonte=fonte)

def giornale(importo):
    a=denaro(importo)
    return [dict(conto="Oneri sociali INPS P8",dare=a,avere=Decimal(0)),
            dict(conto="Debiti INPS P8",dare=Decimal(0),avere=a)]
