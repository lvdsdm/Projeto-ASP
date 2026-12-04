# Projeto ASP — detecção de anomalias térmicas em disjuntores

Prova de conceito de detecção de desvios térmicos em um disjuntor, com referência estática de ensaios publicados, aplicação em rede elétrica e observações dinâmicas sintéticas. Esta branch propõe a evolução da primeira entrega de [Projeto-ASP](https://github.com/lvdsdm/Projeto-ASP), mantendo os arquivos do commit-base `2ddb514` em `original/`. A rede oficial UEA-4 permanece preservada. **A variante de aplicação de 11 kV é uma alteração do caso que a equipe precisa avaliar antes de incorporá-la à versão final.**

## Abrir no Windows ou no Linux

Use **Python 3.12 ou 3.13**. O ponto de entrada comum é `iniciar.py`: ele prepara `.venv`, instala as dependências na primeira execução e inicia o painel. Não depende do Codex nem do PowerShell. É preciso internet para instalar as bibliotecas; os resultados de exemplo já estão incluídos.

| Ação | Windows | Linux |
|---|---|---|
| Abrir painel | Duplo clique em `INICIAR_PAINEL.bat` ou `iniciar.bat` | `sh iniciar.sh` |
| Recalcular resultados | `iniciar.bat recalcular` | `sh iniciar.sh recalcular` |
| Testar projeto | `iniciar.bat testar` | `sh iniciar.sh testar` |
| Preparar dependências | `iniciar.bat instalar` | `sh iniciar.sh instalar` |

Também é possível usar diretamente **`python iniciar.py`** em qualquer um dos dois sistemas, substituindo `python` por `python3` se esse for o comando instalado. No Linux, o módulo `venv` pode exigir o pacote `python3-venv` da distribuição. No Windows, selecione a opção de adicionar Python ao PATH durante a instalação.

Para indicar um interpretador específico, execute `"caminho/do/python" iniciar.py`. A pasta `.venv` é local de cada computador: não copie um ambiente de Windows para Linux ou entre instalações de Python.

O endereço local aparece no terminal, por exemplo `http://127.0.0.1:8501`. Mantenha a janela aberta durante o uso; pressione **Ctrl+C** para encerrar. Se não quiser abrir o navegador automaticamente, use `--nao-abrir`. Para escolher uma porta, use `--porta 8512`. Esses argumentos funcionam também com os atalhos `iniciar.bat` e `iniciar.sh`.

## Como ler o painel

1. **Visão geral:** entenda a pergunta e a sequência previsão → sensor simulado → diferença → alerta.
2. **Explorar um cenário:** leia o que foi alterado, veja o resultado do dia, compare as curvas e inspecione um horário. Passe o mouse nos ícones de ajuda e nos gráficos. Os horários aparecem como `10:35`.
3. **Comparar cenários:** veja detecções, atrasos, alertas indevidos e temperaturas máximas com o mesmo detector.
4. **Dados da literatura:** confira a origem das curvas, o ajuste e os limites da evidência disponível.
5. **Rede elétrica:** veja a origem da corrente, as tensões e os carregamentos, separadamente da detecção térmica.
6. **Testar o detector:** explore a análise de sensibilidade já calculada. Essa grade é independente dos ajustes exploratórios da lateral.

**Leitura dos gráficos:** verde é a previsão saudável; laranja é o sensor simulado; a diferença `sensor − esperado` é o resíduo. Com margem de 5 °C e persistência de 3 leituras, o alerta exige diferença **maior que 5 °C** em três leituras consecutivas. Com passo de 5 min, há 10 min da primeira à terceira leitura; o atraso contado desde a degradação também inclui o aquecimento até cruzar a margem. A referência absoluta de 105 °C é outro indicador.

Os ajustes da lateral alteram Explorar e Comparar sem sobrescrever resultados. Os botões de exportação dessas páginas levam os ajustes atuais; os downloads chamados **originais** e o recálculo completo usam a configuração salva em `configuracao.json`.

## Atalhos adicionais no Windows

- **INICIAR_PAINEL.bat:** inicia o servidor local e abre o navegador. Mantenha a janela de execução aberta ou minimizada; para encerrar, pressione Ctrl+C nela ou feche-a. Cada nova execução usa uma porta livre.
- **RECALCULAR_RESULTADOS.bat:** recalibra, confere a rede, simula os seis cenários, executa a sensibilidade e atualiza o relatório.
- **TESTAR_PROJETO.bat:** executa os testes automatizados.

Os três atalhos chamam o mesmo inicializador Python. O servidor escuta somente em `127.0.0.1`; a porta padrão é a primeira livre entre 8501 e 8510. A dissertação é acessível pelos links da fonte pública, sem exigir uma cópia local.

Para compatibilidade com comandos antigos, `iniciar.ps1` continua aceitando:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\iniciar.ps1 -Acao Instalar -PythonPath "C:\caminho\python.exe"
```

Depois da instalação inicial das dependências, o estudo e o painel funcionam com os CSVs incluídos, sem internet. A consulta ao PDF externo requer internet ou uma cópia opcional em `referencias/OReilly_2016.pdf`. O ambiente `.venv` não é versionado e é recriado em cada máquina. `requirements-lock.txt` registra as versões efetivamente testadas.

Comandos diretos, executados nesta pasta:

```powershell
.\.venv\Scripts\python.exe -X utf8 gemeo_dt_disjuntor.py
.\.venv\Scripts\python.exe -m streamlit run painel_disjuntor.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## Fonte experimental e tratamento dos dados

O’Reilly, Jan-Thomas. *Analysis of medium voltage vacuum switchgear through advanced condition monitoring, trending and diagnostic techniques*. MSc dissertation, University of the Witwatersrand, 2016. [Registro institucional](https://wiredspace.wits.ac.za/handle/10539/21054). [PDF público](https://electrical-engineering-portal.com/res/res5/Condition-monitoring-and-diagnostic-techniques-for-mv-vacuum-switchgear.pdf). O PDF não é versionado; sua cópia local é opcional para consulta e repetição da extração.

- Equipamento reportado: interruptor a vácuo ACTOM V207, 11 kV, 800 A; resistência especificada para contato novo de 22 µΩ. Descrição nas páginas impressas 49–50 / PDF 62–63.
- Referência térmica: Figura 4-4, página impressa 51 / PDF 64. Três condições, com resistências de contato reportadas de 22,6; 29,7 e 33 µΩ.
- `dados/ensaios_actom.csv` contém **pontos digitalizados do traçado**, e não registros brutos de sensores. Os rótulos numéricos da figura estão deslocados em relação a alguns pontos; por isso se documentou a leitura geométrica do traçado. A anotação de corrente nominal e a discussão do limite também exigem cautela. Não se apresenta a digitalização como uma reprodução exata dos dados do laboratório.
- `dados/fontes.json` registra páginas, eixos, método, cores, limites, origem do código e hashes de preservação. Incerteza de digitalização adotada: aproximadamente 1 °C, uma hipótese de leitura gráfica, não uma incerteza metrológica declarada pelo autor.
- Não se criaram pontos além da curva disponível. A série degradada termina antes de 900 A, e sua interpolação é limitada aos pontos até 750 A.
- Para repetir a digitalização, execute `.\.venv\Scripts\python.exe extrair_dados.py`; salve antes o PDF público em `referencias/OReilly_2016.pdf`. O script usa essa cópia e confere a quantidade esperada de 20 pontos. Em seguida, recalcule o estudo.
- Os perfis horários vieram do repositório original e são tratados como sintéticos, sem atribuição de origem a INMET ou concessionária. A coluna de vento do arquivo original não é usada no modelo e não é apresentada como variável de dissipação calculada.

## Modelo e avaliação estática

O modelo saudável é `T_ref(I) = T0 + K * (I/800 A)^n`. Ajustam-se T0, K e n somente nos pontos saudáveis de 0, 300, 600 e 900 A. Os pontos de 150, 450 e 750 A são reservados para avaliação. Todas essas observações pertencem à mesma figura: a separação evita ajustar e avaliar os mesmos pontos, mas não equivale a ensaios independentes de outro equipamento.

O expoente é **empírico ajustado**, não atribuído à IEC ou ao IEEE. T0 é um intercepto da curva, não uma medição confirmada da temperatura ambiente original. A aplicação usa `T_eq = T_ambiente + K*(I/800)^n`; a transferência da elevação observada na bancada a ambientes diferentes é uma hipótese do estudo.

As temperaturas correspondem a uma região adjacente aos contatos/terminais. O programa não afirma estimar com validação experimental a temperatura interna do hotspot na câmara de vácuo.

## Dinâmica, equipamento sintético e detector

Usa-se `tau*dT/dt = T_eq - T`, com solução exata no intervalo de entrada constante:

`T[k+1] = T_eq[k] + (T[k] - T_eq[k])*exp(-dt/tau)`.

O passo é de 5 minutos. Perfis elétricos e ambientais horários são mantidos constantes entre horários (retenção de ordem zero). Não há aquisição real a cada 5 minutos. Os estados começam no equilíbrio da primeira entrada; não se pretende representar a condição térmica desconhecida de um equipamento real à meia-noite.

O preditor usa a curva saudável ajustada e tau de 45 min. O gerador sintético usa interpolação PCHIP das curvas digitalizadas, estado independente e tau de 54 min. A diferença entre as representações preserva erro de modelo. O ruído é gaussiano, sigma de 0,5 °C e semente registrada. **As constantes de tempo não foram identificadas pelos ensaios estáticos**; são hipóteses exploradas pela sensibilidade.

Para contato degradado, o gerador passa a usar a curva degradada da literatura, sem fornecer a condição ao detector. Para dissipação reduzida, adota-se condutância térmica a 60% da original: a elevação de equilíbrio e tau são divididas por 0,6, mantendo a capacidade térmica equivalente. Essa segunda falha é inteiramente hipotética.

O detector recebe somente previsão e observação. O resíduo é `T_observada - T_prevista`; o alarme padrão exige mais de 5 °C em três amostras consecutivas. O conhecimento da falha serve apenas ao cálculo das métricas. O resíduo sozinho não identifica a causa física.

O limite de 105 °C é a linha de referência usada na figura publicada. Não foi confirmado seu enquadramento normativo para o ponto medido. Portanto, o painel o chama de **referência do estudo**, sem afirmar certificação ou segurança global da instalação.

## Rede elétrica e compatibilidade de tensão

`rede_hospedeira_original.py` preserva o template oficial de 138/13,8 kV. `verificar_rede.py` monta outra matriz Ybus diretamente dos parâmetros de linhas e transformador e resolve as equações com `scipy.optimize.root`, sem importar a Ybus ou os resultados do pandapower. Confere quatro tensões, correntes de origem, carregamento do transformador e perdas em três casos: base, capacitor ligado e carga leve. A tolerância de estudo é 0,1% relativo.

Para estudar o equipamento de referência reportado em 11 kV, cria-se uma **variante didática equivalente em pu**: média tensão e relação do transformador passam a 11 kV, R e X do alimentador são multiplicados por `(11/13,8)^2`, capacitância é dividida por esse fator e corrente de referência da linha é multiplicada por `13,8/11`. Assim se mantêm o circuito em pu, os fluxos de potência e as tensões em pu. Isso não representa projeto de rede real nem valida uma instalação comercial. A corrente nominal de 800 A do equipamento é independente da ampacidade do alimentador.

As tensões abaixo de 0,93 pu e acima de 1,05 pu são registradas como fora da **faixa de estudo**, não classificadas automaticamente como conformidade ou infração regulatória. Violações e carregamento do alimentador continuam visíveis mesmo sem alarme térmico no disjuntor.

## Cenários

| Código | Entrada e condição |
|---|---|
| DIA_TIPICO | Perfil original típico, equipamento saudável |
| CALOR_EXTREMO | Mesmo perfil, ambiente +8 °C, equipamento saudável |
| CARGA_ELEVADA | Perfil antes chamado “sobrecarga”; não implica I > Ir do disjuntor |
| CONTATO_DEGRADADO | Perfil elevado, curva degradada aplicada a partir das 10 h |
| DISSIPACAO_REDUZIDA | Perfil elevado, dissipação reduzida a partir das 10 h |
| SOBRECARGA_ISOLADA | Ensaio de equipamento, separado da rede: 880 A (110% de Ir) entre 12 e 18 h; equipamento saudável |

O ensaio isolado evita apresentar um aumento arbitrário de carga da rede já em subtensão como condição operacional admissível. Ele verifica separadamente sobrecorrente e alarme de degradação. A corrente máxima fica dentro da faixa saudável digitalizada até 900 A.

## Métricas e arquivos produzidos

- `calibracao.json`, `avaliacao_estatica.csv` e `metricas_estaticas.csv`: parâmetros, resíduos e erros da referência estática.
- `verificacao_eletrica.csv`: conferência independente dos três casos oficiais.
- `historico_eletrico.csv`: redes oficial e variante, perfis típico e elevado.
- `resultados_disjuntor.csv`: seis cenários, temperaturas previstas/sintéticas, resíduo, alarmes, corrente e indicadores elétricos.
- `metricas_cenarios.csv`: atraso de detecção, falsos alarmes por amostra, cobertura das amostras com falha e temperaturas/correntes máximas. Atrasos não se aplicam a cenários sem falha. As falhas persistem das 10 h até o fim; falsos alarmes desses casos são medidos no período anterior às 10 h.
- `sensibilidade_execucoes.csv` e `sensibilidade_resumo.csv`: cinco sementes para cada combinação de limiar 3/5/8 °C, tau real 30/45/60 min e quatro cenários. São 180 execuções térmicas; fluxos elétricos são reutilizados. A taxa de detecção por evento e a taxa de falso alarme por amostra têm denominadores diferentes.
- `resumo_execucao.json`: configuração, versões, métricas e limitações da execução.
- `relatorio_resultados.html`: relatório com gráficos incorporados, que funciona offline.

`configuracao.json` controla parâmetros e hipóteses. Após alterá-lo, execute RECALCULAR_RESULTADOS.bat. Controles de limiar/persistência no painel são exploração temporária e não alteram os arquivos do pipeline.

## Pendências acadêmicas

Esta branch contém o código, os dados, os resultados e as instruções para testar o experimento. O artigo e os slides são revisados separadamente. Permanecem a confirmação de dados de fabricante e limites pelo material/meio, a obtenção de dinâmica experimental específica, a avaliação das condições ambientais originais e a negociação do recorte com o professor. O artigo deve distinguir resultados publicados, pontos digitalizados, hipóteses e observações sintéticas.
