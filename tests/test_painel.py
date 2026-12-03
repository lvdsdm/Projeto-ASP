import unittest
from caminhos import BASE,RESULTADOS
from streamlit.testing.v1 import AppTest

class PainelTests(unittest.TestCase):
    def test_cenarios_abas_e_controles_sem_excecoes(self):
        if not (RESULTADOS/'resumo_execucao.json').exists():
            self.skipTest('Gere os resultados antes de testar a interface.')
        app=AppTest.from_file(str(BASE/'painel_disjuntor.py'),default_timeout=60)
        app.run(timeout=60)
        self.assertFalse(app.exception)
        self.assertEqual(len(app.tabs),5)
        for codigo in ['DIA_TIPICO','CALOR_EXTREMO','CARGA_ELEVADA','CONTATO_DEGRADADO','DISSIPACAO_REDUZIDA','SOBRECARGA_ISOLADA']:
            app.selectbox[0].set_value(codigo).run(timeout=60)
            self.assertFalse(app.exception,msg=codigo)
        app.sidebar.slider[0].set_value(8.).run(timeout=60)
        self.assertFalse(app.exception)
        app.sidebar.slider[1].set_value(2).run(timeout=60)
        self.assertFalse(app.exception)
        app.selectbox[1].set_value('elevado').run(timeout=60)
        self.assertFalse(app.exception)
        app.selectbox[2].set_value('DISSIPACAO_REDUZIDA').run(timeout=60)
        self.assertFalse(app.exception)

if __name__=='__main__':unittest.main()
