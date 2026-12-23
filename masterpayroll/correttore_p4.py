from decimal import Decimal, InvalidOperation
from .models import RataTerziLab,PraticaTerziLab
from .contabilita_p4 import versato
from .pratiche_terzi import piano

def valuta(slip,risposte):
    if slip.state!="done" or slip.credit_note or not slip.struct or slip.struct.code!="IT_ORD":
        raise ValueError("Selezionare un cedolino ordinario confermato.")
    rate=RataTerziLab.query.filter_by(workspace_id=slip.workspace_id,cedolino_id=slip.id).all()
    if not rate:
        raise ValueError("Nessuna rata P4 registrata.")
    zero=Decimal(0)
    trattenuto=sum((r.importo for r in rate),zero)
    residuo=sum((r.residuo_finale for r in rate),zero)
    pagato=sum((versato(r) for r in rate),zero)
    effettive={l.code:-Decimal(str(l.total)) for l in slip.line_ids if l.code and l.code.startswith("P4_")}
    attese={}
    integrita=True
    for r in rate:
        p=PraticaTerziLab.query.filter_by(workspace_id=slip.workspace_id,id=r.pratica_id,employee_id=slip.employee_id).first()
        if not p or r.residuo_iniziale-r.importo!=r.residuo_finale:
            integrita=False
        elif r.importo:
            attese["P4_"+p.tipo.upper()+"_"+str(p.id)]=r.importo
    criteri=[("trattenute",trattenuto,integrita and effettive==attese and trattenuto>0),
        ("residuo",residuo,integrita),
        ("debito_creditori",trattenuto-pagato,zero<pagato<=trattenuto),
        ("totale_giornale",trattenuto+pagato,integrita and effettive==attese and zero<pagato<=trattenuto)]
    esiti=[]
    for k,v,ok in criteri:
        risposta=str(risposte.get(k,"")).strip().replace(",",".")
        try:
            n=Decimal(risposta)
            corretto=ok and n.is_finite() and n==v
        except InvalidOperation:
            corretto=False
        esiti.append(dict(indicatore=k,atteso=str(v),risposta=risposta,punti=25 if corretto else 0,
            nota="" if ok else "Operazione gestionale mancante o incoerente."))
    return dict(punti=sum(e["punti"] for e in esiti),esiti=esiti)
