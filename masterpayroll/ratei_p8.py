from datetime import date
from calendar import monthrange
from decimal import Decimal
from .mensilita_aggiuntive import arrotonda
from .assistenza730 import denaro

def maturazione(contratti,inizio,fine,soglia,fonte):
    if inizio.day!=1 or fine.day!=monthrange(fine.year,fine.month)[1] or not 1<=soglia<=31 or not str(fonte).strip():
        raise ValueError("Periodo o criterio contrattuale non valido.")
    n=(fine.year-inizio.year)*12+fine.month-inizio.month+1
    if not 1<=n<=12:
        raise ValueError("Periodo di maturazione da uno a dodici mesi.")
    righe=[]
    for i in range(n):
        y,m=divmod(inizio.year*12+inizio.month-1+i,12)
        a=date(y,m+1,1)
        b=a.replace(day=monthrange(y,m+1)[1])
        segmenti=[]
        for c in contratti:
            if c["mensilita"]!=14:
                continue
            x=max(a,c["inizio"])
            z=min(b,c["fine"] or b)
            if x<=z:
                segmenti.append((x,z,denaro(c["base"])))
        segmenti.sort()
        if any(x[0]<=z[1] for z,x in zip(segmenti,segmenti[1:])):
            raise ValueError("Contratti sovrapposti: verifica necessaria.")
        giorni=sum((z-x).days+1 for x,z,_ in segmenti)
        if giorni>=soglia and len({v for _,_,v in segmenti})>1:
            raise ValueError("Cambio retribuzione nel mese: criterio CCNL da verificare.")
        rateo=arrotonda(segmenti[0][2]/12) if giorni>=soglia else Decimal(0)
        righe.append(dict(mese=a.isoformat(),giorni=giorni,rateo=rateo))
    return dict(righe=righe,maturato=sum((r["rateo"] for r in righe),Decimal(0)),fonte=fonte,avviso="Criterio didattico parametrico; assenze e regole CCNL da verificare.")

def da_contratti(ws,employee_id,inizio,fine,soglia,fonte):
    from .models import Contract,Employee
    if not Employee.query.filter_by(workspace_id=ws,id=employee_id).first():
        raise ValueError("Dipendente non disponibile.")
    contratti=Contract.query.filter_by(workspace_id=ws,employee_id=employee_id).filter(Contract.state.in_(("open","close"))).all()
    return maturazione([dict(inizio=c.date_start,fine=c.date_end,mensilita=c.mensilita,base=c.retribuzione_mensile) for c in contratti],inizio,fine,soglia,fonte)
