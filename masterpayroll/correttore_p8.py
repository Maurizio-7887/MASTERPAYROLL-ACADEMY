from decimal import Decimal
from .assistenza730 import denaro
from .models import CompetenzaP8Lab
from .integrazione_p8 import voci
from .riepiloghi import prima_nota

def valuta(s,risposte):
    att=voci(s)
    eff={l.code:Decimal(str(l.total)) for l in s.line_ids if l.code and l.code.startswith("P8_")}
    p=CompetenzaP8Lab.query.filter_by(workspace_id=s.workspace_id,employee_id=s.employee_id,mese_pagamento=s.date_from,stato="confermata").all()
    q=[x for x in p if x.tipo=="quattordicesima" and x.riferimento=="Q14-LAB"]
    a=[x for x in p if x.tipo=="arretrati" and x.riferimento=="ARR-LAB"]
    ok=s.state=="done" and not s.credit_note and s.date_from.isoformat()=="2027-07-01" and len(q)==len(a)==1 and len(p)==2 and att==eff
    def netto(rows):
        return sum((v for k,v in eff.items() if not k.startswith("P8_DITTA_") and any(k.endswith("_"+str(x.id)) for x in rows)),Decimal(0))
    lordo=sum((v for k,v in eff.items() if k.startswith("P8_LORDO_")),Decimal(0))
    giornale=prima_nota([s])
    quadrato=round(sum(r["dare"]-r["avere"] for r in giornale),2)==0
    esiti=[]
    for k,val,atteso,evidenza in [("lordo",lordo,2500,ok),("netto_q14",netto(q),Decimal("1039.50"),ok),("netto_arretrati",netto(a),693,ok),("netto_totale",sum(v for k,v in eff.items() if not k.startswith("P8_DITTA_")),Decimal("1732.50"),ok and quadrato)]:
        risposta=str(risposte.get(k,""))[:80]
        try:
            corretto=denaro(risposta.replace(",","."))==atteso
        except ValueError:
            corretto=False
        esiti.append(dict(campo=k,risposta=risposta,atteso=str(atteso),effettivo=str(val),punti=25 if corretto and evidenza and val==atteso else 0))
    return dict(punti=sum(e["punti"] for e in esiti),esiti=esiti)
