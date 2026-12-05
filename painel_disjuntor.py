"""Painel guiado: execute iniciar.py no Windows ou no Linux."""
import json
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from caminhos import BASE, DADOS, RESULTADOS, configuracao
from cenarios import CENARIOS
from disjuntor_termico import detectar_serie
from avaliar_deteccao import metricas_cenario
from relatorio import figura_estatica, figura_temperaturas, figura_residuo, hora_legivel, estilo_tempo

PAGINAS = ['Visão geral', 'Explorar um cenário', 'Comparar cenários', 'Dados da literatura', 'Rede elétrica', 'Testar o detector']
NOMES = {
    'DIA_TIPICO': '1. Dia típico', 'CALOR_EXTREMO': '2. Dia mais quente',
    'CARGA_ELEVADA': '3. Mais carga na rede', 'CONTATO_DEGRADADO': '4. Contato degradado',
    'DISSIPACAO_REDUZIDA': '5. Menor dissipação de calor', 'SOBRECARGA_ISOLADA': '6. Sobrecorrente isolada',
}
DESCRICOES = {
    'DIA_TIPICO': 'Equipamento saudável, com a carga e a temperatura ambiente variando ao longo do dia.',
    'CALOR_EXTREMO': 'Equipamento saudável. O ambiente fica 8 °C mais quente que no dia típico. O modelo recebe esse aumento como entrada.',
    'CARGA_ELEVADA': 'Equipamento saudável, com mais carga na rede. Mais carga na rede não significa necessariamente ultrapassar os 800 A nominais do disjuntor.',
    'CONTATO_DEGRADADO': 'Às 10:00, o equipamento simulado passa a usar a curva de contato degradado da literatura. O modelo de referência continua saudável.',
    'DISSIPACAO_REDUZIDA': 'Às 10:00, o equipamento simulado passa a dissipar menos calor: a condutância térmica cai para 60%. É uma hipótese de simulação.',
    'SOBRECARGA_ISOLADA': 'Equipamento saudável, fora da simulação da rede. A corrente sobe para 880 A (110% da nominal) entre 12:00 e 18:00.',
}
AJUDA = {
    'sensor': 'Temperatura gerada pelo equipamento simulado, acrescida de ruído. Representa o que um sensor poderia informar; não é uma medição real.',
    'esperada': 'Temperatura que o modelo saudável prevê para a corrente e a temperatura ambiente fornecidas. Ele não recebe o tipo de degradação aplicado ao simulador.',
    'diferenca': 'Sensor simulado menos temperatura esperada. Exemplo: 57 °C − 50 °C = +7 °C. Uma diferença positiva significa mais quente que o esperado. No artigo, isso se chama resíduo.',
    'atraso': 'Tempo do início da degradação aplicada até o primeiro alerta confirmado. Só se aplica aos cenários com degradação. Não é tempo até uma falha física.',
    'falsos': 'Alertas confirmados em amostras sem degradação, divididos pelo número dessas amostras. Nos cenários degradados, o período saudável termina às 10:00. Não é uma probabilidade de falha real.',
    'corrente': 'Corrente que atravessa o polo equivalente do equipamento. 800 A é a corrente nominal da referência ACTOM V207. A capacidade do alimentador é outro valor.',
    'limiar': 'Diferença positiva mínima para contar uma leitura suspeita. Com margem de 5 °C e previsão de 50 °C, só uma leitura acima de 55 °C conta. A igualdade não conta.',
    'persistencia': 'Quantas leituras seguidas precisam superar a margem para confirmar alerta. Uma leitura no limiar ou abaixo dele zera a contagem. Com 3 leituras a cada 5 min, da primeira à terceira decorrem 10 min; o atraso total inclui o aquecimento anterior.',
}


def recalcular_estudo():
    # Consultar os resultados salvos não exige carregar o motor de fluxo de potência.
    try:
        from gemeo_dt_disjuntor import executar_tudo
        executar_tudo()
    except (ImportError, OSError, RuntimeError, ValueError) as erro:
        st.error('Não foi possível recalcular. Os resultados salvos continuam disponíveis. '
                 'Confira o ambiente Python e as dependências do projeto.')
        with st.expander('Detalhe técnico do recálculo'):
            st.code(str(erro), language=None)
        st.stop()

