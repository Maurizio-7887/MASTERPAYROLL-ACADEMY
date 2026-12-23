from decimal import Decimal
from .models import RataTerziLab,VersamentoTerziLab,StornoRataTerziLab,db
from .permessi104 import numero,euro

def versato(r):
    return sum((v.importo for v in VersamentoTerziLab.query.filter_by(workspace_id=r.workspace_id,rata_id=r.id).all()),Decimal(0))

def registra(workspace_id,rata_id,data,riferimento,importo):
    from .payroll import blocca_workspace
    blocca_workspace(workspace_id)
    r=RataTerziLab.query.filter_by(workspace_id=workspace_id,id=rata_id).first()
    if not r:
        raise ValueError("Rata non disponibile.")
    if StornoRataTerziLab.query.filter_by(workspace_id=workspace_id,rata_id=r.id).first():
        raise ValueError("Rata stornata: versamento non consentito.")
    importo=euro(numero(importo))
    riferimento=str(riferimento or "").strip()
    if not data or data<r.mese or not riferimento or len(riferimento)>100 or importo<=0:
        raise ValueError("Dati versamento non validi.")
    v=VersamentoTerziLab.query.filter_by(workspace_id=workspace_id,rata_id=r.id,riferimento=riferimento).first()
    if v:
        if v.importo!=importo or v.data!=data:
            raise ValueError("Riferimento già utilizzato con dati differenti.")
        return v
    if importo>r.importo-versato(r):
        raise ValueError("Versamento superiore al debito verso il creditore.")
    v=VersamentoTerziLab(workspace_id=workspace_id,rata_id=r.id,data=data,riferimento=riferimento,importo=importo)
    db.session.add(v)
    db.session.flush()
    return v

def riconcilia(workspace_id):
    righe=[]
    giornale=[]
    zero=Decimal(0)
    for r in RataTerziLab.query.filter_by(workspace_id=workspace_id).order_by(RataTerziLab.mese,RataTerziLab.id).all():
        if StornoRataTerziLab.query.filter_by(workspace_id=workspace_id,rata_id=r.id).first():
            continue
        pagato=versato(r)
        righe.append(dict(rata_id=r.id,creditore=r.creditore,mese=r.mese,trattenuto=r.importo,versato=pagato,debito=r.importo-pagato))
        if r.importo:
            giornale.extend([dict(data=r.mese,conto="Dipendenti c/retribuzioni",dare=r.importo,avere=zero),
                dict(data=r.mese,conto="Debiti verso terzi: "+r.creditore,dare=zero,avere=r.importo)])
        for v in VersamentoTerziLab.query.filter_by(workspace_id=workspace_id,rata_id=r.id).all():
            giornale.extend([dict(data=v.data,conto="Debiti verso terzi: "+r.creditore,dare=v.importo,avere=zero),
                dict(data=v.data,conto="Banca c/c",dare=zero,avere=v.importo)])
    return dict(righe=righe,giornale=sorted(giornale,key=lambda x:x["data"]),dare=sum((x["dare"] for x in giornale),zero),avere=sum((x["avere"] for x in giornale),zero),debito=sum((x["debito"] for x in righe),zero))
