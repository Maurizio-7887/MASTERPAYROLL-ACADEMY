from decimal import Decimal,InvalidOperation
from .permessi104 import pratiche104_periodo

def valuta(slip,risposte):
    if slip.state!="done" or slip.credit_note or not slip.struct or slip.struct.code!="IT_ORD" or not slip.contract:
        raise ValueError("Selezionare un cedolino ordinario confermato.")
    p=pratiche104_periodo(slip.employee,slip.contract,slip.date_from,slip.date_to)
    if not p:
        raise ValueError("Nessuna pratica P2.")
    esiti=[]
    for campo,atteso,effettivo in [
        ("residuo",p[-1]["residuo"],p[-1]["residuo"]),
        ("riduzione",sum(x["riduzione"] for x in p),-Decimal(str(slip.get_salary_line_total("P2_RID")))),
        ("anticipo",sum(x["anticipo_inps"] for x in p),Decimal(str(slip.get_salary_line_total("P2_INPS")))),
        ("recupero",sum(x["credito_inps"] for x in p),Decimal(str(slip.get_salary_line_total("P2_INPS"))))]:
        risposta=str(risposte.get(campo,""))[:40]
        try:
            n=Decimal(risposta.replace(",","."))
            ok=n.is_finite() and n==atteso and abs(effettivo-atteso)<=Decimal(".01")
        except InvalidOperation:
            ok=False
        esiti.append(dict(campo=campo,atteso=str(atteso),effettivo=str(effettivo),risposta=risposta,punti=25 if ok else 0))
    return dict(punti=sum(x["punti"] for x in esiti),esiti=esiti)
