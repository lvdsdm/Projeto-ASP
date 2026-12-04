"""Entrada comum para Windows e Linux; usa apenas a biblioteca padrão."""
import argparse
import importlib.metadata
import os
from pathlib import Path
import socket
import subprocess
import sys
import venv

BASE = Path(__file__).resolve().parent
MODULOS = ('pandapower', 'numpy', 'pandas', 'scipy', 'streamlit', 'plotly', 'pdfplumber')


def python_ambiente(base=BASE, plataforma=os.name):
    return base / '.venv' / ('Scripts/python.exe' if plataforma == 'nt' else 'bin/python')


def executar(python, argumentos):
    subprocess.run([str(python), '-X', 'utf8', *argumentos], cwd=BASE, check=True)


def preparar_ambiente(reinstalar=False):
    python = python_ambiente()
    if not python.exists():
        print('Primeira execução: criando o ambiente .venv nesta pasta...', flush=True)
        try:
            venv.EnvBuilder(with_pip=True).create(BASE / '.venv')
        except (OSError, subprocess.SubprocessError) as erro:
            raise RuntimeError('Não foi possível criar .venv. No Linux, instale o pacote '
                               'python3-venv da sua distribuição e tente novamente.') from erro
    # Verificar instalação sem carregar o solver elétrico antes de abrir resultados salvos.
    verificacao = 'import importlib.metadata as m; ' + '; '.join(f'm.version({nome!r})' for nome in MODULOS)
    instalado = subprocess.run([str(python), '-c', verificacao], cwd=BASE,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
    if not instalado or reinstalar:
        arquivo = BASE / 'requirements-lock.txt'
        if not arquivo.exists():
            arquivo = BASE / 'requirements.txt'
        print('Instalando dependências em .venv. Esta etapa precisa de internet.', flush=True)
        executar(python, ['-m', 'pip', 'install', '-r', str(arquivo), '--disable-pip-version-check'])
    return python


def porta_livre(preferida=None):
    for porta in ([preferida] if preferida is not None else range(8501, 8511)):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as teste:
            try:
                teste.bind(('127.0.0.1', porta))
                return porta
            except OSError:
                continue
    raise RuntimeError('Porta ocupada. Use --porta com outro número, por exemplo --porta 8512.')


def main(argv=None):
    parser = argparse.ArgumentParser(description='Projeto ASP — painel local no Windows e Linux.')
    parser.add_argument('acao', nargs='?', default='abrir',
                        choices=['abrir', 'instalar', 'recalcular', 'testar'],
                        help='abrir (padrão), instalar, recalcular resultados ou testar')
    parser.add_argument('--nao-abrir', action='store_true', help='não abrir o navegador automaticamente')
    parser.add_argument('--porta', type=int, help='porta local do painel (padrão: primeira livre entre 8501 e 8510)')
    args = parser.parse_args(argv)
    if sys.version_info[:2] not in ((3, 12), (3, 13)):
        parser.error('Use Python 3.12 ou 3.13 para manter compatibilidade com as dependências do estudo.')
    if args.porta is not None and not 1 <= args.porta <= 65535:
        parser.error('--porta deve estar entre 1 e 65535')
    python = preparar_ambiente(reinstalar=args.acao == 'instalar')
    if args.acao == 'instalar':
        print('Ambiente pronto. Execute novamente sem "instalar" para abrir o painel.')
        return 0
    if args.acao == 'testar':
        executar(python, ['-m', 'unittest', 'discover', '-s', 'tests', '-v'])
        return 0
    if args.acao == 'recalcular' or not (BASE / 'resultados/resumo_execucao.json').exists():
        executar(python, [str(BASE / 'gemeo_dt_disjuntor.py')])
    if args.acao == 'recalcular':
        print('Resultados atualizados na pasta resultados.')
        return 0
    porta = porta_livre(args.porta)
    print(f'Painel: http://127.0.0.1:{porta}', flush=True)
    print('Mantenha esta janela aberta. Para encerrar, pressione Ctrl+C.', flush=True)
    executar(python, ['-m', 'streamlit', 'run', str(BASE / 'painel_disjuntor.py'),
                     '--server.address', '127.0.0.1', '--server.port', str(porta),
                     '--server.headless', 'true' if args.nao_abrir else 'false',
                     '--browser.gatherUsageStats', 'false'])
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print('\nPainel encerrado.')
        sys.exit(0)
    except (RuntimeError, OSError, subprocess.CalledProcessError) as erro:
        print(f'Não foi possível concluir: {erro}', file=sys.stderr)
        sys.exit(1)
