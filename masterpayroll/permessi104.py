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


def pratiche104_periodo(employee,contract,d1,d2):
    from .models import Leave, Autorizzazione104Lab
    from datetime import timedelta
    from calendar import monthrange
    if contract.workspace_id!=employee.workspace_id or contract.employee_id!=employee.id or d2<d1:
        raise ValueError("Contratto o periodo incompatibile.")
    eventi=Leave.query.filter_by(workspace_id=employee.workspace_id,employee_id=employee.id,state="validate").filter(
        Leave.date_from<=d2,Leave.date_to>=d1).all()
    risultati=[]
    mese=d1.replace(day=1)
    while mese<=d2:
        ultimo=mese.replace(day=monthrange(mese.year,mese.month)[1])
        mensili=Leave.query.filter_by(workspace_id=employee.workspace_id,employee_id=employee.id,state="validate").filter(
            Leave.date_from<=ultimo,Leave.date_to>=mese).all()
        permessi=[x for x in mensili if x.holiday_status and x.holiday_status.code=="L104"]
        if permessi:
            if d1>mese or d2<ultimo:
                raise ValueError("P2 richiede un cedolino mensile completo.")
            a=Autorizzazione104Lab.query.filter_by(workspace_id=employee.workspace_id,employee_id=employee.id,mese=mese).first()
            if a is None:
                raise ValueError("Fascicolo autorizzativo P2 mancante.")
            fruito=Decimal(0)
            for lv in sorted(permessi,key=lambda x:(x.date_from,x.id)):
                if lv.date_from<mese or lv.date_to>ultimo or lv.date_from<contract.date_start or (contract.date_end and lv.date_to>contract.date_end):
                    raise ValueError("Suddividere le assenze per mese e periodo contrattuale.")
                if any(x.id!=lv.id and x.date_from<=lv.date_to and x.date_to>=lv.date_from for x in mensili):
                    raise ValueError("Assenze sovrapposte: verificare P2.")
                if a.modalita=="ore":
                    if not lv.request_unit_hours or lv.date_from!=lv.date_to or lv.hour_from is None or lv.hour_to is None:
                        raise ValueError("Permesso orario da registrare su una singola giornata.")
                    richiesto=numero(lv.hour_to)-numero(lv.hour_from)
                    if richiesto>a.ore_giornata:
                        raise ValueError("Ore superiori alla giornata autorizzata.")
                else:
                    if lv.request_unit_hours:
                        raise ValueError("Modalità diversa dal fascicolo.")
                    richiesto=Decimal((lv.date_to-lv.date_from).days+1)
                r=calcola_permesso(modalita=a.modalita,richiesto=richiesto,fruito=fruito,limite=a.limite,
                    ore_giornata=a.ore_giornata,retribuzione_oraria=a.retribuzione_oraria,aliquota=a.aliquota,
                    anticipato=a.anticipato,fonte=a.fonte)
                fruito+=richiesto
                risultati.append(dict(r,leave_id=lv.id,mese=mese.isoformat()))
        mese=ultimo+timedelta(days=1)
    return risultati
