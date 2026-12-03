"""Painel local do estudo; executar com INICIAR_PAINEL.bat."""
import json
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from caminhos import BASE,DADOS,RESULTADOS,configuracao
from gemeo_dt_disjuntor import CENARIOS,executar_tudo
from disjuntor_termico import detectar_serie
from avaliar_deteccao import metricas_cenario
from relatorio import figura_estatica,figura_temperaturas,figura_residuo

st.set_page_config(page_title='ASP | Disjuntor e diagnóstico térmico',page_icon='🌡️',layout='wide')
st.markdown('''<style>
.block-container{max-width:1450px;padding-top:2rem;padding-bottom:3rem}
h1{letter-spacing:-.03em} [data-testid="stMetric"]{background:#f0f5f5;padding:1rem;border-radius:.65rem}
[data-testid="stMetricValue"]{font-size:1.7rem} .stTabs [data-baseweb="tab-list"]{gap:1.5rem}
</style>''',unsafe_allow_html=True)
st.title('Disjuntor: comportamento e desvios térmicos')
st.caption('Projeto ASP · referência experimental da literatura e cenários de 24 horas simulados')

cfg=configuracao()
necessarios=['resumo_execucao.json','resultados_disjuntor.csv','avaliacao_estatica.csv','verificacao_eletrica.csv','historico_eletrico.csv']
if not all((RESULTADOS/n).exists() for n in necessarios):
    st.info('Os resultados ainda não foram gerados.')
    if st.button('Gerar resultados locais',type='primary'):
        with st.spinner('Calculando o estudo...'):executar_tudo()
        st.rerun()
    st.stop()

@st.cache_data(show_spinner=False)
def carregar(versoes_arquivos):
    resumo=json.loads((RESULTADOS/'resumo_execucao.json').read_text(encoding='utf-8'))
    tabelas={n:pd.read_csv(RESULTADOS/n) for n in necessarios if n.endswith('.csv')}
    sens=pd.read_csv(RESULTADOS/'sensibilidade_resumo.csv') if (RESULTADOS/'sensibilidade_resumo.csv').exists() else None
    return resumo,tabelas,sens

stamp=tuple((n,(RESULTADOS/n).stat().st_mtime_ns) for n in necessarios)
resumo,tabelas,sens=carregar(stamp)
if cfg!=resumo['configuracao']:
    st.warning('A configuração foi alterada depois da última execução. Reprocesse o estudo para aplicá-la; os gráficos abaixo continuam usando a execução salva.')
cfg=resumo['configuracao']
dinamica=tabelas['resultados_disjuntor.csv'];estatica=tabelas['avaliacao_estatica.csv']

with st.sidebar:
    st.subheader('Explorar o detector')
    limiar=st.slider('Limiar do resíduo (°C)',1.,12.,float(cfg['detector']['limiar_residuo_C']),.5)
    persistencia=st.slider('Amostras consecutivas',1,6,int(cfg['detector']['amostras_consecutivas']))
    st.caption('Estes controles recalculam a visualização. Os arquivos exportados pelo pipeline usam configuracao.json.')
    st.divider()
    st.caption(f"Integração: {cfg['simulacao']['passo_min']} min. Séries horárias mantidas constantes entre horários.")
    if st.button('Reprocessar o estudo completo',width='stretch'):
        with st.spinner('Calculando cenários, conferência elétrica e sensibilidade...'):executar_tudo()
        st.cache_data.clear();st.rerun()
    report=RESULTADOS/'relatorio_resultados.html'
    if report.exists():st.download_button('Baixar relatório HTML',report.read_bytes(),'relatorio_ASP.html','text/html',width='stretch')
    st.download_button('Baixar resultados de 24 h',(RESULTADOS/'resultados_disjuntor.csv').read_bytes(),'resultados_disjuntor.csv','text/csv',width='stretch')

simulacao,referencia,rede,sensibilidade,metodo=st.tabs(['Simulação de 24 h','Ensaios publicados','Rede elétrica','Sensibilidade','Método e fontes'])

