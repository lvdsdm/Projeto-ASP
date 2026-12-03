"""Previsão do terminal equivalente e detector sem acesso à falha injetada."""
from dataclasses import dataclass
import math
import numpy as np

def temperatura_equilibrio(corrente_A,ambiente_C,parametros):
    if not math.isfinite(float(corrente_A)) or corrente_A<0:
        raise ValueError('Corrente inválida.')
    if not math.isfinite(float(ambiente_C)):
        raise ValueError('Temperatura ambiente inválida.')
    ir=parametros['corrente_nominal_A']
    if ir<=0: raise ValueError('Corrente nominal deve ser positiva.')
    return float(ambiente_C+parametros['elevacao_nominal_K']*(corrente_A/ir)**parametros['expoente'])

def passo_termico(temperatura_C,equilibrio_C,dt_min,tau_min):
    if dt_min<=0 or tau_min<=0: raise ValueError('Passo e constante de tempo devem ser positivos.')
    if not all(math.isfinite(float(x)) for x in [temperatura_C,equilibrio_C,dt_min,tau_min]):
        raise ValueError('Entradas térmicas devem ser finitas.')
    # Solução exata de tau*dT/dt = T_eq - T, para entrada constante no intervalo.
    return float(temperatura_C+(equilibrio_C-temperatura_C)*(-math.expm1(-dt_min/tau_min)))

def prever_serie(correntes_A,ambientes_C,dt_min,tau_min,parametros):
    correntes=np.asarray(correntes_A,dtype=float);ambientes=np.asarray(ambientes_C,dtype=float)
    if len(correntes)!=len(ambientes) or not len(correntes): raise ValueError('Séries devem ter o mesmo tamanho e não podem ser vazias.')
    equilibrio=np.array([temperatura_equilibrio(i,a,parametros) for i,a in zip(correntes,ambientes)])
    temperaturas=np.empty(len(correntes));temperaturas[0]=equilibrio[0]
    # A observação em t_k recebe a evolução da entrada em [t_{k-1},t_k).
    for k in range(1,len(correntes)):
        temperaturas[k]=passo_termico(temperaturas[k-1],equilibrio[k-1],dt_min,tau_min)
    return temperaturas

@dataclass
class DetectorResiduo:
    limiar_C: float=5.0
    persistencia: int=3
    consecutivas: int=0

    def __post_init__(self):
        if self.limiar_C<=0 or self.persistencia<1: raise ValueError('Limiar e persistência devem ser positivos.')

    def atualizar(self,temperatura_prevista_C,temperatura_observada_C):
        if not math.isfinite(float(temperatura_observada_C)) or not math.isfinite(float(temperatura_prevista_C)):
            raise ValueError('Observação e previsão devem ser finitas.')
        residuo=float(temperatura_observada_C-temperatura_prevista_C)
        excedeu=residuo>self.limiar_C
        self.consecutivas=self.consecutivas+1 if excedeu else 0
        return {'residuo_C':residuo,'excedeu_limiar':excedeu,'alerta_degradacao':self.consecutivas>=self.persistencia}

def detectar_serie(previstas,observadas,limiar_C,persistencia):
    if len(previstas)!=len(observadas): raise ValueError('Séries incompatíveis.')
    detector=DetectorResiduo(limiar_C,persistencia)
    return [detector.atualizar(p,o) for p,o in zip(previstas,observadas)]
