"""Raccordo didattico: nessuna trasmissione o quietanza reale."""
from decimal import Decimal
from .models import ContributionRegister
from .riepiloghi import buste_del_mese,prima_nota
from .controllo_mensile import cent
from .blueprints.f24 import _movimenti_registri

def confronta(nome,atteso,documento):
    a,b=cent(atteso),cent(documento)
    return dict(nome=nome,atteso=a,documento=b,differenza=a-b,quadrato=a==b)

def mensile(ws,anno,mese):
    slips=buste_del_mese(ws,anno,mese)
    regs={r.id:r for r in ContributionRegister.query.filter_by(workspace_id=ws)}
    mov=_movimenti_registri(slips,regs)
    def reg(sezione,tipo):
        return sum((cent(v) for i,v in mov.items() if regs[i].f24_sezione==sezione and regs[i].f24_tipo==tipo),Decimal(0))
    def voce(*codici):
        return sum((cent(l.total)*(-1 if s.credit_note else 1) for s in slips for l in s.line_ids if l.code in codici),Decimal(0))
    pn={r["chiave"]:cent(r["avere"])-cent(r["dare"]) for r in prima_nota(slips)}
    dip=-voce("INPS_DIP","INPS_AGG")
    azienda=voce("INPS_DITTA")
    anticipi=voce("MAL_INPS","CONG_INPS","P1_INPS","P2_INPS","P3_INPS")
    righe=[
        confronta("INPS debiti: prima nota / F24",pn.get("debito_inps",0),reg("inps","debito")),
        confronta("INPS crediti: prima nota / F24",-pn.get("inps_ind",0),reg("inps","credito")),
        confronta("UniEmens didattico / F24 INPS netto",dip+azienda-anticipi,reg("inps","debito")-reg("inps","credito")),
        confronta("Erario: ritenute prima nota / F24",pn.get("debito_erario",0),reg("erario","debito")),
        confronta("Erario: crediti prima nota / F24",-pn.get("crediti_erario",0),reg("erario","credito")),
    ]
    extra=[l.code for s in slips for l in s.line_ids if l.code and l.code.startswith(("P6_","P8_"))]
    return dict(anno=anno,mese=mese,righe=righe,cedolini=len(slips),imponibile=voce("IMP_PREV"),dip=dip,azienda=azienda,anticipi=anticipi,extra_da_validare=sorted(set(extra)),idoneo=bool(slips) and all(r["quadrato"] for r in righe) and not extra,avviso="SIMULAZIONE DIDATTICA - NON INVIARE. Differenze da analizzare; codici e tracciati ufficiali non certificati.")
