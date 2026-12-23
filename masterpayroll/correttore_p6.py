import json
from decimal import Decimal
from .models import Conguaglio730Lab,Payslip
from .assistenza730 import denaro
from .cedolino730 import voci_cedolino

def valuta(p,risposte):
    rows=Conguaglio730Lab.query.filter_by(workspace_id=p.workspace_id,pratica_id=p.id).order_by(Conguaglio730Lab.mese).all()
    esiti=[]
    scenario=(p.debito==900 and p.credito==0 and p.acconto==0 and p.numero_rate==3 and p.primo_mese.isoformat()=="2027-07-01")
    validi=[]
    for i,atteso in enumerate((180,400,320)):
        r=rows[i] if len(rows)>i else None
        ok=False
        if r and scenario and r.mese.month==7+i:
            d=json.loads(r.risultato)
            att={v["codice"]:v["importo"] for v in voci_cedolino(d) if v["importo"]}
            slips=Payslip.query.filter_by(workspace_id=p.workspace_id,employee_id=p.employee_id,date_from=r.mese,state="done",credit_note=False).all()
            ok=Decimal(d["trattenuta"])==atteso and any(s.struct and s.struct.code=="IT_ORD" and {l.code:Decimal(str(l.total)) for l in s.line_ids if l.code.startswith("P6_")}==att for s in slips)
        validi.append(ok)
        campo=("luglio","agosto","settembre")[i]
        esiti.append(_esito(campo,risposte,atteso,ok))
    residuo=bool(len(rows)>=3 and all(validi) and Decimal(json.loads(rows[2].risultato)["debito_residuo"])==0)
    esiti.append(_esito("residuo",risposte,0,residuo))
    return dict(punti=sum(e["punti"] for e in esiti),esiti=esiti)

def _esito(campo,risposte,atteso,ok):
    risposta=str(risposte.get(campo,""))[:80]
    try:
        corretto=denaro(risposta.replace(",","."))==atteso
    except ValueError:
        corretto=False
    return dict(campo=campo,risposta=risposta,atteso=str(atteso),effettivo="Registrato" if ok else "Non verificato",punti=25 if ok and corretto else 0)
