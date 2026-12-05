"""Relatório HTML com gráficos incorporados, utilizável sem internet."""
from html import escape
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from caminhos import RESULTADOS
from calibrar_modelo import prever_estatico

CORES={'saudavel':'#18745e','envelhecido':'#2266bb','degradado':'#8d4abb'}

def hora_legivel(hora):
    minutos = round(float(hora) * 60)
    return f'{minutos//60:02d}:{minutos%60:02d}'


def estilo_tempo(fig, titulo_y, altura):
    fig.update_layout(template='plotly_white', xaxis_title='Horário do dia', yaxis_title=titulo_y,
        height=altura, hovermode='x unified', font=dict(family='Arial', size=13, color='#24354b'),
        legend=dict(orientation='h', y=-.23), margin=dict(t=45, b=95, l=60, r=25))
    fig.update_xaxes(range=[0,24], tickvals=list(range(0,25,3)),
        ticktext=[f'{h:02d}:00' for h in range(0,25,3)])
    return fig


def marcar_eventos(fig, tab):
    if tab.falha_injetada.any():
        inicio=float(tab.loc[tab.falha_injetada,'hora'].iloc[0])
        fig.add_vline(x=inicio,line_dash='dash',line_color='#778399',
                      annotation_text='Degradação aplicada',annotation_position='top left')
    alertas=tab[tab.alerta_degradacao]
    if not alertas.empty:
        primeiro=float(alertas.hora.iloc[0])
        fig.add_vline(x=primeiro,line_dash='dot',line_color='#b34747',
                      annotation_text='Primeiro alerta '+hora_legivel(primeiro),annotation_position='top right')

def figura_estatica(estatica,parametros):
    fig=go.Figure()
    for nome,tab in estatica.groupby('condicao',sort=False):
        fig.add_trace(go.Scatter(x=tab.corrente_A,y=tab.temperatura_terminal_C,mode='markers+lines',
            name=f'{nome.capitalize()} — pontos da literatura',line=dict(color=CORES[nome]),marker=dict(size=8),
            hovertemplate='Corrente: %{x:.0f} A<br>Temperatura publicada (digitalizada): %{y:.1f} °C<extra>%{fullData.name}</extra>'))
    corrente=np.linspace(0,900,200)
    fig.add_trace(go.Scatter(x=corrente,y=prever_estatico(corrente,parametros),name='Modelo saudável ajustado',line=dict(color='#24354b',dash='dash'),
        hovertemplate='Corrente: %{x:.0f} A<br>Previsão do modelo ajustado: %{y:.1f} °C<extra></extra>'))
    fig.update_layout(template='plotly_white',xaxis_title='Corrente (A)',yaxis_title='Temperatura do terminal (°C)',
        legend=dict(orientation='h',y=-.25),height=440,margin=dict(t=20,b=100))
    return fig

def figura_temperaturas(tab,limite=105.):
    fig=go.Figure()
    for col,nome,cor in [('temperatura_prevista_C','Esperada: equipamento saudável','#18745e'),('temperatura_observada_C','Sensor simulado','#d27328'),('temp_ambiente_C','Temperatura do ambiente','#7b91aa')]:
        fig.add_trace(go.Scatter(x=tab.hora,y=tab[col],name=nome,line=dict(color=cor,width=2),
            customdata=[hora_legivel(h) for h in tab.hora],
            hovertemplate='%{customdata} · %{y:.1f} °C<extra>%{fullData.name}</extra>'))
    fig.add_hline(y=limite,line_dash='dot',line_color='#a84343',annotation_text=f'{limite:g} °C: referência da publicação',annotation_position='bottom right')
    marcar_eventos(fig,tab)
    return estilo_tempo(fig,'Temperatura (°C)',390)

def figura_residuo(tab,limiar):
    fig=go.Figure(go.Scatter(x=tab.hora,y=tab.residuo_C,name='Diferença: sensor − esperado',line=dict(color='#5362a6',width=2),
        customdata=[hora_legivel(h) for h in tab.hora],
        hovertemplate='%{customdata}<br>Sensor − esperado: %{y:+.1f} °C<extra></extra>'))
    alertas=tab[tab.alerta_degradacao]
    fig.add_trace(go.Scatter(x=alertas.hora,y=alertas.residuo_C,mode='markers',name='Alerta confirmado',marker=dict(color='#b34747',size=5),
        customdata=[hora_legivel(h) for h in alertas.hora],
        hovertemplate='%{customdata}<br>Diferença: %{y:+.1f} °C<br>Persistência exigida foi atingida.<extra>Alerta confirmado</extra>'))
    fig.add_hline(y=0,line_color='#c3cbd5',line_width=1)
    fig.add_hline(y=limiar,line_dash='dash',line_color='#b34747',annotation_text=f'Margem de alerta: +{limiar:g} °C',annotation_position='bottom right')
    marcar_eventos(fig,tab)
    return estilo_tempo(fig,'Diferença de temperatura (°C)',310)

