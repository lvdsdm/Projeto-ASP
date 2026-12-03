"""Conferência elétrica por montagem independente de Ybus e scipy.optimize.root.

Os parâmetros são transcritos do template, sem usar Ybus ou resultados do pandapower.
O transformador T é convertido em pi por eliminação do nó central.
"""
import numpy as np
import pandas as pd
from scipy.optimize import root
import pandapower as pp
from caminhos import RESULTADOS
from rede_hospedeira import criar_rede

def resolver_independente(fator=1.0,capacitor=False):
    sb=100.;f=50.;y=np.zeros((4,4),dtype=complex)
    def ramo(a,b,z,sh):
        ys=1/z
        y[a,a]+=ys+sh;y[b,b]+=ys+sh;y[a,b]-=ys;y[b,a]-=ys
    z_at=(.12+.40j)*40/(138**2/sb)
    sh_at=1j*(2*np.pi*f*9.5e-9*40)*(138**2/sb)/2
    ramo(0,1,z_at,sh_at)
    z_mt=(.40+.35j)*5/(13.8**2/sb)
    sh_mt=1j*(2*np.pi*f*10e-9*5)*(13.8**2/sb)/2
    ramo(2,3,z_mt,sh_mt)
    r=.005*sb/25;zabs=.085*sb/25
    zt=r+1j*np.sqrt(zabs*zabs-r*r)
    ym=(.020-1j*.015)/sb
    zpi=zt+ym*zt*zt/4
    ypi=ym/(2+ym*zt/2)
    ramo(1,2,zpi,ypi)
    if capacitor:y[3,3]+=1j*2/sb
    especificado=np.array([0,0,-(8+3j)*fator/sb,-(6+2.5j)*fator/sb])
    def tensoes(x):return np.r_[1.02+0j,x[3:]*np.exp(1j*x[:3])]
    def residuos(x):
        v=tensoes(x);d=especificado-v*np.conj(y@v)
        return np.r_[d[1:].real,d[1:].imag]
    sol=root(residuos,np.r_[np.zeros(3),np.ones(3)],tol=1e-11)
    if not sol.success or np.max(np.abs(residuos(sol.x)))>1e-8:
        raise RuntimeError('Solução independente não convergiu.')
    v=tensoes(sol.x)
    iat=(v[0]-v[1])/z_at+sh_at*v[0]
    imt=(v[2]-v[3])/z_mt+sh_mt*v[2]
    ith=(v[1]-v[2])/zpi+ypi*v[1]
    itl=(v[2]-v[1])/zpi+ypi*v[2]
    return {'V_B1_pu':abs(v[0]),'V_B2_pu':abs(v[1]),'V_B3_pu':abs(v[2]),'V_B4_pu':abs(v[3]),
      'I_LT_origem_A':abs(iat)*sb*1000/(np.sqrt(3)*138),
      'I_AL_origem_A':abs(imt)*sb*1000/(np.sqrt(3)*13.8),
      'trafo_carreg_pct':max(abs(ith),abs(itl))*sb/25*100,
      'perdas_MW':float((v[0]*np.conj(y@v)[0]).real*sb-14*fator)}

def verificar(salvar=True):
    linhas=[]
    for tag,fator,cap in [('BASE',1.,False),('BASE_CAPACITOR',1.,True),('CARGA_LEVE',.6,False)]:
        net=criar_rede(capacitor=cap);net.load.scaling=fator
        pp.runpp(net,algorithm='nr',numba=False)
        manual=resolver_independente(fator,cap)
        auto={f'V_B{k+1}_pu':float(v) for k,v in enumerate(net.res_bus.vm_pu)}
        auto.update(I_LT_origem_A=float(net.res_line.i_from_ka.iloc[0]*1000),I_AL_origem_A=float(net.res_line.i_from_ka.iloc[1]*1000),
           trafo_carreg_pct=float(net.res_trafo.loading_percent.iloc[0]),perdas_MW=float(net.res_line.pl_mw.sum()+net.res_trafo.pl_mw.sum()))
        for nome,valor in manual.items():
            erro=abs(auto[nome]-valor)
            linhas.append(dict(caso=tag,grandeza=nome,pandapower=auto[nome],solucao_independente=float(valor),
               erro_absoluto=float(erro),erro_relativo_pct=float(erro/max(abs(valor),1e-12)*100),
               atende_tolerancia=bool(erro/max(abs(valor),1e-12)<.001)))
    tabela=pd.DataFrame(linhas)
    if salvar:
        RESULTADOS.mkdir(exist_ok=True);tabela.to_csv(RESULTADOS/'verificacao_eletrica.csv',index=False)
    return tabela

if __name__=='__main__':
    tab=verificar();print(tab.to_string(index=False))
    if not tab.atende_tolerancia.all():raise SystemExit('Conferência elétrica fora da tolerância de estudo de 0,1%.')