with simulacao:
    codigo=st.selectbox('Cenário',list(CENARIOS),index=list(CENARIOS).index('CONTATO_DEGRADADO'),format_func=lambda x:CENARIOS[x]['nome'])
    tab=dinamica[dinamica.cenario==codigo].copy().reset_index(drop=True)
    novos=pd.DataFrame(detectar_serie(tab.temperatura_prevista_C,tab.temperatura_observada_C,limiar,persistencia))
    for coluna in novos:tab[coluna]=novos[coluna]
    tab['limiar_residuo_C']=limiar
    m=metricas_cenario(tab)
    st.info('As observações desta aba são sintéticas. O modelo saudável é comparado com um equipamento simulado a partir das curvas publicadas.')
    if codigo=='SOBRECARGA_ISOLADA':
        st.caption('Ensaio isolado de equipamento: 880 A = 110% de 800 A entre 12 e 18 h. Não representa um fluxo de potência da UEA-4.')
    else:
        st.caption('Corrente no terminal de origem do AL-01, na variante didática de 11 kV equivalente em pu. A rede original de 13,8 kV está na aba Rede elétrica.')
    indice=st.slider('Instante da simulação',0,len(tab)-1,min(168,len(tab)-1),key=f'instante_{codigo}',
        help='Cada posição corresponde a 5 minutos na configuração padrão.')
    linha=tab.iloc[indice];minuto=int(round(linha.hora*60))
    st.subheader(f'{minuto//60:02d}:{minuto%60:02d} — temperatura do terminal equivalente')
    cols=st.columns(4)
    cols[0].metric('Observação sintética',f'{linha.temperatura_observada_C:.1f} °C')
    cols[1].metric('Previsão saudável',f'{linha.temperatura_prevista_C:.1f} °C')
    cols[2].metric('Resíduo',f'{linha.residuo_C:+.1f} °C',f'limiar {limiar:g} °C',delta_color='off')
    cols[3].metric('Corrente',f'{linha.corrente_A:.0f} A',f'{linha.carregamento_pct:.1f}% de 800 A',delta_color='off')
    if linha.alerta_degradacao:
        st.warning('Desvio térmico persistente detectado. O resíduo sozinho não distingue degradação de contato de perda de dissipação.')
    else:
        st.success('Sem desvio térmico persistente neste instante, pelo detector configurado.')
    if linha.sobrecorrente:st.info('Corrente acima da referência nominal do equipamento. Esse indicador é separado do alarme de desvio térmico.')
    if linha.tensao_fora_faixa_estudo:
        st.warning(f'A rede apresenta tensão fora da faixa de estudo 0,93–1,05 pu neste instante: mínimo {linha.v_min_pu:.3f} pu.')
    fig=figura_temperaturas(tab,cfg['equipamento']['limite_referencia_C'])
    fig.add_vline(x=float(linha.hora),line_color='#24354b',line_width=1)
    st.plotly_chart(fig,width='stretch',key='temperaturas_dinamicas')
    st.plotly_chart(figura_residuo(tab,limiar),width='stretch',key='residuo_dinamico')
    cols=st.columns(3)
    cols[0].metric('Atraso de detecção',f"{m['atraso_deteccao_min']:.0f} min" if m['atraso_deteccao_min'] is not None else ('Sem detecção' if m['falha_presente'] else 'Sem falha aplicada'))
    cols[1].metric('Alarmes em amostras saudáveis',f"{m['taxa_falsos_alarmes_pct']:.2f}%")
    cols[2].metric('Maior temperatura sintética',f"{m['temperatura_observada_max_C']:.1f} °C")
    st.caption('Métricas desta execução sintética e deste detector. Nas falhas persistentes, o período saudável é o anterior às 10 h. A taxa por amostra não equivale à probabilidade de uma ocorrência real.')
    with st.expander('Dados e cenário aplicado'):
        st.write('A falha injetada é a verdade conhecida do experimento; ela não é fornecida ao detector.')
        st.dataframe(tab,width='stretch',hide_index=True)
        st.download_button('Baixar cenário com o detector atual',tab.to_csv(index=False).encode('utf-8'),'cenario_explorado.csv','text/csv')