st.set_page_config(page_title='ASP | Entenda o aquecimento', page_icon='🌡️', layout='wide')
st.markdown('''<style>
.block-container{max-width:1280px;padding-top:4rem;padding-bottom:3rem}
h1{letter-spacing:-.035em;font-size:clamp(1.8rem,3vw,2.6rem)} h2{letter-spacing:-.02em}
[data-testid="stMetric"]{border:1px solid #dce4e8;padding:1rem;border-radius:12px}
[data-testid="stMetricValue"]{font-size:1.65rem}
@media(max-width:1100px){
  [data-testid="stHorizontalBlock"]{flex-wrap:wrap;gap:1rem}
  [data-testid="stHorizontalBlock"]>[data-testid="stColumn"]{min-width:220px;flex:1 1 220px}
}
@media(max-width:600px){
  [data-testid="stHorizontalBlock"]{flex-direction:column}
  [data-testid="stHorizontalBlock"]>[data-testid="stColumn"]{width:100%;min-width:0;flex:auto}
}
</style>''', unsafe_allow_html=True)

necessarios = ['resumo_execucao.json', 'resultados_disjuntor.csv', 'avaliacao_estatica.csv', 'verificacao_eletrica.csv', 'historico_eletrico.csv']
if not all((RESULTADOS / n).exists() for n in necessarios):
    st.title('Prepare os resultados do projeto')
    st.info('Clique abaixo para calcular os cenários. Depois disso, o painel funciona com os resultados salvos.')
    if st.button('Gerar resultados', type='primary'):
        with st.spinner('Calculando o estudo...'):
            recalcular_estudo()
        st.rerun()
    st.stop()


@st.cache_data(show_spinner=False)
def carregar(stamp):
    resumo = json.loads((RESULTADOS / 'resumo_execucao.json').read_text(encoding='utf-8'))
    tabelas = {n: pd.read_csv(RESULTADOS / n) for n in necessarios if n.endswith('.csv')}
    sens = pd.read_csv(RESULTADOS / 'sensibilidade_resumo.csv') if (RESULTADOS / 'sensibilidade_resumo.csv').exists() else None
    return resumo, tabelas, sens


arquivos_cache = necessarios + (['sensibilidade_resumo.csv'] if (RESULTADOS / 'sensibilidade_resumo.csv').exists() else [])
resumo, tabelas, sens = carregar(tuple((n, (RESULTADOS / n).stat().st_mtime_ns) for n in arquivos_cache))
cfg = resumo['configuracao']
dinamica = tabelas['resultados_disjuntor.csv']
estatica = tabelas['avaliacao_estatica.csv']
passo = cfg['simulacao']['passo_min']
padrao_limiar = float(cfg['detector']['limiar_residuo_C'])
padrao_persistencia = int(cfg['detector']['amostras_consecutivas'])


def abrir_exemplo():
    st.session_state['pagina'] = 'Explorar um cenário'
    st.session_state['cenario'] = 'CONTATO_DEGRADADO'


def restaurar_detector():
    st.session_state['limiar'] = padrao_limiar
    st.session_state['persistencia'] = padrao_persistencia


