"""Métricas usam a verdade do simulador somente depois da execução do detector."""
import numpy as np
import pandas as pd

def metricas_cenario(tab,inicio_falha_h=None):
    tab=tab.sort_values('hora')
    verdade=tab.falha_injetada.to_numpy(dtype=bool)
    alerta=tab.alerta_degradacao.to_numpy(dtype=bool)
    saudavel=~verdade
    com_falha=bool(verdade.any())
    detectados=tab.loc[verdade & alerta,'hora']
    primeiro=float(detectados.iloc[0]) if len(detectados) else None
    inicio=float(tab.loc[verdade,'hora'].iloc[0]) if com_falha else None
    limite=tab.loc[tab.alarme_temperatura_referencia,'hora']
    limite_apos=tab.loc[verdade & tab.alarme_temperatura_referencia,'hora']
    return dict(cenario=str(tab.cenario.iloc[0]),origem=str(tab.origem.iloc[0]),n_amostras=int(len(tab)),
       falha_presente=com_falha,detectou_falha=bool(primeiro is not None) if com_falha else None,
       inicio_falha_h=inicio,primeiro_alarme_h=primeiro,
       atraso_deteccao_min=float((primeiro-inicio)*60) if primeiro is not None else None,
       n_amostras_saudaveis=int(saudavel.sum()),falsos_alarmes_amostras=int((saudavel & alerta).sum()),
       taxa_falsos_alarmes_pct=float(100*(saudavel & alerta).sum()/saudavel.sum()) if saudavel.any() else None,
       cobertura_amostras_falha_pct=float(100*(verdade & alerta).sum()/verdade.sum()) if com_falha else None,
       corrente_max_A=float(tab.corrente_A.max()),carregamento_max_pct=float(tab.carregamento_pct.max()),
       temperatura_observada_max_C=float(tab.temperatura_observada_C.max()),
       residuo_max_C=float(tab.residuo_C.max()),n_alarmes_limite=int(tab.alarme_temperatura_referencia.sum()),
       primeiro_alarme_limite_h=float(limite.iloc[0]) if len(limite) else None,
       detectou_antes_do_limite=bool(primeiro<float(limite_apos.iloc[0])) if primeiro is not None and len(limite_apos) else None,
       falha_detectada_sem_exceder_limite=bool(primeiro is not None and not len(limite_apos)) if com_falha else None,
       n_amostras_sobrecorrente=int(tab.sobrecorrente.sum()),
       n_amostras_tensao_fora_faixa_estudo=int(tab.tensao_fora_faixa_estudo.fillna(False).sum()),
       v_min_pu=float(tab.v_min_pu.min()) if tab.v_min_pu.notna().any() else None)

def agregar_sensibilidade(tab):
    linhas=[]
    for chave,grupo in tab.groupby(['cenario','limiar_C','tau_equipamento_min']):
        falha=grupo.falha_presente.astype(bool)
        delays=grupo.loc[falha,'atraso_deteccao_min'].dropna()
        linhas.append(dict(cenario=chave[0],limiar_C=float(chave[1]),tau_equipamento_min=float(chave[2]),n_execucoes=int(len(grupo)),
          taxa_deteccao_eventos_pct=float(grupo.loc[falha,'detectou_falha'].astype(float).mean()*100) if falha.any() else None,
          falsos_alarmes_medio_pct=float(grupo.taxa_falsos_alarmes_pct.mean()),
          atraso_medio_min=float(delays.mean()) if len(delays) else None,
          atraso_max_min=float(delays.max()) if len(delays) else None))
    return pd.DataFrame(linhas)
