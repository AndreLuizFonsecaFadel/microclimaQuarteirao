# Consolidacao para retomada por outra IA

## Escopo

Esta sessao consolida fontes, manifestos, scripts, testes e logs produzidos
entre 2026-12-02 e 2026-12-04 para uma entrega versionada. Resultados de CFD,
graficos, PNGs e MP4 permanecem fora do Git nos caminhos `workspace/` citados
pelos logs de cada frente; as fontes que os regeneram entram no repositorio.

## Estado consolidado

- O quadro raiz usa frentes estaveis `F01`--`F10`; `D101` consolida a unica
  decisao de identidade semantica. Nao restou referencia temporaria em estado
  de retomada.
- `geometria/identificadores_e4.py` e a fonte unica para IDs; conserva os IDs
  E4 e aliases de leitura, e aceita poroes, sotoes, corredores e zonas sem
  quantidade predefinida.
- A proxima IA deve ler, nesta ordem: `CLAUDE.md`, `infoParaInteligencia`,
  `DECISOES.md`, o log da frente escolhida e, para C++,
  `microclimaQuarteiraoCpp/infoParaInteligencia`.

## Verificacao executada

Fatos verificados nesta sessao:

- `python3 geometria/testa_identificadores_e4.py`: passou.
- `python3 geometria/valida_arquitetura_e4.py`: passou, 45 entidades internas.
- `python3 geometria/testa_arquitetura_e4.py`: passou.
- `python3 verificacao/termica/testa_adapta_quadrantes_cad.py`: passou,
  quatro testes.
- `ctest` executou e passou o teste Python `rede_multizona`.

Limite conhecido e reproduzivel: a compilacao C++ com GCC 8.5.0 para em
`nucleo/src/saida_json.cpp` porque a biblioteca padrao desse compilador nao
declara `std::chars_format` para `std::to_chars(double)`. Por isso os sete
testes executaveis C++ nao foram gerados. Nenhuma alteracao foi feita no
formatador JSON: ele exige paridade textual byte a byte com `json.dumps`; uma
correcao deve preservar essa propriedade e repetir `ctest` integralmente.

## Pendencias para a proxima sessao

1. Resolver a portabilidade do formatador JSON C++ e executar todos os testes.
2. Conferir os MP4 finais por `ffprobe` (F04).
3. Instrumentar as parcelas por troca antes de tentar o balanco energetico
   completo (F06).
4. Manter a comparacao snappy--Gmsh como diagnostico, nao como validacao
   fisica ou independencia de malha (F03).
