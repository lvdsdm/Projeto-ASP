import unittest
from caminhos import BASE, RESULTADOS
from streamlit.testing.v1 import AppTest


class PainelTests(unittest.TestCase):
    def setUp(self):
        if not (RESULTADOS / 'resumo_execucao.json').exists():
            self.skipTest('Gere os resultados antes de testar a interface.')
        self.app = AppTest.from_file(str(BASE / 'painel_disjuntor.py'), default_timeout=60).run()
        self.assertFalse(self.app.exception)

    def pagina(self, nome):
        self.app.sidebar.radio(key='pagina').set_value(nome).run()
        self.assertFalse(self.app.exception, msg=nome)

    def test_paginas_e_cenarios_sem_excecoes(self):
        for pagina in ['Visão geral', 'Explorar um cenário', 'Comparar cenários',
                       'Dados da literatura', 'Rede elétrica', 'Testar o detector']:
            self.pagina(pagina)
        self.pagina('Explorar um cenário')
        for codigo in ['DIA_TIPICO', 'CALOR_EXTREMO', 'CARGA_ELEVADA',
                       'CONTATO_DEGRADADO', 'DISSIPACAO_REDUZIDA', 'SOBRECARGA_ISOLADA']:
            self.app.selectbox(key='cenario').set_value(codigo).run()
            self.assertFalse(self.app.exception, msg=codigo)
        self.pagina('Rede elétrica')
        self.app.selectbox(key='perfil_rede').set_value('elevado').run()
        self.assertFalse(self.app.exception)
        self.pagina('Testar o detector')
        self.app.selectbox(key='cenario_sensibilidade').set_value('DISSIPACAO_REDUZIDA').run()
        self.assertFalse(self.app.exception)

    def test_exemplo_horario_e_ajustes_mudam_resultado_sem_alterar_csv(self):
        original = (RESULTADOS / 'resultados_disjuntor.csv').read_bytes()
        self.app.button[0].click().run()
        self.assertEqual(self.app.sidebar.radio(key='pagina').value, 'Explorar um cenário')
        self.assertEqual(self.app.metric[4].value, '35 min')
        self.assertTrue(all(m.proto.help for m in self.app.metric))
        self.app.select_slider[0].set_value(9.).run()
        self.assertIn('09:00', self.app.info[-1].value)
        self.app.sidebar.slider(key='limiar').set_value(12.).run()
        self.assertFalse(self.app.exception)
        self.assertNotEqual(self.app.metric[4].value, '35 min')
        self.app.sidebar.slider(key='persistencia').set_value(6).run()
        self.assertFalse(self.app.exception)
        self.app.sidebar.button[0].click().run()
        self.assertEqual(self.app.metric[4].value, '35 min')
        self.assertEqual(original, (RESULTADOS / 'resultados_disjuntor.csv').read_bytes())

    def test_comparacao_reflete_mesmo_detector_e_sem_falha_nao_tem_atraso(self):
        self.pagina('Comparar cenários')
        tabela = self.app.dataframe[0].value
        self.assertEqual(len(tabela), 6)
        self.assertEqual(tabela['Atraso (min)'].dropna().tolist(), [35., 120.])
        self.app.sidebar.slider(key='limiar').set_value(12.).run()
        self.assertFalse(self.app.exception)
        self.assertNotEqual(self.app.dataframe[0].value['Atraso (min)'].dropna().tolist(), [35., 120.])


if __name__ == '__main__':
    unittest.main()
