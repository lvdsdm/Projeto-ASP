"""Ajuste estático e avaliação em pontos reservados da mesma figura publicada."""
import numpy as np
import pandas as pd
from scipy.optimize import least_squares
from caminhos import DADOS, RESULTADOS, configuracao, salvar_json

def prever_estatico(corrente_A, parametros):
    corrente = np.asarray(corrente_A,dtype=float)
    if np.any(~np.isfinite(corrente)) or np.any(corrente<0):
        raise ValueError('Corrente deve ser finita e não negativa.')
    return parametros['intercepto_C'] + parametros['elevacao_nominal_K'] * (corrente/parametros['corrente_nominal_A'])**parametros['expoente']

def calibrar(salvar=True):
    cfg = configuracao()
    dados = pd.read_csv(DADOS/'ensaios_actom.csv')
    treino = dados[(dados.condicao=='saudavel') & (dados.uso=='ajuste')]
    if len(treino)<4:
        raise ValueError('São necessários ao menos quatro pontos saudáveis para o ajuste e pontos separados para avaliação.')
    ir = cfg['equipamento']['corrente_nominal_A']
    def erro(p):
        return p[0]+p[1]*(treino.corrente_A.to_numpy()/ir)**p[2]-treino.temperatura_terminal_C.to_numpy()
    fit = least_squares(erro,[26,47,2],bounds=([10,1,.8],[45,150,3.5]))
    if not fit.success: raise RuntimeError(f'Ajuste não convergiu: {fit.message}')
    params = dict(intercepto_C=float(fit.x[0]),elevacao_nominal_K=float(fit.x[1]),expoente=float(fit.x[2]),corrente_nominal_A=float(ir))
    dados['temperatura_prevista_C'] = prever_estatico(dados.corrente_A,params)
    dados['residuo_C'] = dados.temperatura_terminal_C-dados.temperatura_prevista_C
    dados['alerta_desvio_estatico'] = dados.residuo_C>cfg['detector']['limiar_residuo_C']
    aval = dados[(dados.condicao=='saudavel') & (dados.uso=='avaliacao')]
    metricas = []
    for nome,tab in [('ajuste_saudavel',dados[(dados.condicao=='saudavel') & (dados.uso=='ajuste')]),('avaliacao_saudavel_reservada',aval)]:
        metricas.append(dict(grupo=nome,n_pontos=int(len(tab)),mae_C=float(tab.residuo_C.abs().mean()),
           rmse_C=float(np.sqrt(np.mean(tab.residuo_C**2))),erro_max_abs_C=float(tab.residuo_C.abs().max())))
    resumo = dict(parametros=params,metricas=metricas,
        fonte='O’Reilly (2016), Figura 4-4, p. 51 / PDF 64; traçado digitalizado',
        interpretacao='Ajuste e avaliação estáticos na mesma figura. Não demonstram validação dinâmica ou de outro equipamento.',
        ambiente='Intercepto empírico ajustado; temperatura ambiente original não confirmada.',
        faixa_ajuste_A=[float(treino.corrente_A.min()),float(treino.corrente_A.max())],
        n_de_norma=False,limiar_estatico_C=cfg['detector']['limiar_residuo_C'])
    if salvar:
        RESULTADOS.mkdir(exist_ok=True)
        salvar_json('calibracao.json',resumo)
        dados.to_csv(RESULTADOS/'avaliacao_estatica.csv',index=False)
        pd.DataFrame(metricas).to_csv(RESULTADOS/'metricas_estaticas.csv',index=False)
    return resumo,dados

if __name__=='__main__':
    resumo,_ = calibrar()
    print(pd.DataFrame(resumo['metricas']).to_string(index=False))
    print('Parâmetros:',resumo['parametros'])
