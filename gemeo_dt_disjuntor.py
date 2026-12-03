"""Pipeline local: referência estática, rede, simulação dinâmica e sensibilidade."""
import argparse
from datetime import datetime
from zoneinfo import ZoneInfo
import json,platform,importlib.metadata
import numpy as np
import pandas as pd
import pandapower as pp
from caminhos import BASE,DADOS,RESULTADOS,configuracao,salvar_json
from calibrar_modelo import calibrar
from rede_hospedeira import criar_rede
from verificar_rede import verificar
from equipamento_simulado import simular_equipamento
from disjuntor_termico import prever_serie,detectar_serie
from avaliar_deteccao import metricas_cenario,agregar_sensibilidade

CENARIOS={
 'DIA_TIPICO':{'nome':'Dia típico — equipamento saudável','perfil':'tipico','falha':'nenhuma','ambiente_extra':0.},
 'CALOR_EXTREMO':{'nome':'Ambiente +8 °C — equipamento saudável','perfil':'tipico','falha':'nenhuma','ambiente_extra':8.},
 'CARGA_ELEVADA':{'nome':'Carga elevada — equipamento saudável','perfil':'elevado','falha':'nenhuma','ambiente_extra':0.},
 'CONTATO_DEGRADADO':{'nome':'Degradação de contato a partir das 10 h','perfil':'elevado','falha':'contato','ambiente_extra':0.},
 'DISSIPACAO_REDUZIDA':{'nome':'Dissipação reduzida a partir das 10 h','perfil':'elevado','falha':'dissipacao','ambiente_extra':0.},
 'SOBRECARGA_ISOLADA':{'nome':'Sobrecorrente de 110% — ensaio isolado saudável','perfil':'isolado','falha':'nenhuma','ambiente_extra':0.},
}

def carregar_perfil(nome):
    arquivo='curva_carga_24h.csv' if nome=='tipico' else 'curva_de_carga_24h_sobrecarga.csv'
    tab=pd.read_csv(DADOS/arquivo)
    colunas=['hora','fator_carga','temp_ambiente_C']
    if not set(colunas).issubset(tab.columns):raise ValueError(f'Perfil {arquivo} com colunas incompletas.')
    if len(tab)!=24 or sorted(tab.hora.tolist())!=list(range(24)):raise ValueError('Perfil deve conter exatamente as horas 0 a 23, sem duplicatas.')
    if not np.isfinite(tab[colunas].to_numpy(dtype=float)).all() or (tab.fator_carga<0).any():raise ValueError('Perfil contém entradas inválidas.')
    return tab.sort_values('hora').reset_index(drop=True)

