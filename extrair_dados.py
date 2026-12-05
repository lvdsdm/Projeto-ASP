"""Reproduz a digitalização vetorial da Figura 4-4 da cópia local da dissertação.

Requer pdfplumber. A grade e os eixos são documentados em dados/fontes.json.
Não transcreve rótulos deslocados nem cria pontos além do traçado disponível.
"""
import csv,json,statistics,hashlib
import pdfplumber
from caminhos import BASE,DADOS

SERIES=[('saudavel',22.6,(.745,.294,.282)),('envelhecido',29.7,(.29,.494,.733)),('degradado',33.,(.439,.188,.627))]

def extrair(salvar=True):
    pdf=BASE/'referencias/OReilly_2016.pdf'
    if not pdf.exists():
        fonte=json.loads((DADOS/'fontes.json').read_text(encoding='utf-8'))
        raise FileNotFoundError(
            f"Para repetir a extração, baixe {fonte['url_copia_publica']} e salve em {pdf}. "
            'O estudo e o painel usam o CSV já incluído e não exigem esse download.')
    rows=[]
    with pdfplumber.open(pdf) as doc:
        page=doc.pages[63]
        for nome,r,cor in SERIES:
            for corrente in [0,150,300,450,600,750,900]:
                x=129.6+(416.88-129.6)*corrente/900
                pontos=[(262.8-y)/1.143 for curva in page.curves
                  if isinstance(curva['stroking_color'],(tuple,list)) and tuple(curva['stroking_color'])==cor
                  for px,y in curva['pts'] if abs(px-x)<.4]
                if len(pontos)<2:continue
                rows.append(dict(condicao=nome,corrente_A=corrente,temperatura_terminal_C=round(statistics.median(pontos),2),
                    resistencia_contato_uohm=r,origem='literatura_digitalizada',pagina_pdf=64,pagina_impressa=51,
                    figura='4-4',incerteza_digitalizacao_C=1.,
                    uso=('ajuste' if corrente in [0,300,600,900] else 'avaliacao') if nome=='saudavel' else 'avaliacao_degradacao'))
    if len(rows)!=20:raise RuntimeError(f'Extração inesperada: {len(rows)} pontos. Confira o PDF e o parser antes de substituir os dados.')
    if salvar:
        with (DADOS/'ensaios_actom.csv').open('w',newline='',encoding='utf-8') as stream:
            writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
        fonte=json.loads((DADOS/'fontes.json').read_text(encoding='utf-8'))
        fonte['cores_curvas_rgb']={nome:list(cor) for nome,r,cor in SERIES}
        fonte['sha256_pdf']=hashlib.sha256(pdf.read_bytes()).hexdigest()
        (DADOS/'fontes.json').write_text(json.dumps(fonte,ensure_ascii=False,indent=2),encoding='utf-8')
    return rows

if __name__=='__main__':
    rows=extrair();print(f'{len(rows)} pontos digitalizados em dados/ensaios_actom.csv. Execute o pipeline para atualizar os resultados.')
