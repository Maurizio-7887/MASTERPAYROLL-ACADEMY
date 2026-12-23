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


def calcola_pratica(a):
    if a.mese.day!=1 or not str(a.riferimento or "").strip():
        raise ValueError("Mese o riferimento autorizzazione non valido.")
    if not numero(a.ore_sospese)<=numero(a.ore_autorizzate)<=numero(a.ore_previste):
        raise ValueError("Ore sospese superiori alle ore autorizzate.")
    return calcola(tipo=a.tipo,anno=a.mese.year,ore_previste=a.ore_previste,ore_sospese=a.ore_sospese,
        retribuzione_oraria=a.retribuzione_oraria,aliquota=a.aliquota,massimale_orario=a.massimale_orario,
        modalita=a.modalita,fonte=a.fonte)

def pratica_periodo(employee,contract,d1,d2):
    from calendar import monthrange
    from .models import AutorizzazioneCigLab
    rows=AutorizzazioneCigLab.query.filter_by(workspace_id=employee.workspace_id,employee_id=employee.id).filter(
        AutorizzazioneCigLab.mese>=d1.replace(day=1),AutorizzazioneCigLab.mese<=d2).all()
    if not rows:
        return None
    if len(rows)!=1 or d1.day!=1 or d2!=d1.replace(day=monthrange(d1.year,d1.month)[1]):
        raise ValueError("P3 richiede un cedolino mensile completo.")
    if contract.date_start>d1 or (contract.date_end and contract.date_end<d2):
        raise ValueError("P3 richiede un contratto attivo per l'intero mese.")
    return calcola_pratica(rows[0])
