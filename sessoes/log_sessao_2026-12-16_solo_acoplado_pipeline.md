# Sessao: solo acoplado, superficies derivadas, pipeline de um comando, toolchain e plausibilidade

Pedido: "Faca do 1 ao 6 e use dados de conhecimento geral para decisoes".
Branch `cpp-fase1`; ponto de partida `f6db551`. Nenhum caso, rodada, `processor*`
ou D93 existente foi alterado; todos os casos abaixo sao novos e ficam em
`workspace/d101_cad_e4/` (nao versionado).

Convencao: **fato** = medido nesta sessao; **hipotese** = conhecimento geral, nao
verificado contra fonte.

## 1. CFD com o solo acoplado (item 1)

- Caso de malha: `workspace/d101_cad_e4/snappy_construcao_solo/` (copia do caso de
  malha do sotao; `terreno_grama` dividido por `topoSet` + `createPatch` em faixas
  de rua 7 m e calcada 2,5 m, valores de `parametros.json`). `checkMesh` OK.
  Faces: terreno_grama 4645, rua_asfalto 424, calcada 213. Areas: 22374,583,
  828,512 e 430,922 m2 (total 23634,0). Diferem das nominais (728 e 520 m2) por
  causa das pegadas STL que ja existiam na malha (fato).
- Codigo: `execucao/prepara_solo_cad.py`, `termica/adiciona_solo.py`,
  `execucao/remapeia_campos_malha.py` (multi-origem, `tolerante`),
  `execucao/prepara_vento_congelado.py --remapa-tolerante`.
- O vento congelado tem `nut` com `nutkWallFunction` nas pegadas e
  `atmNutkWallFunction` em `terreno_grama`; o remapeamento tolerante usa o bloco
  da origem majoritaria e avisa no stderr (fato).
- Rodadas (8 processos MPI cada, no mesmo no):
  - A (`..._solo_vento_congelado`, solarLoad A = 2229,78): jobs 7811875 (1 h 05 min
    51 s) + 7811876 (reconstrucao afterok, 10 min 36 s). 0 -> 86400 s.
  - B (`..._solo_A1230_vento_congelado`, A = 1230): jobs 7812102 (1 h 06 min 45 s) +
    7812103 (10 min 24 s). Criada por
    `execucao/pipeline_um_comando.py ... --sem-solo --solar-a 1230`.
- Bibliotecas: `workspace/bibliotecas_microclima_solo/`, sha256
  `libmicroclimaZonas.so` 71973a264236063f1938bd17ee42f7eaf261915e309718a3191f2c81111b9f60,
  `libmicroclimaAcoplamentoEsparso.so`
  3df62d9830a1ce93d26a8a5e80f21c7ae171c1736a64ccd6e79ae63f80dfea5a,
  `libmicroclimaControlePasso.so`
  862084ebc2bca2bfdcdca6f3a0b69e0c6adf539d4ba9de1b0a51bcfa4807bd54.

### Resultados (picos por ID D101, tempo fisico 0-86400 s)

Referencia: rodada do sotao sem solo (`snappy_construcao_sotao_vento_congelado`,
A = 2229,78). Efeito do solo = A menos referencia; efeito de A = B menos A.

| ID D101 | pico ref [C] | pico A c/ solo [C] | efeito do solo (pico) | pico B (A=1230) [C] | B vs A (pico) |
|---|---|---|---|---|---|
| zona:a/sotao/unico | 49,43 | 49,30 | -0,13 K (-0,27 %) | 38,44 | -10,86 K (-22,0 %) |
| zona:b/sotao/unico | 51,10 | 51,01 | -0,10 K (-0,19 %) | 39,73 | -11,28 K (-22,1 %) |
| zona:c/sotao/unico | 49,55 | 49,39 | -0,16 K (-0,32 %) | 38,41 | -10,98 K (-22,2 %) |
| zona:a/terreo/sudoeste | 27,87 | 27,97 | +0,10 K (+0,37 %) | 24,57 | -3,40 K (-12,2 %) |
| zona:c/superior/sudoeste | 29,38 | 29,48 | +0,10 K (+0,35 %) | 25,42 | -4,06 K (-13,8 %) |
| zona:d/terreo/sudoeste | 37,37 | 37,48 | +0,11 K (+0,28 %) | 29,97 | -7,51 K (-20,0 %) |

(Tabela completa das 26 zonas: `plausibilidade_solo_A2230.json` e
`plausibilidade_solo_A1230_vs_A2230.json`, em `workspace/d101_cad_e4/`.) Fato: o
efeito do solo sobre o pico das zonas e <= 0,9 % (|dif| <= 0,22 K);
o efeito de A sobre o pico e de -8,7 a -22,2 %.

