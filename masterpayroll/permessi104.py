"""P2: simulazione su autorizzazione mensile, non accertamento del diritto."""
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation

def numero(v):
    try:
        n=Decimal(str(v))
    except (InvalidOperation, ValueError):
        raise ValueError("Valore numerico non valido.")
    if not n.is_finite() or n<0:
        raise ValueError("Valore negativo o non finito.")
    return n

def euro(v):
    return v.quantize(Decimal(".01"),rounding=ROUND_HALF_UP)

def calcola_permesso(*, modalita, richiesto, fruito, limite, ore_giornata,
                    retribuzione_oraria, aliquota, anticipato, fonte):
    if modalita not in ("giorni","ore"):
        raise ValueError("Modalità non valida.")
    if type(anticipato) is not bool or not isinstance(fonte,str) or not fonte.strip():
        raise ValueError("Indicare modalità di pagamento e fonte del fascicolo.")
    richiesto,fruito,limite,ore_giornata,retribuzione_oraria,aliquota=map(numero,
        (richiesto,fruito,limite,ore_giornata,retribuzione_oraria,aliquota))
    if richiesto<=0 or limite<=0 or ore_giornata<=0 or retribuzione_oraria<=0 or not 0<aliquota<=100:
        raise ValueError("Parametri non validi.")
    if modalita=="giorni" and any(n!=n.to_integral_value() for n in (richiesto,fruito,limite)):
        raise ValueError("Utilizzare giornate intere.")
    if fruito+richiesto>limite:
        raise ValueError("Plafond mensile superato.")
    ore=richiesto*ore_giornata if modalita=="giorni" else richiesto
    riduzione=euro(ore*retribuzione_oraria)
    indennita=euro(riduzione*aliquota/100)
    zero=Decimal("0.00")
    return dict(modalita=modalita,ore=ore,residuo=limite-fruito-richiesto,
        riduzione=riduzione,indennita=indennita,anticipo_inps=indennita if anticipato else zero,
        pagamento_diretto=zero if anticipato else indennita,
        credito_inps=indennita if anticipato else zero,fonte=fonte,
        avviso="SIMULAZIONE DIDATTICA - NON INVIARE")

def prospetto_contabile(r):
    rid,anticipo=r["riduzione"],r["anticipo_inps"]
    if r["credito_inps"]!=anticipo or anticipo+r["pagamento_diretto"]!=r["indennita"]:
        raise ValueError("Indennità non riconciliata.")
    return dict(righe=[
        dict(conto="Dipendenti c/retribuzioni",dare=rid,avere=Decimal(0)),
        dict(conto="Salari e stipendi",dare=Decimal(0),avere=rid),
        dict(conto="INPS c/anticipazioni",dare=anticipo,avere=Decimal(0)),
        dict(conto="Dipendenti c/retribuzioni",dare=Decimal(0),avere=anticipo)],
        dare=rid+anticipo,avere=rid+anticipo)
