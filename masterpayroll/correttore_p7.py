import json
from decimal import Decimal
from .assistenza730 import denaro
from .contabilita_p7 import prospetto

def valuta(p,risposte):
    d=json.loads(p.dati)
    r=json.loads(p.risultato)
    scenario=p.anno==2027 and p.pat=="LAB-001" and all(Decimal(str(d[k]))==v for k,v in dict(retribuzioni=200000,tasso=15,anticipo_precedente=2700,base_previsionale=210000,tasso_nuovo=15,accantonamenti=2900).items())
    confermata=p.stato=="confermata" and scenario
    cont=prospetto(p.workspace_id,p.id) if confermata else None
    esiti=[]
    for k,atteso,ok in [
        ("premio_effettivo",3000,confermata and Decimal(r["premio_effettivo"])==3000),
        ("regolazione",300,confermata and Decimal(r["regolazione"])==300),
        ("rata_anticipata",3150,confermata and Decimal(r["rata_anticipata"])==3150),
        ("saldo",3450,bool(cont and cont["pagato"]==3450 and cont["residuo"]==0 and cont["dare"]==cont["avere"]))]:
        risposta=str(risposte.get(k,""))[:80]
        try:
            corretto=denaro(risposta.replace(",","."))==atteso
        except ValueError:
            corretto=False
        esiti.append(dict(campo=k,risposta=risposta,atteso=str(atteso),effettivo="Registrato" if ok else "Non verificato",punti=25 if ok and corretto else 0))
    return dict(punti=sum(e["punti"] for e in esiti),esiti=esiti)