with st.sidebar:
    st.caption('PROJETO ASP · UEA')
    st.title('Monitor térmico')
    st.caption('Um guia para ler a simulação')
    pagina = st.radio('Navegação', PAGINAS, key='pagina', label_visibility='collapsed')
    st.divider()
    with st.expander('Ajustes avançados do alerta'):
        st.caption('Explore depois de conhecer os resultados. Estes ajustes valem para Explorar e Comparar; a análise de sensibilidade usa sua própria grade salva.')
        limiar = st.slider('Margem acima do esperado (°C)', 1., 12., padrao_limiar, .5, key='limiar', help=AJUDA['limiar'])
        persistencia = st.slider('Leituras seguidas para alertar', 1, 6, padrao_persistencia, key='persistencia', help=AJUDA['persistencia'])
        st.button('Restaurar padrão do estudo', on_click=restaurar_detector, width='stretch')
    alterado = limiar != padrao_limiar or persistencia != padrao_persistencia
    st.caption(f'Alerta atual: diferença > {limiar:g} °C em {persistencia} leituras seguidas. Uma leitura a cada {passo} min.')
    if alterado:
        st.info('Ajustes exploratórios ativos. Os arquivos originais não foram alterados.')
    with st.expander('Arquivos e recálculo'):
        st.caption('O CSV abaixo é da execução salva. Para exportar seus ajustes, use o botão da página Explorar.')
        st.download_button('Resultados originais (CSV)', (RESULTADOS / 'resultados_disjuntor.csv').read_bytes(), 'resultados_originais.csv', 'text/csv', width='stretch')
        report = RESULTADOS / 'relatorio_resultados.html'
        if report.exists():
            st.download_button('Relatório original (HTML)', report.read_bytes(), 'relatorio_ASP.html', 'text/html', width='stretch')
        st.caption('Recalcular usa configuracao.json. As margens exploratórias acima não entram no recálculo.')
        if st.button('Recalcular o estudo salvo', width='stretch'):
            with st.spinner('Calculando cenários e sensibilidade...'):
                recalcular_estudo()
            st.cache_data.clear()
            st.rerun()

st.caption('PROVA DE CONCEITO · TEMPERATURAS DE 24 H SIMULADAS')
if configuracao() != cfg:
    st.warning('configuracao.json mudou desde a última execução. Os gráficos ainda mostram os resultados salvos. Use o recálculo para aplicar o arquivo novo.')


def cenario_atual(codigo):
    tab = dinamica[dinamica.cenario == codigo].copy().reset_index(drop=True)
    novos = pd.DataFrame(detectar_serie(tab.temperatura_prevista_C, tab.temperatura_observada_C, limiar, persistencia))
    for coluna in novos:
        tab[coluna] = novos[coluna]
    tab['limiar_residuo_C'] = limiar
    return tab, metricas_cenario(tab)


def tabela_comparativa():
    linhas = []
    for codigo in CENARIOS:
        tab, m = cenario_atual(codigo)
        alertas = tab.loc[tab.alerta_degradacao, 'hora']
        estado = ('Detectada' if m['detectou_falha'] else 'Não detectada') if m['falha_presente'] else 'Sem degradação aplicada'
        linhas.append({'Cenário': NOMES[codigo], 'Degradação': estado,
            'Primeiro alerta no dia': hora_legivel(alertas.iloc[0]) if not alertas.empty else '—',
            'Atraso (min)': round(m['atraso_deteccao_min']) if m['atraso_deteccao_min'] is not None else None,
            'Alertas indevidos (%)': m['taxa_falsos_alarmes_pct'], 'Máxima do sensor (°C)': m['temperatura_observada_max_C']})
    return pd.DataFrame(linhas)


