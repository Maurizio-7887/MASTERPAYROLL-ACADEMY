from decimal import Decimal, ROUND_HALF_UP
from datetime import date
from .models import Payslip,month_bounds
from .riepiloghi import buste_del_mese,prima_nota
from .giornale_ratei_p8 import accantonamenti

def cent(v):
    n=Decimal(str(v))
    if not n.is_finite():
        raise ValueError('Importo non finito.')
    return n.quantize(Decimal('.01'),rounding=ROUND_HALF_UP)

def quadratura(righe):
    dare=sum((cent(r["dare"]) for r in righe),Decimal(0))
    avere=sum((cent(r["avere"]) for r in righe),Decimal(0))
    return dict(dare=dare,avere=avere,differenza=dare-avere,quadrato=dare==avere)

def controllo(ws,anno,mese):
    d1,d2=month_bounds(date(anno,mese,1))
    slips=buste_del_mese(ws,anno,mese)
    anomalie=[]
    dettagli=[]
    for s in slips:
        q=quadratura(prima_nota([s]))
        dettagli.append(dict(id=s.id,numero=s.number,**q))
        if not q["quadrato"]:
            anomalie.append("Cedolino %s: differenza %s"%(s.number,q["differenza"]))
    pendenti=Payslip.query.filter(Payslip.workspace_id==ws,Payslip.date_from<=d2,Payslip.date_to>=d1,Payslip.state.in_(("draft","verify"))).count()
    if pendenti:
        anomalie.append("%s cedolini non confermati."%pendenti)
    attraversano=Payslip.query.filter(Payslip.workspace_id==ws,Payslip.state=="done",Payslip.date_from<=d2,Payslip.date_to>=d1,((Payslip.date_from<d1)|(Payslip.date_to>d2))).count()
    if attraversano:
        anomalie.append("Cedolini a cavallo del periodo: verifica necessaria.")
    paghe=prima_nota(slips)
    ratei=accantonamenti(ws,d1,d2)
    totale=quadratura(paghe+ratei)
    if not totale["quadrato"]:
        anomalie.append("Prima nota complessiva non quadrata.")
    if not slips:
        anomalie.append("Nessun cedolino confermato.")
    return dict(anno=anno,mese=mese,cedolini=len(slips),dettagli=dettagli,paghe=quadratura(paghe),ratei=quadratura(ratei),totale=totale,anomalie=anomalie,idoneo=not anomalie)
