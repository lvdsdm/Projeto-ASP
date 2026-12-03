"""Gerador sintético separado do preditor: curva interpolada + estado térmico próprio.

Só este gerador recebe o tipo de falha. O detector recebe previsão e observação.
"""
import numpy as np
import pandas as pd
from scipy.interpolate import PchipInterpolator
from caminhos import DADOS
from disjuntor_termico import passo_termico

class CurvasExperimentais:
    def __init__(self):
        dados=pd.read_csv(DADOS/'ensaios_actom.csv')
        self.curvas={};self.faixas={};self.interceptos={}
        for nome,tab in dados.groupby('condicao'):
            tab=tab.sort_values('corrente_A')
            inicial=float(tab.loc[tab.corrente_A==0,'temperatura_terminal_C'].iloc[0])
            self.curvas[nome]=PchipInterpolator(tab.corrente_A,tab.temperatura_terminal_C-inicial,extrapolate=False)
            self.faixas[nome]=(float(tab.corrente_A.min()),float(tab.corrente_A.max()))
            self.interceptos[nome]=inicial

    def elevacao(self,corrente_A,condicao='saudavel'):
        lo,hi=self.faixas[condicao]
        if corrente_A<lo-1e-8 or corrente_A>hi+1e-8:
            raise ValueError(f'{corrente_A:.1f} A fora da faixa digitalizada de {condicao}: {lo}–{hi} A. Extrapolação desativada.')
        return max(0.,float(self.curvas[condicao](np.clip(corrente_A,lo,hi))))

def simular_equipamento(entradas,tipo_falha,inicio_falha_h,tau_min,ruido_sigma_C,semente,fator_dissipacao=.6):
    if tipo_falha not in ('nenhuma','contato','dissipacao'):raise ValueError('Falha desconhecida.')
    if tau_min<=0 or ruido_sigma_C<0 or not 0<fator_dissipacao<=1:raise ValueError('Parâmetros sintéticos inválidos.')
    curvas=CurvasExperimentais()
    horas=entradas.hora.to_numpy();correntes=entradas.corrente_A.to_numpy();amb=entradas.temp_ambiente_C.to_numpy()
    verdade=(horas>=inicio_falha_h) if tipo_falha!='nenhuma' else np.zeros(len(horas),dtype=bool)
    real=np.empty(len(horas));real[0]=amb[0]+curvas.elevacao(correntes[0])
    for k in range(1,len(horas)):
        condicao='degradado' if tipo_falha=='contato' and verdade[k-1] else 'saudavel'
        elevacao=curvas.elevacao(correntes[k-1],condicao)
        tau=tau_min
        if tipo_falha=='dissipacao' and verdade[k-1]:
            elevacao/=fator_dissipacao;tau/=fator_dissipacao
        real[k]=passo_termico(real[k-1],amb[k-1]+elevacao,(horas[k]-horas[k-1])*60,tau)
    rng=np.random.default_rng(semente)
    observada=real+rng.normal(0,ruido_sigma_C,len(real))
    return pd.DataFrame({'temperatura_equipamento_simulado_C':real,'temperatura_observada_C':observada,
       'falha_injetada':verdade,'tipo_falha_injetada':np.where(verdade,tipo_falha,'nenhuma')})