if pagina == 'Visão geral':
    st.title('Está mais quente do que deveria?')
    st.write('Essa é a pergunta do projeto. Comparamos a temperatura prevista para um disjuntor saudável com a leitura de um sensor simulado, nas mesmas condições de corrente e ambiente.')
    cols = st.columns(3)
    for col, titulo, texto in zip(cols,
        ['1 · Previsão saudável', '2 · Sensor simulado', '3 · Alerta de desvio'],
        ['A corrente e a temperatura ambiente entram no modelo saudável, que calcula a temperatura esperada.',
         'Outro modelo representa o equipamento e gera a temperatura do sensor simulado. Podemos aplicar degradação só nele.',
         'Se o sensor ficar mais quente que o esperado por várias leituras seguidas, o detector emite um alerta.']):
        with col.container(border=True):
            st.subheader(titulo)
            st.write(texto)
    st.info('Exemplo de leitura: esperado 50 °C e sensor 57 °C → diferença de +7 °C. No padrão do estudo, é preciso superar +5 °C em 3 leituras seguidas para confirmar alerta.')
    st.button('Começar pelo exemplo de contato degradado →', type='primary', on_click=abrir_exemplo)
    st.subheader('O que este estudo mostra?')
    st.write('É possível sinalizar aquecimento incompatível com o comportamento saudável mesmo sem ultrapassar uma temperatura absoluta de referência. Calor do ambiente e aumento de corrente também aquecem o equipamento; o modelo tenta acompanhar essas mudanças conhecidas.')
    st.caption('Todas as leituras de 24 horas são simuladas. A literatura fundamenta as curvas estáticas; ainda não há bancada nem sensor físico conectado.')
    with st.expander('Qual página devo abrir?'):
        st.markdown('**Explorar um cenário:** acompanhe o dia e leia o significado de cada linha.\n\n**Comparar cenários:** veja em quais testes houve alerta.\n\n**Dados da literatura:** confira a base experimental do modelo.\n\n**Rede elétrica:** veja de onde vem a corrente e como estão as tensões.\n\n**Testar o detector:** veja o efeito da margem de alerta e da velocidade de aquecimento.')

