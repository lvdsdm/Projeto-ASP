"""Catálogo compartilhado pelo painel e pela simulação, sem dependências de cálculo."""
CENARIOS = {
    'DIA_TIPICO': {'nome': 'Dia típico — equipamento saudável', 'perfil': 'tipico', 'falha': 'nenhuma', 'ambiente_extra': 0.},
    'CALOR_EXTREMO': {'nome': 'Ambiente +8 °C — equipamento saudável', 'perfil': 'tipico', 'falha': 'nenhuma', 'ambiente_extra': 8.},
    'CARGA_ELEVADA': {'nome': 'Carga elevada — equipamento saudável', 'perfil': 'elevado', 'falha': 'nenhuma', 'ambiente_extra': 0.},
    'CONTATO_DEGRADADO': {'nome': 'Degradação de contato a partir das 10 h', 'perfil': 'elevado', 'falha': 'contato', 'ambiente_extra': 0.},
    'DISSIPACAO_REDUZIDA': {'nome': 'Dissipação reduzida a partir das 10 h', 'perfil': 'elevado', 'falha': 'dissipacao', 'ambiente_extra': 0.},
    'SOBRECARGA_ISOLADA': {'nome': 'Sobrecorrente de 110% — ensaio isolado saudável', 'perfil': 'isolado', 'falha': 'nenhuma', 'ambiente_extra': 0.},
}
