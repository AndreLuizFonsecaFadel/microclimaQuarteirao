# Sessao 2026-12-09 a 2026-12-14 — superficie por zona por construcao (opcao 2) e fechamento do F11

Frentes: `F11-pipeline-d101-snappy-gmsh` (fechamento) e
`PENDENTE-d101-superficie-zona-por-construcao` (novo, nao consolidado; so o
integrador leva a `DECISOES.md`). D93 e casos/resultados existentes nao foram tocados.

## 1. Pedidos do usuario nesta sessao

1. Video mp4 da vista isometrica (planos z = 1,5 e 4,5 m) e, depois, com linhas de corrente.
2. Sementes das linhas de corrente uniformes na entrada do ar, nos dois planos.
3. Implementar a opcao 2 (um patch por superficie e zona, a zona vem da construcao)
   e testa-la na malha snappy com o escoamento externo congelado (t = 36000 s).
4. Comparar por ID D101; status de jobs; localizacao de videos/PNGs.

## 2. Videos (fatos)

- `geometria/gera_vista_isometrica_planos.py`: `--sequencia`, `--passo`, `--fim`,
  `--particao I/N`, `--sem-linhas`. Linhas de corrente do vetor horizontal
  (grade de 0,25 m, `ResampleToImage` + `StreamTracerWithCustomSource`),
  semeadas por um segmento perpendicular ao vento rente a borda de montante da
  janela, espacamento 1,5 m, integracao so a favor do vento. Direcao do vento
  lida de `caso_janelas.json` (`direcao_de_graus` = de onde vem).
- `execucao/video_isometrica_planos.slurm`: quadros em `<destino>_quadros/`.
- Primeira versao do mp4 saiu sem linhas (erro meu); a segunda semeou em grade de
  10 m e concentrou as linhas nas bordas (hipotese: convergencia nas bordas da
  janela); mantida como `obsoleto_linhas_grade_24h.mp4`.
- Final: `workspace/d101_cad_e4/snappy/resultados_planos/vista_isometrica_planos_linhas_24h.mp4`
  (job 7787627, 4 min 23 s; 1920x1080, 300 quadros, 150 s a 2 fps). Conferi a
  distribuicao das sementes so no quadro t = 36000 s, nao nos 300.

## 3. Opcao 2 — o que foi feito

Problema medido (metodo geometrico, malha v3): 630 faces de classe A,
643,19 m²; 60 faces (9,5 %) cruzam quadrantes; 15,44 m² (2,40 %) atribuidos fora da
zona dona.

- CAD: `gera_cad_e4_salome.py` tambem grava `faces_vizinhos.json`
  (`geometria/cad_salome_e4/artefatos/`, md5 `e0bbba0eec23fa4d3204a9add9dfbc9f`). BREP
  inalterado: sha256 `b7922d23bf56f9a2e8b1c2c25299c8…`.
- Dono da face por topologia BREP: `geometria/malhas_cad_e4/dono_da_face.py`;
  `exporta_superficies_externas.py` (env `SALOME_E4_VIZINHOS`; caminho legado byte-identico).
- Superficies `workspace/malhas_cad_e4/superficies_v3`: 106 STL (80 de zona, 26 de
  cobertura), 1110,68 m² conservados.
- Malha `snappy_e4_externo_v3` (job 7787257): 98.125 celulas, 114 patches de contorno.
  Mesmo conjunto (celula dona, pontos) de todas as faces que a v2; deslocamento
  maximo de pontos 1,38e-5 m; `checkMesh` com a mesma unica falha (3562 celulas
  concavas). md5 de `points`: v2 `4cdb09034b81…`, v3 `47a87ebce099…`.
- C++: linha de contrato `pesos <patch> w0 w1 w2 w3`; `zonasTermicas.C` usa pesos
  declarados quando o patch esta no contrato. Suite **8/8** em GCC 13.2 e GCC 8.5.
- Python: `gera_quadrantes.py` (pesos one-hot por patch de zona, `_empena`),
  `adapta_quadrantes_cad.py::valida_vinculos`, `external_coupled_*`,
  `gera_contrato_cpp.py`, `prepara_cad_e4.py` (`expande_patches`, `expande_medias`),
  `remapeia_campos_malha.py`, `prepara_vento_congelado.py --caso-malha`,
  `restaura_precisao`, `MQC_BIBLIOTECAS` em submissao/slurm.
