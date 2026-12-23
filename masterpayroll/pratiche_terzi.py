from decimal import Decimal
from calendar import monthrange
from .models import PraticaTerziLab,LimiteTerziLab,RataTerziLab,StornoRataTerziLab,db
from .trattenute_terzi import piano_trattenute

def residuo(p):
    rate=rate_attive(p.workspace_id,p.id)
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
        rate=rate_attive(slip.workspace_id,p.id)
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


def proteggi_rate(slip):
    if slip.id and (RataTerziLab.query.filter_by(workspace_id=slip.workspace_id,cedolino_id=slip.id).first() or StornoRataTerziLab.query.filter_by(workspace_id=slip.workspace_id,storno_id=slip.id).first()):
        raise ValueError("Cedolino con rate P4 registrate: rettifica controllata necessaria; operazione bloccata.")

def applica_cedolino(slip):
    from .models import PayslipLine
    if not slip.struct or slip.struct.code!="IT_ORD" or slip.credit_note:
        return
    netti=[l for l in slip.line_ids if l.code=="NET"]
    if not netti:
        return
    netto=sum(l.total for l in netti)
    p=piano(slip,max(0,netto))
    if not p["righe"]:
        return
    if len(netti)!=1:
        raise ValueError("P4 richiede una sola riga NET.")
    n=netti[0]
    for r in p["righe"]:
        if r["trattenuta"]:
            l=PayslipLine(employee_id=slip.employee_id,contract_id=n.contract_id,
                code="P4_"+r["tipo"].upper()+"_"+str(r["id"]),name="P4: "+r["creditore"],
                sequence=499,quantity=1,rate=100,amount=-float(r["trattenuta"]),appears_on_payslip=True)
            l.compute_total()
            slip.line_ids.append(l)
    n.amount=float(Decimal(str(netto))-p["totale"])
    n.quantity=1
    n.rate=100
    n.compute_total()

def conferma_cedolino(slip):
    if not slip.struct or slip.struct.code!="IT_ORD" or slip.credit_note:
        return
    trattenute=[l for l in slip.line_ids if l.code and l.code.startswith("P4_")]
    totale=-sum((Decimal(str(l.total)) for l in trattenute),Decimal(0))
    netto=Decimal(str(slip.get_salary_line_total("NET")))+totale-sum((Decimal(str(l.total)) for l in slip.line_ids if l.code and l.code.startswith("P6_")),Decimal(0))
    p=piano(slip,max(Decimal(0),netto))
    attese={"P4_"+r["tipo"].upper()+"_"+str(r["id"]):r["trattenuta"] for r in p["righe"] if r["trattenuta"]}
    effettive={l.code:-Decimal(str(l.total)) for l in trattenute}
    if len(effettive)!=len(trattenute) or attese!=effettive:
        raise ValueError("Dettaglio P4 modificato: ricalcolare il cedolino.")
    registra(slip,max(Decimal(0),netto),totale)


def rate_attive(workspace_id,pratica_id):
    annullate=db.session.query(StornoRataTerziLab.rata_id).filter_by(workspace_id=workspace_id)
    return RataTerziLab.query.filter_by(workspace_id=workspace_id,pratica_id=pratica_id).filter(~RataTerziLab.id.in_(annullate)).all()

def prepara_storno(slip):
    from .models import VersamentoTerziLab,Contabilizzazione
    rate=RataTerziLab.query.filter_by(workspace_id=slip.workspace_id,cedolino_id=slip.id).all()
    if not rate:
        return []
    if Contabilizzazione.query.filter_by(workspace_id=slip.workspace_id,anno=slip.date_to.year,mese=slip.date_to.month).first():
        raise ValueError("Prima nota già registrata: necessaria rettifica contabile manuale.")
    for r in rate:
        if StornoRataTerziLab.query.filter_by(workspace_id=slip.workspace_id,rata_id=r.id).first():
            raise ValueError("Rata già stornata.")
        if VersamentoTerziLab.query.filter_by(workspace_id=slip.workspace_id,rata_id=r.id).first():
            raise ValueError("Rata già versata: necessaria riconciliazione manuale.")
        if any(x.mese>r.mese for x in rate_attive(slip.workspace_id,r.pratica_id)):
            raise ValueError("Esistono rate successive: stornare prima le più recenti.")
    return rate

def registra_storno(slip,refund,rate):
    for r in rate:
        db.session.add(StornoRataTerziLab(workspace_id=slip.workspace_id,rata_id=r.id,storno_id=refund.id,motivo="Storno integrale del cedolino "+str(slip.number)))
    db.session.flush()