Superficie do solo (face externa, pico / media, em C):

| ID D101 | A = 2229,78 | A = 1230 | B vs A (pico) |
|---|---|---|---|
| zona:solo/calcada/unico | 77,75 / 41,58 | 52,89 / 32,28 | -32,0 % |
| zona:solo/rua-asfalto/unico | 104,77 / 51,32 | 69,39 / 38,19 | -33,8 % |
| zona:solo/terreno-grama/unico | 99,42 / 49,32 | 66,17 / 37,00 | -33,4 % |

O ar das zonas do solo fica em 20 C (293,15 K): e o reservatorio, por construcao.

## 2. Superficies derivadas da arquitetura (item 2)

`termica/superficies_da_arquitetura.py` (`deriva(arquitetura, opcoes)`) gera
parede, janela, telhado, piso_solo e parede_enterrada por casa e zona; pesos por
area. Integrado a `composicao_termica.py` por `superficies: {derivar, acrescentar}`
(retrocompativel: lista continua valendo); schema atualizado. Hipoteses: janela =
20 % da parede, planta retangular, solo na cota 0. **Nao** foi conferido contra as
areas do contrato E4 (pendencia).

## 3. Pipeline de um comando (item 3)

`execucao/pipeline_um_comando.py`: pre-voo (referencia e malha existem, malha sem
`processor*`, destinos inexistentes, 3 `.so`, composicao valida, OpenFOAM e
`sbatch`), depois solo -> vento congelado -> (`--solar-a`) -> submissao; grava
`pipeline_um_comando.json`. `--simular` nao submete. Verificado com a rodada B real.

## 4. Toolchain (item 4)

`microclimaQuarteiraoCpp/execucao/verifica_toolchains.sh [SAIDA]`: cmake + ctest em
GCC 8.5.0 (`/usr/bin/g++`) e GCC 13.2 (v2606); `wmake libso` das 3 bibliotecas.
Resultado: ctest 8/8 nos dois; libs reconstruidas com sha256 **identico** aos de
`workspace/bibliotecas_microclima_solo` (reproducivel bit a bit). A pendencia
original (`std::chars_format` no GCC 8.5) ja estava resolvida (`formataDouble`
usa `to_chars` quando `__cpp_lib_to_chars >= 201611L`; caminho portavel
caso contrario; paridade byte a byte com o oraculo Python em 10 293 valores).
Avisos `-Wdangling-reference` do GCC 13 em `saida_json.cpp:451,456`: hipotese de
falso positivo, nao investigado. Dois erros do script corrigidos: caminho absoluto
do `ativar` e `set --` (o bashrc do OpenFOAM le `$1`).

## 5. Plausibilidade fisica (item 5)

`verificacao/termica/valida_plausibilidade_fisica.py` (+ 4 testes). Criterios:
finito, faixa_superficie (<= 358 K, aviso), residuo, condicao_inicial, amplitude,
sotao_vs_topo, defasagem, solo_asfalto, limites_do_ar. Saida 1 so em falha.

Achado (fato): `faixa_superficie` acusa telhado a **124,2 C** (A) e 85,7 C (B);
solo a 105 C (A) e 69 C (B). Causa verificada no codigo: `solarCalculator.C:313`,
`directSolarRad = A / exp(B / sin(beta))`; com B = 0,142 e A = 2229,78 da
1934 W/m2 no zenite, acima da constante solar (1361). O valor veio do tutorial
`simpleCarSolarPanel`. Os tutoriais `externalSolarLoad` e `solarBeamWithTrees`
usam A = 500. A = 1230 e hipotese (memoria da tabela ASHRAE de ceu claro).

Criterio `solo_asfalto` (asfalto > concreto > grama): **aviso nas duas rodadas**.
Em A: asfalto 104,8 > grama 99,4 > calcada 77,8 (calcada/concreto nao e a maior).
Em B: 69,4 / 66,2 / 52,9. Hipotese: sem evapotranspiracao e sem massa termica
diferenciada (a literatura da grama a 10-20 K abaixo do asfalto), e alfa da grama
(0,78) maior que a do concreto (0,60) no catalogo.

## 6. Decisoes de autor (todas hipoteses; identificadores temporarios)

Nada foi consolidado em `DECISOES.md`.

