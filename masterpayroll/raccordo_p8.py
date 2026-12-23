from decimal import Decimal
import json
from .models import LiquidazioneP8Lab
from .controllo_mensile import cent

def ripartisci(lordo,contributi,imposta,regime):
    l,c,i=map(cent,(lordo,contributi,imposta))
    if regime not in ("ordinario","separato") or min(l,c,i)<0 or c+i>l:
        raise ValueError("Dati P8 non coerenti.")
    return dict(imponibile_previdenziale=l,contributi_dipendente=c,
        imponibile_ordinario=l-c if regime=="ordinario" else Decimal(0),
        imponibile_separato=l-c if regime=="separato" else Decimal(0),
        ritenute_ordinarie=i if regime=="ordinario" else Decimal(0),
        ritenute_separate=i if regime=="separato" else Decimal(0),netto=l-c-i)

def raccordo(slips):
    righe=[]
    anomalie=[]
    for s in slips:
        if s.state!="done":
            continue
        gruppi={}
        for ln in s.line_ids:
            if ln.code and ln.code.startswith("P8_"):
                _,tipo,ident=ln.code.split("_")
                g=gruppi.setdefault(int(ident),{})
                if tipo in g:
                    raise ValueError("Voce P8 duplicata.")
                g[tipo]=cent(ln.total)
        for ident,g in gruppi.items():
            legame=LiquidazioneP8Lab.query.filter_by(workspace_id=s.workspace_id,competenza_id=ident).first()
            if not legame or s.id!=(legame.storno_id if s.credit_note else legame.cedolino_id):
                anomalie.append("Cedolino %s: collegamento P8 mancante."%s.id)
                continue
            p=json.loads(legame.snapshot)
            l,c,i=g.get("LORDO",0),-g.get("CONTRIBUTI",0),-g.get("IMPOSTA",0)
            if (l,c,i)!=tuple(cent(p[k]) for k in ("lordo","contributi","imposta")):
                anomalie.append("Cedolino %s: importi P8 difformi."%s.id)
                continue
            azienda=cent(p.get("azienda",{}).get("contributi_ditta",0))
            if g.get("DITTA",0)!=azienda:
                anomalie.append("Cedolino %s: contributi aziendali difformi."%s.id)
                continue
            v=ripartisci(l,c,i,p["regime"])
            v["contributi_ditta"]=azienda
            v["costo_incrementale"]=l+azienda
            sg=-1 if s.credit_note else 1
            righe.append(dict(cedolino=s.id,employee_id=s.employee_id,pratica=ident,regime=p["regime"],**{k:sg*x for k,x in v.items()}))
    campi=dict(ripartisci(0,0,0,"ordinario"),contributi_ditta=0,costo_incrementale=0)
    return dict(righe=righe,totali={k:sum((r[k] for r in righe),Decimal(0)) for k in campi},anomalie=anomalie,
        avviso="SIMULAZIONE DIDATTICA - NON INVIARE. Imponibile previdenziale lordo assunto nel caso didattico; contributi azienda, massimali, competenza contributiva e codici ufficiali DA VERIFICARE.")
