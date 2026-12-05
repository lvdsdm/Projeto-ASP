import unittest
import numpy as np
import pandas as pd
from disjuntor_termico import passo_termico,DetectorResiduo,prever_serie
from calibrar_modelo import calibrar
from equipamento_simulado import CurvasExperimentais,simular_equipamento
from caminhos import configuracao
from rede_hospedeira import criar_rede
from gemeo_dt_disjuntor import entradas_isoladas
import pandapower as pp

class TermicaTests(unittest.TestCase):
    def test_degrau_atinge_63_porcento_em_uma_constante(self):
        t=passo_termico(20,100,45,45)
        self.assertAlmostEqual((t-20)/80,1-np.exp(-1),places=12)

    def test_resfriamento_nao_ultrapassa_equilibrio(self):
        t=100
        for _ in range(100):
            anterior=t;t=passo_termico(t,25,5,45)
            self.assertGreaterEqual(t,25);self.assertLess(t,anterior)

    def test_detector_exige_persistencia_e_reinicia(self):
        d=DetectorResiduo(5,3)
        flags=[d.atualizar(30,x)['alerta_degradacao'] for x in [36,36,36,30,36,36]]
        self.assertEqual(flags,[False,False,True,False,False,False])

    def test_detector_nao_sinaliza_aquecimento_previsto(self):
        d=DetectorResiduo(5,3)
        for t in [30,40,60,80,100]:self.assertFalse(d.atualizar(t,t+.5)['alerta_degradacao'])

    def test_entradas_invalidas_nao_geram_resultado_silencioso(self):
        with self.assertRaises(ValueError):passo_termico(20,100,5,0)
        with self.assertRaises(ValueError):DetectorResiduo(0,3)
        with self.assertRaises(ValueError):DetectorResiduo().atualizar(30,float('nan'))

class DadosTests(unittest.TestCase):
    def test_avaliacao_reservada_e_dentro_da_incerteza_de_digitalizacao(self):
        resumo,tab=calibrar(salvar=False)
        saudavel=tab[tab.condicao=='saudavel']
        treino=set(saudavel.loc[saudavel.uso=='ajuste','corrente_A'])
        teste=set(saudavel.loc[saudavel.uso=='avaliacao','corrente_A'])
        self.assertTrue(teste);self.assertFalse(treino & teste)
        self.assertLess(resumo['metricas'][1]['rmse_C'],1.)

    def test_curva_degradada_nao_e_extrapolada(self):
        curvas=CurvasExperimentais()
        with self.assertRaises(ValueError):curvas.elevacao(800,'degradado')

    def test_falha_nao_altera_passado_e_resposta_e_continua_no_inicio(self):
        cfg=configuracao();entradas=entradas_isoladas(5,800)
        entradas['corrente_A']=500.
        sadio=simular_equipamento(entradas,'nenhuma',10,54,.5,42)
        falho=simular_equipamento(entradas,'contato',10,54,.5,42)
        np.testing.assert_array_equal(sadio.temperatura_observada_C[entradas.hora<=10],falho.temperatura_observada_C[entradas.hora<=10])
        self.assertGreater(falho.temperatura_observada_C.iloc[-1],sadio.temperatura_observada_C.iloc[-1]+5)

    def test_ruido_reproduzivel(self):
        e=entradas_isoladas(5,800)
        a=simular_equipamento(e,'nenhuma',10,54,.5,42)
        b=simular_equipamento(e,'nenhuma',10,54,.5,42)
        np.testing.assert_array_equal(a.temperatura_observada_C,b.temperatura_observada_C)

class RedeTests(unittest.TestCase):
    def test_variante_preserva_tensao_pu_e_escala_corrente_fisica(self):
        oficial=criar_rede();variante=criar_rede('equivalente_11kV')
        for net in [oficial,variante]:pp.runpp(net,numba=False)
        np.testing.assert_allclose(oficial.res_bus.vm_pu,variante.res_bus.vm_pu,atol=1e-9,rtol=0)
        self.assertAlmostEqual(variante.res_line.i_from_ka.iloc[1]/oficial.res_line.i_from_ka.iloc[1],13.8/11,places=9)
        self.assertEqual(float(variante.bus.vn_kv.iloc[2]),11.)

if __name__=='__main__':unittest.main()
