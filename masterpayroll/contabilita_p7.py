import json
from datetime import date
from decimal import Decimal
from .assistenza730 import denaro
from .models import AutoliquidazioneInailLab,PagamentoInailLab,db
from .payroll import blocca_workspace

def giornale(r):
    righe=[]
    def movimento(a,dare,avere):
        a=Decimal(str(a))
        if a<0:
            a,dare,avere=-a,avere,dare
        if a:
            righe.extend([dict(conto=dare,dare=a,avere=Decimal(0)),dict(conto=avere,dare=Decimal(0),avere=a)])
    movimento(r["scostamento_accantonamenti"],"Oneri INAIL","Debiti INAIL")
    movimento(r["rata_anticipata"],"Acconti INAIL","Debiti INAIL")
    return righe

def prospetto(ws,ident):
    p=AutoliquidazioneInailLab.query.filter_by(workspace_id=ws,id=ident,stato="confermata").first()
    if not p:
        raise ValueError("Autoliquidazione confermata non disponibile.")
    r=json.loads(p.risultato)
    pagamenti=PagamentoInailLab.query.filter_by(workspace_id=ws,autoliquidazione_id=p.id).order_by(PagamentoInailLab.id).all()
    pagato=sum((x.importo for x in pagamenti),Decimal(0))
    debito=Decimal(r["debito"])
    righe=giornale(r)
    for x in pagamenti:
        righe.extend([dict(conto="Debiti INAIL",dare=x.importo,avere=Decimal(0)),dict(conto="Banca simulata",dare=Decimal(0),avere=x.importo)])
    return dict(pratica=p,risultato=r,pagamenti=pagamenti,pagato=pagato,residuo=debito-pagato,credito=Decimal(r["credito"]),righe=righe,
        dare=sum((x["dare"] for x in righe),Decimal(0)),avere=sum((x["avere"] for x in righe),Decimal(0)),avviso="SIMULAZIONE DIDATTICA - NON INVIARE. Scritture incrementali: presuppongono anticipo precedente già contabilizzato. Codici F24 DA VERIFICARE.")

def versa(ws,ident,riferimento,data,importo):
    blocca_workspace(ws)
    p=prospetto(ws,ident)
    importo=denaro(importo)
    riferimento=riferimento.strip()
    if not riferimento or len(riferimento)>100 or not isinstance(data,date) or data.year<=p["pratica"].anno or importo<=0:
        raise ValueError("Dati versamento non validi.")
    for x in p["pagamenti"]:
        if x.riferimento==riferimento:
            if x.data==data and x.importo==importo:
                return x
            raise ValueError("Riferimento già utilizzato.")
    if importo>p["residuo"]:
        raise ValueError("Versamento superiore al debito residuo.")
    x=PagamentoInailLab(workspace_id=ws,autoliquidazione_id=ident,riferimento=riferimento,data=data,importo=importo)
    db.session.add(x)
    db.session.flush()
    return x
