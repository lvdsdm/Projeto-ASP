from pathlib import Path
import socket
import subprocess
import unittest
from unittest.mock import patch
import iniciar


class InicializadorTests(unittest.TestCase):
    def test_caminhos_windows_e_linux(self):
        base = Path('/projeto com espaços')
        self.assertEqual(iniciar.python_ambiente(base, 'nt'), base / '.venv/Scripts/python.exe')
        self.assertEqual(iniciar.python_ambiente(base, 'posix'), base / '.venv/bin/python')

    def test_porta_ocupada_produz_erro_claro(self):
        with socket.socket() as ocupada:
            ocupada.bind(('127.0.0.1', 0))
            ocupada.listen()
            with self.assertRaisesRegex(RuntimeError, 'Porta ocupada'):
                iniciar.porta_livre(ocupada.getsockname()[1])

    @patch('iniciar.subprocess.run')
    def test_falha_do_subprocesso_nao_e_silenciosa(self, run):
        run.side_effect = subprocess.CalledProcessError(3, ['python'])
        with self.assertRaises(subprocess.CalledProcessError):
            iniciar.executar(Path('python com espaços.exe'), ['-m', 'unittest'])
        self.assertEqual(run.call_args.args[0][0], 'python com espaços.exe')
        self.assertTrue(run.call_args.kwargs['check'])

    @patch('iniciar.porta_livre', return_value=8512)
    @patch('iniciar.executar')
    @patch('iniciar.preparar_ambiente', return_value=Path('python'))
    def test_abrir_mantem_servidor_local_e_encaminha_opcoes(self, preparar, executar, porta):
        self.assertEqual(iniciar.main(['abrir', '--nao-abrir', '--porta', '8512']), 0)
        args = executar.call_args.args[1]
        self.assertEqual(args[args.index('--server.address') + 1], '127.0.0.1')
        self.assertEqual(args[args.index('--server.port') + 1], '8512')
        self.assertEqual(args[args.index('--server.headless') + 1], 'true')


if __name__ == '__main__':
    unittest.main()