with referencia:
    st.subheader('Curvas térmicas publicadas e modelo ajustado')
    st.write('Referência: O’Reilly (2016), ACTOM V207. Os pontos foram digitalizados do traçado da Figura 4-4; não são registros brutos dos instrumentos.')
    st.plotly_chart(figura_estatica(estatica,resumo['parametros_ajustados']),width='stretch',key='referencia_estatica')
    metricas=pd.DataFrame(resumo['metricas_estaticas'])
    aval=metricas[metricas.grupo=='avaliacao_saudavel_reservada'].iloc[0]
    cols=st.columns(3)
    cols[0].metric('Pontos saudáveis para ajuste','4')
    cols[1].metric('Pontos saudáveis reservados','3')
    cols[2].metric('RMSE nos pontos reservados',f'{aval.rmse_C:.2f} °C')
    st.caption('Os pontos reservados são da mesma figura, não de ensaios independentes. Incerteza de digitalização adotada: aproximadamente 1 °C; o erro de ajuste não é precisão metrológica do equipamento.')
    p=resumo['parametros_ajustados']
    st.latex(r'T_{ref}(I)=T_0+K\left(\frac{I}{800\,A}\right)^n')
    st.write(f"Ajuste: T₀ = {p['intercepto_C']:.2f} °C; K = {p['elevacao_nominal_K']:.2f} K; n = {p['expoente']:.3f}. O expoente é empírico. T₀ é um intercepto, não uma medição confirmada do ambiente.")
    st.dataframe(estatica,width='stretch',hide_index=True)
    st.download_button('Baixar pontos digitalizados',(DADOS/'ensaios_actom.csv').read_bytes(),'ensaios_actom.csv','text/csv')
    fontes=json.loads((DADOS/'fontes.json').read_text(encoding='utf-8'))
    with st.expander('Conferir a página original'):
        imagem=BASE/'referencias/figura_4_4.png'
        if imagem.exists():
            st.image(str(imagem),caption='PDF 64 / página impressa 51. Rótulos e traçado têm pequenas discrepâncias; consulte fontes.json.',width='stretch')
        st.link_button('Abrir a página 64 do PDF',fontes['url_copia_publica']+'#page=64')
    pdf=BASE/'referencias/OReilly_2016.pdf'
    if pdf.exists():
        st.download_button('Baixar dissertação completa',pdf.read_bytes(),'OReilly_2016.pdf','application/pdf')
    else:
        st.link_button('Abrir dissertação completa',fontes['url_copia_publica'])

with rede:
    st.subheader('Rede oficial e variante equivalente de 11 kV')
    st.write('A rede oficial é mantida como referência. Na variante de aplicação, tensões de média tensão, relação do transformador e parâmetros do alimentador são reescalados para preservar o equivalente em pu e estudar a referência de equipamento de 11 kV.')
    st.caption('A variante é didática: não corresponde a um projeto de instalação real. Tensões fora da faixa de estudo continuam registradas.')
    eletricas=tabelas['historico_eletrico.csv']
    perfil=st.selectbox('Perfil elétrico',['tipico','elevado'],format_func=lambda x:'Dia típico' if x=='tipico' else 'Carga elevada')
    sel=eletricas[eletricas.perfil==perfil]
    fig=go.Figure()
    for variante,t in sel.groupby('variante_rede'):
        fig.add_trace(go.Scatter(x=t.hora,y=t.v_B4_pu,name='B4 — '+variante,line=dict(dash='dash' if variante=='oficial' else 'solid')))
    fig.add_hline(y=.93,line_dash='dot',annotation_text='Faixa de estudo: 0,93 pu')
    fig.update_layout(template='plotly_white',xaxis_title='Hora (h)',yaxis_title='Tensão em B4 (pu)',height=350,legend=dict(orientation='h',y=-.2))
    st.plotly_chart(fig,width='stretch',key='tensoes_rede')
    cols=st.columns(3)
    cols[0].metric('Menor tensão',f'{sel.v_min_pu.min():.3f} pu')
    cols[1].metric('Maior carregamento do trafo',f'{sel.trafo_carreg_pct.max():.1f}%')
    cols[2].metric('Maior carregamento do alimentador',f'{sel.alimentador_carreg_pct.max():.1f}%')
    st.subheader('Conferência elétrica independente')
    st.write('Montagem própria da matriz de admitâncias e solução das equações de potência com scipy.optimize.root. Não utiliza a matriz Ybus nem os resultados do pandapower como entrada.')
    st.dataframe(tabelas['verificacao_eletrica.csv'],width='stretch',hide_index=True)
    st.download_button('Baixar conferência elétrica',(RESULTADOS/'verificacao_eletrica.csv').read_bytes(),'verificacao_eletrica.csv','text/csv')