elif pagina == 'Explorar um cenário':
    st.title('Acompanhe um dia de simulação')
    codigo = st.selectbox('1. Escolha o que acontece com o equipamento', list(CENARIOS),
        index=list(CENARIOS).index('CONTATO_DEGRADADO'), format_func=NOMES.get, key='cenario',
        help='Os três primeiros cenários mantêm o equipamento saudável. Os dois seguintes aplicam degradação às 10:00. O último testa sobrecorrente em um equipamento saudável, separado da rede.')
    st.write(DESCRICOES[codigo])
    tab, m = cenario_atual(codigo)
    alertas = tab[tab.alerta_degradacao]
    if m['falha_presente']:
        if m['detectou_falha']:
            st.warning(f"Resultado do dia: degradação aplicada às {hora_legivel(m['inicio_falha_h'])}; primeiro alerta após a degradação às {hora_legivel(m['primeiro_alarme_h'])}, com atraso de {m['atraso_deteccao_min']:.0f} min.")
        else:
            st.warning('Resultado do dia: houve degradação aplicada, mas o detector atual não a sinalizou até o fim do dia.')
    elif not alertas.empty:
        st.warning('Resultado do dia: houve alerta em equipamento saudável. Neste experimento, isso conta como alerta indevido.')
    else:
        st.info('Resultado do dia: nenhum alerta de desvio térmico. O equipamento deste cenário foi mantido saudável.')
    st.subheader('2. Compare as temperaturas')
    st.write('**Verde:** o que seria esperado em condição saudável. **Laranja:** o sensor simulado. Quanto mais a laranja fica acima da verde, maior o desvio.')
    st.caption('Passe o mouse sobre as curvas para ver o horário e os valores. As linhas verticais indicam o início da degradação e o primeiro alerta, quando existirem.')
    st.plotly_chart(figura_temperaturas(tab, cfg['equipamento']['limite_referencia_C']), width='stretch', config={'displaylogo': False})
    st.caption('A linha de 105 °C vem da publicação e é apenas referência deste estudo. O alerta por desvio usa a diferença entre as curvas; ele pode aparecer abaixo dessa linha.')
    st.subheader('3. Veja quando a diferença gera alerta')
    st.write(f'Calculamos **sensor − esperado** (o “resíduo” do artigo). A linha tracejada marca +{limiar:g} °C. Os pontos vermelhos aparecem quando a diferença supera essa margem por {persistencia} leituras seguidas.')
    st.plotly_chart(figura_residuo(tab, limiar), width='stretch', config={'displaylogo': False})
    st.subheader('4. Inspecione um horário')
    chave = f'horario_{codigo}'
    inicial = float(alertas.hora.iloc[0]) if not alertas.empty else 14.
    if chave not in st.session_state:
        st.session_state[chave] = inicial
    horario = st.select_slider('Horário do dia', options=tab.hora.tolist(), format_func=hora_legivel, key=chave,
        help=f'Cada posição é uma leitura a cada {passo} min. Mover este controle muda os cartões abaixo; os gráficos continuam mostrando o dia completo.')
    linha = tab.loc[tab.hora == horario].iloc[0]
    cols = st.columns(4)
    cols[0].metric('Sensor simulado', f'{linha.temperatura_observada_C:.1f} °C', help=AJUDA['sensor'])
    cols[1].metric('Temperatura esperada', f'{linha.temperatura_prevista_C:.1f} °C', help=AJUDA['esperada'])
    cols[2].metric('Diferença acima do esperado', f'{linha.residuo_C:+.1f} °C', help=AJUDA['diferenca'])
    cols[3].metric('Corrente no equipamento', f'{linha.corrente_A:.0f} A', help=AJUDA['corrente'])
    frase = f'Às {hora_legivel(horario)}, o sensor informa {linha.temperatura_observada_C:.1f} °C e o modelo espera {linha.temperatura_prevista_C:.1f} °C: diferença de {linha.residuo_C:+.1f} °C.'
    if linha.alerta_degradacao:
        st.warning(frase + ' Há alerta confirmado por persistência. Ele sinaliza desvio, sem identificar sozinho a causa.')
    elif linha.excedeu_limiar:
        st.info(frase + ' A margem foi superada, mas ainda faltam leituras seguidas para confirmar alerta.')
    else:
        st.info(frase + ' A diferença não supera a margem de alerta neste horário.')
    if linha.sobrecorrente:
        st.warning(f'A corrente está em {linha.carregamento_pct:.1f}% da nominal. Sobrecorrente é um indicador separado do desvio térmico.')
    cols = st.columns(3)
    cols[0].metric('Tempo para detectar', f"{m['atraso_deteccao_min']:.0f} min" if m['atraso_deteccao_min'] is not None else ('Não detectou' if m['falha_presente'] else 'Não se aplica'), help=AJUDA['atraso'])
    cols[1].metric('Alertas indevidos no dia', f"{m['taxa_falsos_alarmes_pct']:.2f}%", help=AJUDA['falsos'])
    cols[2].metric('Maior leitura do sensor', f"{m['temperatura_observada_max_C']:.1f} °C", help='Maior temperatura sintética observada ao longo das 24 horas, incluindo o ruído do sensor simulado.')
    with st.expander('Condição da rede e dados deste cenário'):
        if codigo == 'SOBRECARGA_ISOLADA':
            st.write('Ensaio de equipamento isolado: não há rede elétrica associada a este cenário.')
        else:
            st.write('A corrente vem do início do alimentador AL-01, na variante didática de 11 kV. Veja o circuito e as tensões na página Rede elétrica.')
            if linha.tensao_fora_faixa_estudo:
                st.warning(f'Às {hora_legivel(horario)}, há tensão fora da faixa de estudo: mínimo {linha.v_min_pu:.3f} pu. Ausência de alerta térmico não significa que a rede esteja adequada.')
        st.caption('“Falha aplicada” é informação conhecida pelo simulador para avaliar o resultado. O detector não recebe essa informação.')
        colunas = ['hora', 'temperatura_prevista_C', 'temperatura_observada_C', 'residuo_C', 'alerta_degradacao', 'falha_injetada', 'corrente_A']
        legivel = tab[colunas].rename(columns=dict(zip(colunas, ['Horário', 'Esperado (°C)', 'Sensor simulado (°C)', 'Diferença (°C)', 'Alerta confirmado', 'Falha aplicada', 'Corrente (A)'])))
        legivel['Horário'] = legivel['Horário'].map(hora_legivel)
        st.dataframe(legivel, hide_index=True, width='stretch')
        st.download_button('Baixar este cenário com os ajustes atuais (CSV)', tab.to_csv(index=False).encode('utf-8'), f'{codigo.lower()}_explorado.csv', 'text/csv')