def entradas_rede(perfil,variante,passo_min):
    if passo_min<=0 or passo_min>5 or 60%passo_min:raise ValueError('Use passo positivo, até 5 min, que divida 60.')
    net=criar_rede(variante)
    idx=int(net.line.index[net.line.name=='AL-01 B3-B4'][0])
    cache={};linhas=[]
    for tempo_min in range(0,1440,passo_min):
        row=perfil.iloc[tempo_min//60];fator=float(row.fator_carga)
        if fator not in cache:
            net.load.scaling=fator
            pp.runpp(net,algorithm='nr',numba=False)
            if not net.converged:raise RuntimeError('Fluxo de potência sem convergência.')
            v=net.res_bus.vm_pu
            if not np.isfinite(v).all():raise RuntimeError('Fluxo produziu tensão inválida.')
            cache[fator]=dict(corrente_A=float(net.res_line.at[idx,'i_from_ka']*1000),
                v_min_pu=float(v.min()),v_max_pu=float(v.max()),
                trafo_carreg_pct=float(net.res_trafo.loading_percent.iloc[0]),
                alimentador_carreg_pct=float(net.res_line.at[idx,'loading_percent']),
                perdas_MW=float(net.res_line.pl_mw.sum()+net.res_trafo.pl_mw.sum()),
                **{f'v_B{k+1}_pu':float(valor) for k,valor in enumerate(v)})
        result=cache[fator]
        linhas.append(dict(hora=tempo_min/60,hora_fonte=int(row.hora),fator_carga=fator,temp_ambiente_C=float(row.temp_ambiente_C),
            variante_rede=variante,origem='simulacao_rede_equivalente_11kV' if variante=='equivalente_11kV' else 'simulacao_rede_oficial',
            tensao_fora_faixa_estudo=result['v_min_pu']<.93 or result['v_max_pu']>1.05,**result))
    return pd.DataFrame(linhas)

def entradas_isoladas(passo_min,ir):
    horas=np.arange(0,1440,passo_min)/60
    razao=np.select([horas<8,horas<12,horas<18],[.5,.85,1.10],default=.7)
    tab=pd.DataFrame(dict(hora=horas,corrente_A=ir*razao,temp_ambiente_C=28.,hora_fonte=np.floor(horas).astype(int),
       fator_carga=np.nan,variante_rede='nenhuma',origem='ensaio_isolado_de_equipamento',tensao_fora_faixa_estudo=False))
    for coluna in ['v_min_pu','v_max_pu','trafo_carreg_pct','alimentador_carreg_pct','perdas_MW','v_B1_pu','v_B2_pu','v_B3_pu','v_B4_pu']:
        tab[coluna]=np.nan
    return tab

def preparar_entradas(cfg):
    entradas={};eletricas=[];passo=cfg['simulacao']['passo_min']
    for nome in ['tipico','elevado']:
        perfil=carregar_perfil(nome)
        for variante in ['oficial','equivalente_11kV']:
            tab=entradas_rede(perfil,variante,passo)
            tab['perfil']=nome;eletricas.append(tab)
            if variante=='equivalente_11kV':entradas[nome]=tab
    entradas['isolado']=entradas_isoladas(passo,cfg['equipamento']['corrente_nominal_A'])
    return entradas,pd.concat(eletricas,ignore_index=True)

def executar_cenario(codigo,entradas,parametros,cfg,tau_equipamento=None,semente=None,limiar=None):
    caso=CENARIOS[codigo];sim=cfg['simulacao'];det=cfg['detector']
    tab=entradas[caso['perfil']].copy().reset_index(drop=True)
    tab['temp_ambiente_C']+=caso['ambiente_extra']
    tab['temperatura_prevista_C']=prever_serie(tab.corrente_A,tab.temp_ambiente_C,sim['passo_min'],sim['tau_gemeo_min'],parametros)
    medida=simular_equipamento(tab,caso['falha'],sim['inicio_falha_h'],
       tau_equipamento if tau_equipamento is not None else sim['tau_equipamento_min'],sim['ruido_sigma_C'],
       semente if semente is not None else sim['semente'],sim['fator_dissipacao_reduzida'])
    tab=pd.concat([tab,medida],axis=1)
    deteccao=detectar_serie(tab.temperatura_prevista_C,tab.temperatura_observada_C,
       limiar if limiar is not None else det['limiar_residuo_C'],det['amostras_consecutivas'])
    tab=pd.concat([tab,pd.DataFrame(deteccao)],axis=1)
    tab['cenario']=codigo;tab['nome_cenario']=caso['nome']
    tab['carregamento_pct']=100*tab.corrente_A/cfg['equipamento']['corrente_nominal_A']
    tab['sobrecorrente']=tab.carregamento_pct>100
    tab['alarme_temperatura_referencia']=tab.temperatura_observada_C>cfg['equipamento']['limite_referencia_C']
    tab['origem_temperatura']='sintetica_com_ruido'
    tab['limiar_residuo_C']=limiar if limiar is not None else det['limiar_residuo_C']
    return tab

def sensibilidade(entradas,parametros,cfg):
    linhas=[]
    for codigo in ['DIA_TIPICO','CALOR_EXTREMO','CONTATO_DEGRADADO','DISSIPACAO_REDUZIDA']:
        for tau in cfg['sensibilidade']['tau_equipamento_min']:
            for seed in cfg['sensibilidade']['sementes']:
                # Gerador não recebe limiar; a mesma observação é usada em todos os limiares.
                tab=executar_cenario(codigo,entradas,parametros,cfg,tau_equipamento=tau,semente=seed)
                for limiar in cfg['sensibilidade']['limiares_C']:
                    outra=tab.drop(columns=['residuo_C','excedeu_limiar','alerta_degradacao']).copy()
                    outra=pd.concat([outra,pd.DataFrame(detectar_serie(outra.temperatura_prevista_C,outra.temperatura_observada_C,
                       limiar,cfg['detector']['amostras_consecutivas']))],axis=1)
                    m=metricas_cenario(outra);m.update(limiar_C=limiar,tau_equipamento_min=tau,semente=seed);linhas.append(m)
    tab=pd.DataFrame(linhas)
    tab.to_csv(RESULTADOS/'sensibilidade_execucoes.csv',index=False)
    resumo=agregar_sensibilidade(tab);resumo.to_csv(RESULTADOS/'sensibilidade_resumo.csv',index=False)
    return resumo

def executar_tudo(com_sensibilidade=True,com_relatorio=True):
    RESULTADOS.mkdir(exist_ok=True);cfg=configuracao()
    print('1/5 Ajustando e avaliando o modelo estático...',flush=True)
    ajuste,estatica=calibrar();parametros=ajuste['parametros']
    print('2/5 Conferindo a rede com solução independente...',flush=True)
    conferencia=verificar()
    if not conferencia.atende_tolerancia.all():raise RuntimeError('Conferência elétrica excedeu tolerância de estudo de 0,1%. Veja verificacao_eletrica.csv.')
    print('3/5 Calculando as duas redes e os seis cenários...',flush=True)
    entradas,eletricas=preparar_entradas(cfg)
    eletricas.to_csv(RESULTADOS/'historico_eletrico.csv',index=False)
    tabelas=[executar_cenario(codigo,entradas,parametros,cfg) for codigo in CENARIOS]
    dinamica=pd.concat(tabelas,ignore_index=True)
    dinamica.to_csv(RESULTADOS/'resultados_disjuntor.csv',index=False)
    metricas=[metricas_cenario(tab) for tab in tabelas]
    pd.DataFrame(metricas).to_csv(RESULTADOS/'metricas_cenarios.csv',index=False)
    print('4/5 Avaliando limiar, inércia térmica e sementes...',flush=True)
    sens=sensibilidade(entradas,parametros,cfg) if com_sensibilidade else None
    resumo=dict(gerado_em=datetime.now(ZoneInfo('America/Manaus')).isoformat(),configuracao=cfg,
        parametros_ajustados=parametros,metricas_estaticas=ajuste['metricas'],metricas_cenarios=metricas,
        conferencia_eletrica_max_erro_relativo_pct=float(conferencia.erro_relativo_pct.max()),
        n_cenarios=len(CENARIOS),n_amostras=int(len(dinamica)),sensibilidade_executada=com_sensibilidade,
        versoes={nome:importlib.metadata.version(nome) for nome in ['pandapower','numpy','pandas','scipy']},python=platform.python_version(),
        limitacoes=['Pontos térmicos digitalizados da literatura; não são dados brutos.',
        'Constantes de tempo e redução da dissipação são hipóteses de simulação.',
        'Modelo de temperatura adjacente aos terminais, sem validação do hotspot interno.',
        'Rede de aplicação reescalada para 11 kV, equivalente em pu à rede oficial; não é instalação real.',
        'Transferência das curvas de bancada ao equivalente em rede é hipótese de estudo.',
        'Limite de 105 C é referência da figura; enquadramento normativo do terminal precisa ser confirmado.',
        'Curvas horárias são entradas sintéticas do repositório original; não representam aquisição a cada 5 min.',
        'O detector sinaliza desvio, sem identificar sozinho se a origem é contato ou dissipação.'])
    salvar_json('resumo_execucao.json',resumo)
    print('5/5 Gerando relatório local...',flush=True)
    if com_relatorio:
        from relatorio import gerar_relatorio
        gerar_relatorio(resumo,dinamica,estatica,sens)
    print(pd.DataFrame(metricas)[['cenario','atraso_deteccao_min','taxa_falsos_alarmes_pct','temperatura_observada_max_C']].to_string(index=False))
    print(f'Concluído: {RESULTADOS}',flush=True)
    return resumo

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sem-sensibilidade',action='store_true')
    parser.add_argument('--sem-relatorio',action='store_true')
    args=parser.parse_args()
    executar_tudo(not args.sem_sensibilidade,not args.sem_relatorio)