with sensibilidade:
    st.subheader('Efeito do limiar e da inércia térmica')
    st.write('Cinco sementes de ruído por combinação; limiares de 3, 5 e 8 °C; constantes de tempo do equipamento de 30, 45 e 60 min. O gêmeo mantém sua constante de 45 min.')
    if sens is None:st.info('Reprocesse o estudo completo para gerar esta análise.')
    else:
        cod=st.selectbox('Cenário da sensibilidade',sens.cenario.unique(),format_func=lambda x:CENARIOS[x]['nome'])
        s=sens[sens.cenario==cod]
        fig=go.Figure()
        for tau,t in s.groupby('tau_equipamento_min'):
            fig.add_trace(go.Scatter(x=t.limiar_C,y=t.atraso_medio_min,mode='lines+markers',name=f'τ equipamento = {tau:g} min'))
        fig.update_layout(template='plotly_white',xaxis_title='Limiar (°C)',yaxis_title='Atraso médio entre detecções (min)',height=350)
        st.plotly_chart(fig,width='stretch',key='sensibilidade_atraso')
        st.dataframe(s,width='stretch',hide_index=True)
        st.caption('Sem falha aplicada, o atraso não se aplica. Se alguma execução não detectar o evento, ela não entra no atraso médio; a taxa de detecção informa essa ausência.')
        st.download_button('Baixar sensibilidade completa',(RESULTADOS/'sensibilidade_execucoes.csv').read_bytes(),'sensibilidade_execucoes.csv','text/csv')

with metodo:
    st.subheader('O que é publicado e o que é simulado')
    st.dataframe(pd.DataFrame([
      ['Equipamento de referência','Literatura','ACTOM V207, 11 kV, 800 A; informação da dissertação.'],
      ['Pontos corrente × temperatura','Literatura digitalizada','Traçado da Figura 4-4, amostras com resistências diferentes.'],
      ['Temperatura ambiente do ensaio','Não confirmada','O intercepto sem corrente não é uma medição independente do ambiente.'],
      ['Séries de 24 horas','Simulação','Correntes do fluxo de potência; perfis horários sintéticos do repositório original.'],
      ['Constantes de tempo','Hipótese','Gêmeo 45 min e equipamento 54 min; sensibilidade em 30/45/60 min.'],
      ['Degradação de contato','Simulação apoiada na literatura','Gerador usa curva degradada interpolada e estado térmico próprio.'],
      ['Redução da dissipação','Hipótese de cenário','Condutância a 60%; elevação e constante de tempo variam coerentemente.'],
      ['Observação de temperatura','Sintética','Ruído gaussiano, σ = 0,5 °C e semente registrada.'],
      ['Limite de 105 °C','Referência do estudo','Linha da figura publicada; não comprova conformidade normativa do terminal.'],
    ],columns=['Elemento','Origem','Interpretação']),width='stretch',hide_index=True)
    st.latex(r'T_{k+1}=T_{eq,k}+(T_k-T_{eq,k})e^{-\Delta t/\tau}')
    st.write('O preditor usa a curva saudável ajustada; o equipamento simulado usa interpolação das curvas e outra constante de tempo. O alarme depende apenas do resíduo e de sua persistência.')
    for item in resumo['limitacoes']:st.write('• '+item)
    st.caption('Fonte institucional: https://wiredspace.wits.ac.za/handle/10539/21054. A fonte pública e a identificação da página estão registradas em dados/fontes.json; o PDF local é opcional.')
    st.download_button('Baixar resumo e hipóteses',(RESULTADOS/'resumo_execucao.json').read_bytes(),'resumo_execucao.json','application/json')