elif pagina == 'Comparar cenários':
    st.title('Em quais situações o detector alerta?')
    st.write('Compare equipamentos saudáveis, degradações aplicadas e sobrecorrente. “Sem degradação aplicada” descreve como o cenário foi montado; não é um diagnóstico feito pelo detector.')
    comp = tabela_comparativa()
    st.dataframe(comp, hide_index=True, width='stretch', column_config={
        'Atraso (min)': st.column_config.NumberColumn(help=AJUDA['atraso'], format='%.0f'),
        'Alertas indevidos (%)': st.column_config.NumberColumn(help=AJUDA['falsos'], format='%.2f'),
        'Máxima do sensor (°C)': st.column_config.NumberColumn(format='%.1f')})
    st.caption(f'Comparação com margem de {limiar:g} °C e {persistencia} leituras seguidas. “—” em primeiro alerta significa nenhum alerta no dia. O atraso conta apenas a detecção após a degradação e não se aplica a cenários saudáveis.')
    st.subheader('Como interpretar')
    st.write('**Mais quente não significa degradado.** Um dia quente ou uma corrente maior podem elevar a temperatura sem produzir um desvio em relação ao previsto. O alerta procura aquecimento extra, além do que as entradas conhecidas explicam.')
    st.write('**Um alerta abaixo de 105 °C é possível.** O detector compara sensor e previsão. Não precisa esperar a temperatura atingir a referência absoluta.')
    st.write('**Sobrecorrente é outra pergunta.** No ensaio isolado, o equipamento permanece saudável e pode ter corrente acima de 800 A sem gerar alerta de degradação. Isso não demonstra segurança nem adequação operacional.')
    st.download_button('Baixar comparação com os ajustes atuais', comp.to_csv(index=False).encode('utf-8-sig'), 'comparacao_cenarios.csv', 'text/csv')

elif pagina == 'Dados da literatura':
    st.title('De onde vem a temperatura esperada?')
    st.write('O’Reilly (2016) ensaiou interruptores a vácuo ACTOM V207, reportados como 11 kV e 800 A, com contatos em diferentes condições. Digitalizamos pontos da Figura 4-4 da dissertação: são leituras do gráfico, sem acesso aos dados brutos dos sensores.')
    st.subheader('Mesma corrente, temperaturas diferentes')
    st.write('As curvas coloridas representam as amostras da publicação. A tracejada é o modelo ajustado apenas com pontos saudáveis. As curvas de contatos envelhecidos e degradados ajudam a representar um equipamento mais quente sob a mesma corrente.')
    st.plotly_chart(figura_estatica(estatica, resumo['parametros_ajustados']), width='stretch')
    aval = next(m for m in resumo['metricas_estaticas'] if m['grupo'] == 'avaliacao_saudavel_reservada')
    cols = st.columns(3)
    cols[0].metric('Pontos para ajustar', '4', help='Pontos saudáveis em 0, 300, 600 e 900 A usados para encontrar os parâmetros da curva.')
    cols[1].metric('Pontos para conferir', '3', help='Pontos saudáveis em 150, 450 e 750 A não usados no ajuste. Eles pertencem à mesma figura, sem ensaio independente.')
    cols[2].metric('Erro nos pontos reservados', f"{aval['rmse_C']:.2f} °C", help='RMSE: raiz da média dos erros ao quadrado. Mede a reprodução dos pontos digitalizados; não é precisão de um sensor ou equipamento real.')
    st.caption('A incerteza de digitalização adotada é aproximadamente 1 °C. Um erro de ajuste menor que isso não demonstra essa precisão em um disjuntor real.')
    with st.expander('Equação e parâmetros do ajuste'):
        st.latex(r'T_{ref}(I)=T_0+K\left(\frac{I}{800\,A}\right)^n')
        p = resumo['parametros_ajustados']
        st.write(f"T₀ = {p['intercepto_C']:.2f} °C é o intercepto da curva; K = {p['elevacao_nominal_K']:.2f} K é a elevação equivalente na corrente nominal; n = {p['expoente']:.3f} é o expoente empírico ajustado. T₀ não é uma medição confirmada do ambiente original.")
    fontes = json.loads((DADOS / 'fontes.json').read_text(encoding='utf-8'))
    st.link_button('Conferir a Figura 4-4 na dissertação (página 64 do PDF)', fontes['url_copia_publica'] + '#page=64')
    st.download_button('Baixar pontos digitalizados (CSV)', (DADOS / 'ensaios_actom.csv').read_bytes(), 'ensaios_actom.csv', 'text/csv')
    with st.expander('Hipóteses, limitações e método completo'):
        st.write('As constantes de tempo (45 min no preditor e 54 min no equipamento), o ruído e a perda de dissipação são hipóteses. A dinâmica de 24 horas não foi medida na dissertação.')
        st.latex(r'T_{k+1}=T_{eq,k}+(T_k-T_{eq,k})e^{-\Delta t/\tau}')
        st.write('Essa equação faz a temperatura se aproximar gradualmente do equilíbrio, em vez de mudar instantaneamente. τ controla a velocidade dessa aproximação.')
        for item in resumo['limitacoes']:
            st.write('• ' + item)
        st.link_button('Registro institucional da dissertação', fontes['url_institucional'])
        st.download_button('Baixar parâmetros e hipóteses (JSON)', (RESULTADOS / 'resumo_execucao.json').read_bytes(), 'resumo_execucao.json', 'application/json')

