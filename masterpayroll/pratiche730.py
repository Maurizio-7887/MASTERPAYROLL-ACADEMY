import json
from datetime import date
from decimal import Decimal
from .models import Pratica730Lab,Conguaglio730Lab,Employee,db
from .assistenza730 import denaro,rate,piano_mese
from .payroll import blocca_workspace

def crea(ws,employee_id,anno,riferimento,primo_mese,mese_acconto,credito,debito,acconto,numero_rate,fonte):
    blocca_workspace(ws)
    if not Employee.query.filter_by(workspace_id=ws,id=employee_id).first():
        raise ValueError("Dipendente non disponibile.")
    if type(anno) is not int or not 2000<=anno<=2100 or any(not isinstance(d,date) or d.day!=1 or d.year!=anno for d in (primo_mese,mese_acconto)):
        raise ValueError("Indicare mesi validi dell'anno di assistenza.")
    if mese_acconto<primo_mese or primo_mese.month+numero_rate-1>12:
        raise ValueError("Scadenzario oltre l'anno o acconto antecedente.")
    credito,debito,acconto=map(denaro,(credito,debito,acconto))
    rate(debito,numero_rate)
    if not (credito or debito or acconto) or not riferimento.strip() or len(riferimento)>100 or not fonte.strip() or len(fonte)>500:
        raise ValueError("Dati 730-4 incompleti.")
    if Pratica730Lab.query.filter_by(workspace_id=ws,employee_id=employee_id,anno=anno).first():
        raise ValueError("Pratica annuale già presente.")
    p=Pratica730Lab(workspace_id=ws,employee_id=employee_id,anno=anno,riferimento=riferimento,primo_mese=primo_mese,mese_acconto=mese_acconto,credito=credito,debito=debito,acconto=acconto,numero_rate=numero_rate,fonte=fonte)
    db.session.add(p)
    db.session.flush()
    return p

def calcola(ws,ident,mese,capienza_netto,capienza_rimborso,interessi=0):
    blocca_workspace(ws)
    p=Pratica730Lab.query.filter_by(workspace_id=ws,id=ident).first()
    if not p or not isinstance(mese,date) or mese.day!=1 or mese.year!=p.anno or mese<p.primo_mese:
        raise ValueError("Pratica o mese non valido.")
    cn,cf,it=map(denaro,(capienza_netto,capienza_rimborso,interessi))
    rows=Conguaglio730Lab.query.filter_by(workspace_id=ws,pratica_id=p.id).order_by(Conguaglio730Lab.mese).all()
    for r in rows:
        if r.mese==mese:
            if (r.capienza_netto,r.capienza_rimborso,r.interessi)!=(cn,cf,it):
                raise ValueError("Conguaglio già registrato con parametri diversi.")
            return r
    indice=mese.month-p.primo_mese.month
    if indice!=len(rows):
        raise ValueError("Registrare tutti i mesi in ordine cronologico.")
    prev=json.loads(rows[-1].risultato) if rows else {}
    cr=prev.get("credito_residuo",p.credito)
    de=prev.get("debito_residuo",p.debito)
    ar=prev.get("arretrato",0)
    ac=prev.get("acconto_residuo",0)
    if mese==p.mese_acconto:
        ac=p.acconto
    piano=rate(p.debito,p.numero_rate)
    risultato=piano_mese(credito_residuo=cr,debito_residuo=de,rata=piano[indice] if indice<len(piano) else 0,arretrato=ar,secondo_acconto=ac,capienza_netto=cn,capienza_rimborso=cf,interessi=it+Decimal(str(prev.get("interessi_residui",0))))
    r=Conguaglio730Lab(workspace_id=ws,pratica_id=p.id,mese=mese,capienza_netto=cn,capienza_rimborso=cf,interessi=it,risultato=json.dumps(risultato,default=str))
    db.session.add(r)
    db.session.flush()
    return r
