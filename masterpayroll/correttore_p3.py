from decimal import Decimal,InvalidOperation
from .cassa_integrazione import pratica_periodo,euro
from .adempimenti_p3 import riga

def valuta(s,risposte):
    if s.state!="done" or s.credit_note or not s.struct or s.struct.code!="IT_ORD" or not s.contract or (s.refunded and s.refunded.state!="cancel"):
        raise ValueError("Selezionare un cedolino ordinario confermato non stornato.")
    p=pratica_periodo(s.employee,s.contract,s.date_from,s.date_to)
    r=riga(s)
    if not p or not r:
        raise ValueError("Nessuna pratica P3 con importi nel cedolino.")
    esiti=[]
    for campo,atteso,effettivo in [
        ("riduzione",p["retribuzione_persa"],r["riduzione"]),
        ("trattamento",p["trattamento"],r["anticipo"]+r["diretto"]),
        ("anticipo",p["anticipo"],r["anticipo"]),
        ("recupero",p["recupero"],r["recupero"])]:
        risposta=str(risposte.get(campo,""))[:40]
        try:
            n=Decimal(risposta.replace(",","."))
            ok=n.is_finite() and n==atteso and effettivo==atteso
        except InvalidOperation:
            ok=False
        esiti.append(dict(campo=campo,atteso=str(atteso),effettivo=str(effettivo),risposta=risposta,punti=25 if ok else 0))
    return dict(punti=sum(x["punti"] for x in esiti),esiti=esiti)
