from . import models as m
from datetime import date

NOMI=("Maternità e paternità","Permessi 104","Cassa integrazione","Trattenute terzi","UniLav","Assistenza 730","INAIL","Quattordicesima e arretrati")

def sintetizza(punti):
    if not punti:
        return dict(tentativi=0,ultimo=None,migliore=None,primo=None,stato="Non affrontato")
    return dict(tentativi=len(punti),ultimo=punti[-1],migliore=max(punti),primo=punti[0],stato="Completo" if punti[-1]==100 else "Da perfezionare")

def scheda(ws,anno):
    if not 2000<=anno<=2100:
        raise ValueError("Anno non valido.")
    labs=[]
    for i,nome in enumerate(NOMI,1):
        model=getattr(m,"TentativoP"+str(i))
        rows=model.query.filter_by(workspace_id=ws).order_by(model.id).all() if ws else []
        labs.append(dict(numero=i,nome=nome,**sintetizza([r.punti for r in rows])))
    mesi=m.ChiusuraMensileLab.query.filter(m.ChiusuraMensileLab.workspace_id==ws,m.ChiusuraMensileLab.mese>=date(anno,1,1),m.ChiusuraMensileLab.mese<=date(anno,12,31),m.ChiusuraMensileLab.riaperta_il.is_(None)).all() if ws else []
    annuale=m.ChiusuraAnnualeLab.query.filter_by(workspace_id=ws,anno=anno,riaperta_il=None).first() if ws else None
    apertura=m.AperturaEsercizioLab.query.filter_by(workspace_id=ws,anno=anno+1).first() if ws else None
    affrontati=sum(x["tentativi"]>0 for x in labs)
    return dict(anno=anno,labs=labs,affrontati=affrontati,completi=sum(x["ultimo"]==100 for x in labs),tentativi=sum(x["tentativi"] for x in labs),media=round(sum(x["ultimo"] for x in labs if x["ultimo"] is not None)/affrontati,2) if affrontati else None,mesi=sorted({x.mese.month for x in mesi}),annuale=bool(annuale),apertura=bool(apertura))