def gerar_relatorio(resumo,dinamica,estatica,sens):
    secoes=[];primeiro=True
    def grafico(fig):
        nonlocal primeiro
        html=fig.to_html(full_html=False,include_plotlyjs=True if primeiro else False,config={'displaylogo':False})
        primeiro=False;return html
    secoes.append('<h2>Referência experimental e ajuste estático</h2><p>O’Reilly (2016), Figura 4-4, p. 51 / PDF 64. Pontos digitalizados; avaliação reservada dentro da mesma figura.</p>')
    secoes.append(grafico(figura_estatica(estatica,resumo['parametros_ajustados'])))
    secoes.append(pd.DataFrame(resumo['metricas_estaticas']).to_html(index=False,float_format=lambda x:f'{x:.3f}'))
    metricas=pd.DataFrame(resumo['metricas_cenarios'])
    secoes.append('<h2>Cenários e detecção</h2>')
    secoes.append(metricas[['cenario','atraso_deteccao_min','taxa_falsos_alarmes_pct','temperatura_observada_max_C','carregamento_max_pct']].to_html(index=False,na_rep='—',float_format=lambda x:f'{x:.2f}'))
    for codigo in ['CONTATO_DEGRADADO','DISSIPACAO_REDUZIDA','SOBRECARGA_ISOLADA']:
        tab=dinamica[dinamica.cenario==codigo]
        secoes.append(f'<h3>{escape(str(tab.nome_cenario.iloc[0]))}</h3>')
        secoes.append(grafico(figura_temperaturas(tab,resumo['configuracao']['equipamento']['limite_referencia_C'])))
        secoes.append(grafico(figura_residuo(tab,resumo['configuracao']['detector']['limiar_residuo_C'])))
    if sens is not None:
        secoes.append('<h2>Sensibilidade</h2><p>Cinco sementes por combinação de limiar e constante de tempo do equipamento sintético.</p>')
        secoes.append(sens.to_html(index=False,na_rep='—',float_format=lambda x:f'{x:.2f}'))
    secoes.append('<h2>Conferência elétrica</h2><p>Máximo erro relativo entre pandapower e montagem/solução independente: '+f"{resumo['conferencia_eletrica_max_erro_relativo_pct']:.8f}%"+'. A variante de 11 kV preserva o equivalente em pu da rede oficial de 13,8 kV.</p>')
    secoes.append('<h2>Limitações e hipóteses</h2><ul>'+''.join('<li>'+escape(t)+'</li>' for t in resumo['limitacoes'])+'</ul>')
    estilo='body{font:16px/1.6 Segoe UI,Arial,sans-serif;color:#24354b;background:#f6f8fa;margin:0}main{max-width:1120px;margin:auto;padding:40px;background:white}h1{font-size:30px}h2{margin-top:40px}table{border-collapse:collapse;width:100%;font-size:13px;display:block;overflow-x:auto}th,td{padding:9px 12px;border:1px solid #ddd;text-align:left}th{background:#e9f0f2}.nota{padding:18px;background:#edf4f3;border-left:4px solid #18745e} @media print{body{background:white}main{padding:0}.plotly-graph-div{break-inside:avoid}table{font-size:10px}}'
    html='<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ASP — resultados locais</title><style>'+estilo+'</style><main><h1>Detecção de desvios térmicos em disjuntor</h1><p>Prova de conceito local com referência experimental da literatura e simulação dinâmica.</p><p class="nota">As temperaturas das séries de 24 h são sintéticas. Os ensaios da literatura fundamentam somente a resposta estática digitalizada. Os resultados não constituem certificação de equipamento.</p><p>Execução: '+escape(resumo['gerado_em'])+'</p>'+''.join(secoes)+'</main></html>'
    (RESULTADOS/'relatorio_resultados.html').write_text(html,encoding='utf-8')