- Contrato do caso: 410 linhas, 80 de `pesos`; area por casa identica a legada (A 250,1738,
  B 250,1738, C 376,1738, D 234,0 m²; 0,000 %).

Classes: A (80 faces de zona + 16 `casa_C_parede_*_terreo`) por construcao;
B (`cobertura:*`: 16 empenas, 9 telhado, 1 laje) mantem pesos geometricos via patches
`__cobertura`, com componentes `_empena`. **Limite declarado:** nessa classe a
localizacao espacial dentro do patch se perde (hipotese, nao medida); casa D nao tem face
`__cobertura`; continuam 4 slots de zona.

### Transferencia do vento (v2 -> v3)

`remapeia_campos_malha.py` pareia faces por (dona, pontos ordenados), aborta se nao
for bijecao. Verificado de forma independente em t = 36000 s: U, p, p_rgh, phi, k,
epsilon, nut, alphat, 0 divergencias em ~38 mil comparacoes por face.

### Erros e correcoes

| Erro | Causa (fato) | Correcao |
|---|---|---|
| `decomposePar`: "Size 4 is not equal to the expected length 2" em `0/alphat` (smoke 1, job 7787322) | remap nao tratava listas curtas em linha `N(a b c)` | parser trata as duas formas |
| smoke 2 (7787348) falhou em 1 min 27 s | `surfaceFieldValue media_casa_A_parede_norte` apontava para patch inexistente | `expande_medias` |
| limitador "parametros inconsistentes" | `foamDictionary -set` arredonda `maxDeltaT` a 6 digitos | `restaura_precisao` |
| job 7787490 (24 h) falhou em 17 s | caso preparado **antes** da correcao do remap; `decomposePar` quebrou em `0/alphat` | caso novo `..._v2` (job 7787721); caso falho preservado |

## 4. Execucao (todos com 8 processos MPI, 8 `processor*`, `case.foam` presente)

| Job | Caso | Estado | Duracao |
|---|---|---|---|
| 7787373 / 7787374 | smoke 2880 s por construcao | COMPLETED | 8 min 16 s / 1 min 15 s |
| 7787439 / 7787440 | `snappy_vento_congelado_legado` (pesos geometricos, malha v2) | COMPLETED | 58 min 59 s / 10 min 8 s |
| 7787721 / 7787722 | `snappy_construcao_vento_congelado_v2` (por construcao, malha v3) | COMPLETED | 1 h 12 min 30 s / 10 min 25 s |
| 7782905 / 7782906 / 7782910 / 7782911 | Gmsh 24 h acoplado, reconstrucao, videos | COMPLETED | 31 h 37 min / 10 min / 1 h 15 min / 24 min |

Smoke: 562 trocas, sem erro "face sem componente". Casos congelados: 4276 passos
termicos cada, `modelo_turbulencia_no_log` = kEpsilon, Courant e bounding nao se
aplicam (vento congelado, sem passo do solver de escoamento).
Nao foi usado `--comparar` (exige hashes iguais de malha, `0/T` e campos; falso entre v2 e v3).

### Por que o Gmsh demorou (fatos medidos)

| | Snappy | Gmsh |
|---|---|---|
| celulas | 98.125 (94.011 hex, 4.054 poliedros, 60 prismas) | 94.478 tetraedros |
| aresta min/max | 0,485 / 8,0 m | 0,2 / 14,3 m |
| volume minimo | 0,536 m³ | 0,0094 m³ |
| Courant medio / maximo | 0,142 / 0,95 | 0,0175 / 0,955 |
| `deltaT` | ~1,7–1,9 s | ~0,107 s |
| passos de solver | 396.602 (40.547 s de relogio) | 812.871 (113.805 s) |

Custo por passo ~0,10 s (snappy) contra ~0,14 s (Gmsh). **Hipotese (nao verificada):**
as celulas pequenas da malha tetraedrica ditam o `deltaT` pelo limitador de Courant.

## 5. Comparacoes por ID D101 (`compara_malhas_d101.py`, 300 instantes x 20 zonas, `--fim 86400`)

`compara_malhas_d101.py` ganhou tolerancia a clones `*_empena` sem entidade no
manifesto (ignorados e listados em `componentes_empena_ignorados`; a temperatura da
zona nao depende deles). Os casos de vento congelado nao tem manifesto proprio:
usou-se o do `snappy` (`--manifesto-snappy/--manifesto-gmsh`), pois os IDs D101 das zonas sao os mesmos.

