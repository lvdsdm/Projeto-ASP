"""Rede oficial preservada e variante de 11 kV equivalente em por unidade."""
from rede_hospedeira_original import criar_rede as criar_rede_oficial

def criar_rede(variante='oficial',capacitor=False):
    net=criar_rede_oficial()
    if variante not in ('oficial','equivalente_11kV'):
        raise ValueError(f'Variante desconhecida: {variante}')
    if variante=='equivalente_11kV':
        # Mantém impedâncias/admitâncias e capacidade em pu da rede de referência.
        # Não representa um levantamento de rede real de 11 kV.
        tensao_antiga=13.8;tensao_nova=11.0
        fator_z=(tensao_nova/tensao_antiga)**2
        buses=net.bus.index[net.bus.vn_kv==tensao_antiga]
        net.bus.loc[buses,'vn_kv']=tensao_nova
        net.bus.loc[buses,'name']=net.bus.loc[buses,'name'].str.replace('13,8','11,0',regex=False)
        net.trafo.loc[:,'vn_lv_kv']=tensao_nova
        linhas=net.line.index[net.line.from_bus.isin(buses) & net.line.to_bus.isin(buses)]
        for coluna in ['r_ohm_per_km','x_ohm_per_km']:
            net.line.loc[linhas,coluna]*=fator_z
        net.line.loc[linhas,'c_nf_per_km']/=fator_z
        net.line.loc[linhas,'max_i_ka']*=tensao_antiga/tensao_nova
        net.shunt.loc[:,'vn_kv']=tensao_nova
        net.name='UEA-4 equivalente em pu, 11 kV (variante didática)'
    else:
        net.name='UEA-4 oficial, 13,8 kV'
    net.shunt.loc[:,'in_service']=bool(capacitor)
    return net
