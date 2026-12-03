from pathlib import Path
import json

BASE = Path(__file__).resolve().parent
DADOS = BASE / 'dados'
RESULTADOS = BASE / 'resultados'

def configuracao():
    with (BASE / 'configuracao.json').open(encoding='utf-8') as stream:
        return json.load(stream)

def salvar_json(nome, valor):
    RESULTADOS.mkdir(exist_ok=True)
    (RESULTADOS / nome).write_text(json.dumps(valor,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