elif pagina == 'Rede elétrica':
    st.title('De onde vem a corrente do disjuntor?')
    st.write('O fluxo de potência calcula as correntes e tensões da rede para cada nível de carga. A corrente do início do alimentador AL-01 alimenta o modelo térmico nos cinco cenários conectados à rede.')
    st.markdown('**B1 · 138 kV → LT-138 → B2 → transformador → B3 → AL-01 → B4**')
    st.caption('A rede oficial tem média tensão de 13,8 kV. A variante didática usa 11 kV para estudar o equipamento da literatura, preservando o circuito equivalente em pu. É uma proposta para avaliação da equipe.')
    perfil = st.selectbox('Qual carga da rede?', ['tipico', 'elevado'], format_func=lambda x: 'Dia típico' if x == 'tipico' else 'Carga elevada', key='perfil_rede', help='Muda o perfil de carga elétrica. Não muda o estado do contato do disjuntor.')
    sel = tabelas['historico_eletrico.csv'].query('perfil == @perfil')
    st.subheader('A tensão em B4 se mantém na faixa de estudo?')
    st.write('“pu” é o valor dividido pelo nominal: **1,00 pu = 100% da tensão nominal**; 0,90 pu = 90%. As duas curvas quase se sobrepõem porque o reescalonamento preserva os valores em pu.')
    fig = go.Figure()
    for variante, t in sel.groupby('variante_rede'):
        nome = 'Rede oficial · 13,8 kV' if variante == 'oficial' else 'Variante didática · 11 kV'
        fig.add_trace(go.Scatter(x=t.hora, y=t.v_B4_pu, name=nome, line=dict(dash='dash' if variante == 'oficial' else 'solid'), customdata=[hora_legivel(h) for h in t.hora], hovertemplate='%{customdata}<br>B4: %{y:.3f} pu<extra>%{fullData.name}</extra>'))
    fig.add_hrect(y0=.93, y1=1.05, fillcolor='#18745e', opacity=.07, line_width=0)
    for valor in [.93, 1.05]:
        fig.add_hline(y=valor, line_dash='dot', annotation_text=f'Faixa de estudo: {valor:.2f} pu')
    st.plotly_chart(estilo_tempo(fig, 'Tensão em B4 (pu)', 390), width='stretch')
    cols = st.columns(3)
    cols[0].metric('Menor tensão da rede', f'{sel.v_min_pu.min():.3f} pu', help='Menor valor entre as barras e horários do perfil selecionado. Não representa só a B4.')
    cols[1].metric('Maior uso do transformador', f'{sel.trafo_carreg_pct.max():.1f}%', help='Carregamento em relação à referência cadastrada do transformador. 100% corresponde à referência nominal.')
    cols[2].metric('Maior uso do alimentador', f'{sel.alimentador_carreg_pct.max():.1f}%', help='Carregamento em relação à capacidade do alimentador, independente dos 800 A nominais do disjuntor.')
    st.warning('Há subtensão nestes perfis. A faixa de 0,93–1,05 pu é um critério de estudo, sem avaliação regulatória. Um disjuntor sem alerta térmico não garante uma rede adequada.')
    with st.expander('Como os cálculos elétricos foram conferidos?'):
        st.write('Uma segunda implementação monta a matriz da rede e resolve as equações sem receber a matriz nem os resultados do pandapower. A comparação verifica a implementação elétrica; não valida a temperatura.')
        st.dataframe(tabelas['verificacao_eletrica.csv'], hide_index=True, width='stretch')
        st.download_button('Baixar conferência elétrica (CSV)', (RESULTADOS / 'verificacao_eletrica.csv').read_bytes(), 'verificacao_eletrica.csv', 'text/csv')

