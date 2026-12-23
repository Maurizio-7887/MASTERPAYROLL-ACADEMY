"""SIMULAZIONE DIDATTICA - NON INVIARE. Parametri normativi da verificare."""
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation

def numero(v):
    try:
        n=Decimal(str(v))
    except (InvalidOperation,ValueError):
        raise ValueError("Valore numerico non valido.")
    if not n.is_finite() or n<0:
        raise ValueError("Valore negativo o non finito.")
    return n

def euro(v):
    return v.quantize(Decimal(".01"),rounding=ROUND_HALF_UP)

def calcola(*,tipo,anno,ore_previste,ore_sospese,retribuzione_oraria,aliquota,massimale_orario,modalita,fonte):
    if tipo not in ("CIGO","CIGS","FIS") or modalita not in ("anticipo","diretto"):
        raise ValueError("Tipo o modalità non valida.")
    if not isinstance(anno,int) or not 2000<=anno<=2100 or not str(fonte or "").strip():
        raise ValueError("Anno e fonte dei parametri obbligatori.")
    previste,sospese,paga,pct,cap=map(numero,(ore_previste,ore_sospese,retribuzione_oraria,aliquota,massimale_orario))
    if not 0<previste<=744 or sospese>previste or not 0<pct<=100 or not 0<cap<=10000 or not 0<paga<=10000:
        raise ValueError("Ore o parametri fuori limite.")
    persa=euro(sospese*paga)
    teorico=euro(sospese*paga*pct/100)
    massimale=euro(sospese*cap)
    trattamento=min(teorico,massimale)
    anticipo=trattamento if modalita=="anticipo" else Decimal("0.00")
    diretto=trattamento-anticipo
    return dict(tipo=tipo,anno=anno,ore_lavorate=previste-sospese,ore_sospese=sospese,
        retribuzione_persa=persa,teorico=teorico,massimale=massimale,trattamento=trattamento,
        anticipo=anticipo,diretto=diretto,recupero=anticipo,
        variazione_lorda_cedolino=anticipo-persa,perdita_lorda_complessiva=persa-trattamento,
        fonte=fonte,avviso="Parametri didattici; massimale orario fornito, non derivato automaticamente da norme INPS.")

def scritture_incrementali(r):
    """Prospetto lordo, prima di contributi e imposte; non è il netto fiscale."""
    a=r["anticipo"]
    return [{"conto":"Crediti verso INPS","dare":a,"avere":Decimal(0)},
            {"conto":"Dipendenti c/retribuzioni","dare":Decimal(0),"avere":a}] if a else []