| Comparacao (B − A) | Media abs (K) | % | Max (K) | % | Pior zona / tempo |
|---|---|---|---|---|---|
| Snappy × Gmsh, rodadas novas (`comparacao_novas_24h`) | 0,3067 | 0,1002 | 0,8620 | 0,2760 | `zona:b/terreo/sudoeste`, 45216 s |
| acoplado × congelado-legado (efeito do vento congelado) | 0,2446 | 0,0800 | 0,7676 | 0,2459 | `zona:c/superior/sudeste`, 26208 s |
| acoplado × congelado-por-construcao | 0,2413 | 0,0789 | 0,7710 | 0,2450 | `zona:c/superior/sudoeste`, 45504 s |
| **congelado-legado × congelado-por-construcao (efeito da opcao 2)** | **0,0479** | **0,0156** | **0,2031** | **0,0654** | `zona:c/superior/nordeste`, 25344 s |

- **Determinismo:** `resumo_global.json` das rodadas novas e identico byte a byte ao de F01
  (`comparacao_f01_24h`), md5 `0472e6c7ce8c99ee6bb0212ba51fd1c9`.
- **Efeito isolado da opcao 2:** 0,048 K medios, 5 vezes menor que o do vento congelado
  (0,245 K). Maiores diferencas medias por zona: `c/superior/nordeste` 0,0905 K,
  `c/superior/noroeste` 0,0797 K, `c/superior/sudeste` 0,0684 K, `b/terreo/sudeste` 0,0660 K.
  Amplitude diaria das zonas: 18–21 K.
- Hipotese (nao verificada): o efeito e pequeno porque so 2,40 % da area de classe A
  estava fora da zona dona e a classe B continua geometrica.
- Diagnostico; nao valida a fisica nem a independencia de malha.

## 6. Verificacao

- `python3 verificacao/termica/testa_superficie_zona_construcao.py`: OK (7 testes).
- `testa_adapta_quadrantes_cad.py`, `testa_multizona_quadrantes.py`, `testa_quadrantes_superficie.py`: OK.
- `testa_gera_quadrantes.py` em `snappy` e `snappy_construcao`: OK (20 zonas, areas, volumes).
- `ctest` C++ 8/8 (GCC 13.2; GCC 8.5 verificado ao implementar `pesos`).
- `testa_acoplamento_quadrantes.py` precisa de `comms/casasCoupled/patchFaces`, que os casos nao
  guardam apos a rodada: nao executado (pre-condicao ausente, nao regressao).
- `git diff --check`: limpo.

## 7. Artefatos (nao versionados, em `workspace/`)

- Casos: `d101_cad_e4/{snappy,gmsh,snappy_construcao,snappy_vento_congelado_legado,snappy_construcao_vento_congelado_v2}`;
  falhos preservados: `snappy_construcao_vc_smoke`, `_smoke2`, `snappy_construcao_vento_congelado`.
- Comparacoes: `d101_cad_e4/comparacao_{novas_24h,acoplado_vs_legado,acoplado_vs_construcao,construcao_vs_legado}`.
- Videos/PNG: `snappy|gmsh/resultados_24h/{temperatura.mp4,solar.mp4,temperaturas_internas.png}`,
  `snappy|gmsh/resultados_planos/vento_temperatura_z{1p5,4p5}.mp4`,
  `snappy/resultados_planos/vista_isometrica_planos_{24h,linhas_24h}.mp4`,
  `snappy/resultados_planos/vista_isometrica_planos_t36000.png`. Os casos de vento congelado nao tem video.
- `workspace/bibliotecas_microclima_construcao/` (libs com `pesos`); a pasta de libs
  original nao foi tocada.

## 8. Pendencias

- Classe B (cobertura) ainda geometrica; 4 slots de zona; generalizar para N zonas
  (`PENDENTE-d101-zonas-por-id`).
- Parser do contrato ignora em silencio linha `pesos` malformada (`contrato_texto.cpp`);
  considerar lancar erro.
- `qprimaryRad` no solo, e termica do solo (hoje `fixedValue 293,15`), exigem decisao do autor.
- Manifesto E4 legado ainda tem `interface:a/parede-terreo-q0-q1` (falha em `--gramatica`).
- Frozen `phi` nao conservativo; pontos v3 diferem ate 1,4e-5 m da v2.
- Sem vista isometrica nem videos dos casos congelados e do Gmsh em planos isometricos.