elif pagina == 'Testar o detector':
    st.title('O que faz um alerta chegar mais cedo ou mais tarde?')
    st.write('Esta análise repete os testes com diferentes margens de alerta, velocidades de aquecimento e cinco sequências de ruído. Ela usa uma grade de resultados salva, independente dos controles exploratórios da lateral.')
    if sens is None:
        st.info('Recalcule o estudo completo para gerar esta análise.')
    else:
        cod = st.selectbox('Qual degradação comparar?', ['CONTATO_DEGRADADO', 'DISSIPACAO_REDUZIDA'], format_func=NOMES.get, key='cenario_sensibilidade', help='O atraso só faz sentido quando uma degradação foi aplicada. Os cenários saudáveis entram na verificação de alertas indevidos.')
        s = sens[sens.cenario == cod]
        st.subheader('Margem maior: quanto tempo a mais para detectar?')
        st.write('Cada linha representa uma velocidade de aquecimento. A “constante de tempo” (τ) controla essa velocidade: um valor maior torna a resposta mais lenta. São hipóteses do simulador, sem identificação experimental.')
        fig = go.Figure()
        for tau, t in s.groupby('tau_equipamento_min'):
            fig.add_trace(go.Scatter(x=t.limiar_C, y=t.atraso_medio_min, mode='lines+markers', name=f'Constante de tempo: {tau:g} min', hovertemplate='Margem: +%{x:g} °C<br>Atraso médio: %{y:.0f} min<extra>%{fullData.name}</extra>'))
        fig.update_layout(template='plotly_white', xaxis_title='Margem acima do esperado (°C)', yaxis_title='Tempo médio para detectar (min)', height=390, legend=dict(orientation='h', y=-.25), margin=dict(b=100))
        fig.update_xaxes(tickvals=[3, 5, 8])
        st.plotly_chart(fig, width='stretch')
        st.caption('O atraso médio considera apenas execuções que detectaram o evento. Confira também a taxa de detecção na tabela; não detecções não podem ser interpretadas como atraso zero.')
        legivel = s.rename(columns={'limiar_C': 'Margem (°C)', 'tau_equipamento_min': 'Constante de tempo (min)', 'n_execucoes': 'Repetições', 'taxa_deteccao_eventos_pct': 'Eventos detectados (%)', 'falsos_alarmes_medio_pct': 'Alertas indevidos (%)', 'atraso_medio_min': 'Atraso médio (min)', 'atraso_max_min': 'Maior atraso (min)'}).drop(columns=['cenario'])
        st.dataframe(legivel, hide_index=True, width='stretch')
        st.caption('Os 180 testes são simulações da grade escolhida. Seus resultados não representam desempenho garantido em campo. A persistência nesta grade é a da execução salva, sem variação.')
        st.download_button('Baixar todas as execuções de sensibilidade (CSV)', (RESULTADOS / 'sensibilidade_execucoes.csv').read_bytes(), 'sensibilidade_execucoes.csv', 'text/csv')

st.divider()
st.caption('Dica: os ícones ⓘ ou ? ao lado dos controles e indicadores explicam os termos ao passar o mouse. Nos gráficos, passe o mouse sobre as curvas. No celular, toque nos ícones e nos pontos para consultar os detalhes.')