| Identificador | Decisao adotada | Base |
|---|---|---|
| `PENDENTE-d101-irradiancia-fairweather-A` | usar A = 1230 nas proximas rodadas; padrao antigo (2229,78) nao alterado | fato (codigo) + hipotese (valor) |
| `PENDENTE-d101-modelo-termico-solo` | reservatorio a T profunda constante, 1 zona por tipo de superficie | hipotese |
| `PENDENTE-d101-temperatura-solo-profundo` | 293,15 K | hipotese (media anual aprox.) |
| `PENDENTE-d101-materiais-solo` | grama 0,78/0,95; asfalto 0,85/0,93; concreto 0,60/0,90 (alfa/epsilon) | hipotese; a ordem grama > concreto contradiz a literatura de T superficial |
| `PENDENTE-d101-superficies-derivadas` | janela 20 %, planta retangular, solo na cota 0 | hipotese |
| `PENDENTE-d101-sotao-ach-forro` | manter ACH 1 e forro R 0,114 no CFD; faixa de literatura 2-10 ACH | sensibilidade abaixo |
| `PENDENTE-d101-telhado-cad-v4` | manter a abordagem geometrica (67 faces, 69,0 m2, 14,77 % da classe B) | decisao nao tomada |

Sensibilidade do sotao (`verificacao/termica/sensibilidade_sotao.py`, forcante
sintetica T_ar 27 C +/- 5 K, G_max 900 W/m2; subestima o pico CFD em ~13 K, so as
diferencas entre variantes valem). Pico do sotao / media / pico do ultimo andar, C:

| Variante | h=12: pico | media | topo | h=3: pico | media | topo |
|---|---|---|---|---|---|---|
| base ACH 1, forro R 0,114 | 33,0 | 27,8 | 26,9 | 36,6 | 28,6 | 26,4 |
| ACH 2 | 32,9 | 27,8 | 26,9 | 36,4 | 28,5 | 26,4 |
| ACH 5 | 32,8 | 27,7 | 27,0 | 35,8 | 28,3 | 26,5 |
| ACH 10 | 32,6 | 27,6 | 27,0 | 35,1 | 28,1 | 26,6 |
| forro R 1,0 | 33,9 | 28,8 | 26,4 | 38,3 | 30,4 | 25,6 |
| forro R 1,0 + ACH 5 | 33,5 | 28,4 | 26,5 | 37,0 | 29,7 | 25,6 |
| forro R 2,5 + ACH 10 | 33,4 | 28,4 | 26,3 | 36,3 | 29,5 | 25,4 |

## Testes e verificacoes

- `verificacao/termica/testa_*.py` e `geometria/testa_*.py` sem argumentos: todos OK.
  Novos: adiciona_solo (12), superficies_derivadas (10), pipeline_um_comando (6),
  plausibilidade_fisica (4). Quatro scripts exigem argumentos ou ja falhavam:
  `testa_acoplamento_quadrantes`, `testa_gera_quadrantes`, `testa_interrupcao_real`
  (pedem CASO) e `testa_gravacao_glue_cpp` (`IndexError`, anterior a esta sessao,
  nao investigado).
- ctest 8/8 em GCC 8.5.0 e 13.2 (`verifica_toolchains.sh`).
- `jsonschema` 2.6.0 so valida draft 4: o schema (draft-07) **nao** foi validado
  formalmente (limitacao anterior).
- Arquivos `testa_superficies_derivadas.py` e `sensibilidade_sotao.py` foram
  criados por heredoc de shell (desvio de processo; conteudo conferido).

## Artefatos (workspace, nao versionados)

- `workspace/d101_cad_e4/graficos_solo_A2230/`, `graficos_solo_A1230/`:
  `zonas_todas.png/csv`, `zonas_resumo.csv` (ar das 26 zonas) e `solo_superficie.*`.
- `workspace/d101_cad_e4/graficos_solo_comparacao/solo_superficie.png/csv`
  (superficie do solo A x B; script `termica/grafico_temperaturas_solo.py`).
- `workspace/d101_cad_e4/plausibilidade_solo_A2230.json`,
  `plausibilidade_solo_A1230.json`, `plausibilidade_solo_A1230_vs_A2230.json`.
- **Nao ha video** das rodadas com solo (nao gerados nesta sessao).

## Pendencias

1. Decidir A do `fairWeather` (fonte ASHRAE) e propagar a `termica/prepara_caso_externo.py:248`,
   `termica/condicoes_teste_15h.json` e `verificacao/ambiente/tutoriais_v2606.md:91`.
2. Solo sem evapotranspiracao nem massa termica diferenciada: grama a 66-99 C e
   irreal; exige modelo de solo proprio (autor).
3. Eixo de tempo transiente vs hora local nao verificado (`startTime 5`).
4. Derivacao de superficies nao conferida contra as areas do contrato E4.
5. Glue C++ nao testado em composicao com solo; rugosidade do asfalto nao diferenciada.
6. Sem videos das rodadas com solo; validacao contra medicao inexistente.
7. Se um dia `TIMEOUT`: `submete_termico_adaptativo.sh --retomar` com
   `MQC_BIBLIOTECAS` apontando para as bibliotecas do solo.
