from decimal import Decimal
from calendar import monthrange
from .models import PraticaTerziLab,LimiteTerziLab,RataTerziLab,db
from .trattenute_terzi import piano_trattenute

def residuo(p):
    rate=RataTerziLab.query.filter_by(workspace_id=p.workspace_id,pratica_id=p.id).all()
    return p.debito-sum((r.importo for r in rate),Decimal(0))

def piano(slip,netto):
    if not slip.struct or slip.struct.code!="IT_ORD" or slip.credit_note:
        return piano_trattenute(netto,[],0)
    mese=slip.date_from.replace(day=1)
    pratiche=PraticaTerziLab.query.filter_by(workspace_id=slip.workspace_id,employee_id=slip.employee_id).filter(PraticaTerziLab.decorrenza<=slip.date_to).all()
    if not pratiche:
        return piano_trattenute(netto,[],0)
    dati=[]
    for p in pratiche:
        rate=RataTerziLab.query.filter_by(workspace_id=slip.workspace_id,pratica_id=p.id).all()
        if any(r.mese>=mese and r.cedolino_id!=slip.id for r in rate):
            raise ValueError("Rate successive o concorrenti: elaborare in ordine cronologico.")
        saldo=p.debito-sum((r.importo for r in rate if r.cedolino_id!=slip.id),Decimal(0))
        if saldo>0:
            dati.append(dict(id=p.id,tipo=p.tipo,creditore=p.creditore,residuo=saldo,rata=p.rata,limite_pct=p.limite_pct,priorita=p.priorita,fonte=p.fonte))
    if not dati:
        return piano_trattenute(netto,[],0)
    if slip.date_from!=mese or slip.date_to!=mese.replace(day=monthrange(mese.year,mese.month)[1]):
        raise ValueError("P4 richiede un cedolino mensile completo.")
    limite=LimiteTerziLab.query.filter_by(workspace_id=slip.workspace_id,employee_id=slip.employee_id,mese=mese).first()
    if not limite or not limite.fonte.strip():
        raise ValueError("Limite complessivo mensile P4 mancante.")
    return piano_trattenute(netto,dati,limite.percentuale)

def registra(slip,netto,atteso):
    """Chiamare sotto lock workspace, nella transazione di conferma."""
    p=piano(slip,netto)
    if p["totale"]!=Decimal(str(atteso)).quantize(Decimal(".01")):
        raise ValueError("Trattenute P4 cambiate: ricalcolare.")
    for r in p["righe"]:
        esistente=RataTerziLab.query.filter_by(workspace_id=slip.workspace_id,pratica_id=r["id"],cedolino_id=slip.id).first()
        if esistente:
            if esistente.importo!=r["trattenuta"] or esistente.residuo_finale!=r["residuo_finale"]:
                raise ValueError("Rata già registrata con valori differenti.")
            continue
        db.session.add(RataTerziLab(workspace_id=slip.workspace_id,pratica_id=r["id"],cedolino_id=slip.id,
            mese=slip.date_from.replace(day=1),importo=r["trattenuta"],residuo_iniziale=r["residuo_iniziale"],
            residuo_finale=r["residuo_finale"],creditore=r["creditore"]))
    db.session.flush()
    return p
