"""Simulazione didattica: limiti e priorità da fascicolo validato, non parere legale."""
from decimal import Decimal, ROUND_DOWN
from .permessi104 import numero,euro

def piano_trattenute(netto, pratiche, limite_complessivo):
    netto=euro(numero(netto))
    limite=numero(limite_complessivo)
    if limite>100:
        raise ValueError("Limite complessivo non valido.")
    cap=(netto*limite/100).quantize(Decimal(".01"),rounding=ROUND_DOWN)
    righe=[]
    ids=set()
    for p in pratiche:
        if p["id"] in ids or p["tipo"] not in ("cessione","delega","pignoramento"):
            raise ValueError("Pratica duplicata o tipo non valido.")
        ids.add(p["id"])
        if type(p["priorita"]) is not int or p["priorita"]<1 or not str(p.get("fonte","")).strip():
            raise ValueError("Priorità e fonte obbligatorie.")
    for p in sorted(pratiche,key=lambda x:(x["priorita"],x["id"])):
        residuo,rata=map(lambda v:euro(numero(v)),(p["residuo"],p["rata"]))
        pct=numero(p["limite_pct"])
        if pct>100 or rata<=0:
            raise ValueError("Rata o limite individuale non valido.")
        massimo=(netto*pct/100).quantize(Decimal(".01"),rounding=ROUND_DOWN)
        importo=min(residuo,rata,massimo,cap)
        cap-=importo
        righe.append(dict(id=p["id"],tipo=p["tipo"],creditore=p["creditore"],residuo_iniziale=residuo,
            trattenuta=importo,residuo_finale=residuo-importo,estinto=residuo==importo,
            rata_non_trattenuta=min(rata,residuo)-importo))
    totale=sum((r["trattenuta"] for r in righe),Decimal("0.00"))
    return dict(righe=righe,totale=totale,netto_finale=netto-totale,
        avviso="SIMULAZIONE DIDATTICA - NON INVIARE")

def contabilita(piano):
    righe=[]
    for r in piano["righe"]:
        if r["trattenuta"]:
            righe.extend([dict(conto="Dipendenti c/retribuzioni",dare=r["trattenuta"],avere=Decimal(0)),
                dict(conto="Debiti verso terzi",creditore=r["creditore"],dare=Decimal(0),avere=r["trattenuta"])])
    return dict(righe=righe,dare=sum((r["dare"] for r in righe),Decimal(0)),
        avere=sum((r["avere"] for r in righe),Decimal(0)))
