# Sessao 2026-12-08 -- pipeline D101 snappy x Gmsh e portabilidade GCC 8.5 (F11)

Branch `cpp-fase1`. Estado ao fechar: **C++ concluido; casos D101 preparados,
validados e submetidos; rodadas de 24 h ainda em execucao** (nao cabem numa
sessao interativa: snappy ~10 h45, Gmsh ~20 h20 na F01).

## 1. Frente C++: `std::chars_format` no GCC 8.5

- **Fato:** `std::to_chars(double)` nao existe no GCC 8.5 (`__cpp_lib_to_chars`
  indefinido); existe no GCC 13.2. O erro foi reproduzido antes de mexer.
- Correcao em `nucleo/src/saida_json.cpp` / `saida_json.hpp`: caminho dual.
  `std::to_chars` quando `__cpp_lib_to_chars >= 201611L`; senao
  `formataDoublePortavel` (`snprintf %.*e` com a menor precisao que volta ao
  mesmo double por `strtod`, e teste dos vizinhos +-1 ulp para escolher a
  representacao mais proxima, como faz o Ryu/`to_chars`).
- Oraculo Python `verificacao/termica/gera_referencia_json_cpp.py` estendido
  (potencias de 2 e vizinhos +-1 ulp, p em [-1074, 1023]);
  `testes/dados/referencia_json_doubles.txt` foi de ~4000 para 10.293 linhas.
- `testes/teste_json.cpp`: `testaDoubles` confere tambem o caminho portavel
  contra o oraculo; `testaCaminhosIguais` (100 mil sorteios + 3 vizinhos de cada
  potencia de 2) exige `formataDouble == formataDoublePortavel`.
- **Resultado:** suite completa 8/8 em GCC 8.5.0 e em GCC 13.2; lib
  `openfoam/zonasTermicas` compila por `wmake libso` em copia scratch.
  A lib implantada em `workspace/bibliotecas_microclima` **nao** foi
  sobrescrita (sha256 `libmicroclimaZonas.so` 18a8e53d..., igual a da F01).
- **Fato medido fora do ctest:** 28 M de valores sem divergencia portavel x
  `to_chars`; o vizinho +-1 e necessario em 92 potencias de 2; portavel 7,7
  us/valor contra 0,049 us do `to_chars` (~150x) -> `to_chars` segue padrao em
  GCC >= 11.

## 2. Casos D101

- **Fato:** o preparador falha com `workspace/D93_quadrantes_24h_preparado`
  como MODELO (`0/U` `topo` tem `value nonuniform`). O MODELO da F01 era
  `workspace/D87_termico_mpi_fumaca`; com ele `diff -rq` das bases e dos casos
  contra `termica_cad_e4/base_{snappy,gmsh}_24h` e `rodada24h_{snappy,gmsh}`
  deu **zero diferencas** (preparo byte-identico, salvo saidas de rodada).
- Casos novos (D93 e F01 intocados):
  `workspace/d101_cad_e4/{base_snappy,base_gmsh,snappy,gmsh}`, por
  `execucao/prepara_cad_e4.py workspace/D87_termico_mpi_fumaca MALHA BASE DESTINO --teto-inicial 0.05 --turbulencia-upwind --correcao-limitada`
  (malhas `workspace/malhas_cad_e4/snappy_e4_externo_v2` e
  `workspace/termica_cad_e4/gmsh_corrigida`; sha256 dos 5 arquivos de
  `polyMesh` conferem com `sha256sum_principais.txt`).
- `checkMesh -allGeometry -allTopology` (`log.checkMesh` em cada caso):

| | snappy | Gmsh |
|---|---|---|
| celulas | 98.125 | 94.478 |
| falha | 1: 3.562 celulas concavas (det. min. 0,125) | 1: 1 celula com determinante 0,000976445 < 0,001 |
| cellZone | nenhuma (`cellZones 0()`) | `ar_externo` = 94.478 |

- `verificacao/termica/valida_caso_d101.py` (novo) em cada caso, todas ok:
  62 patches <-> 62 entidades D101 (bijetivo); 20 zonas do contrato <->
  manifesto; 108 componentes com `patch_cfd` compativeis com
  `zonas_conectadas`; **44 acoplamentos interzonais** citam entidade existente
  que liga exatamente as duas zonas; 20 zonas no contrato C++; checkMesh so com
  excecoes aprovadas (`concavas` no snappy, `determinante` no Gmsh);
  `numberOfSubdomains=8`, 0 `processor*` antes da execucao. Escreve
  `manifesto_malha_d101.json` (md5 snappy 6f13e262..., Gmsh 4d68626b...). O
  mapeamento `casa:terreo_qN` -> ID de zona e explicito no manifesto; apelido
  nao e identidade.
- Hashes: `semantica.msh` Gmsh e1e8d953...; `prepara_cad_e4.py` 8429a441...;
  libs AcoplamentoEsparso 3df62d98..., ControlePasso 862084eb..., Zonas
  18a8e53d... (`workspace/d101_cad_e4/sha256_bibliotecas.txt`).

## 3. Submissao (SLURM, `-p cpu -n 8 -t 3-00:00:00`)

```bash
bash execucao/submete_termico_adaptativo.sh --longo workspace/d101_cad_e4/snappy   # sim 7782903, rec 7782904 (afterok)
bash execucao/submete_termico_adaptativo.sh --longo workspace/d101_cad_e4/gmsh     # sim 7782905, rec 7782906 (afterok)
bash execucao/submete_videos_termicos.sh CASO JOB_RECON CASO/resultados_24h CASO/resultados_planos 288 300
#   snappy: termico 7782908, planos 7782909   Gmsh: termico 7782910, planos 7782911
```

Nas rodadas novas: 8 processos MPI (`numberOfSubdomains 8`, `-n 8`).

## 4. Comparacao por ID D101 (`compara_malhas_d101.py`, novo)

Chave = `zona_id` / (`zona_id`, `entidade_id`) do manifesto; tempo fisico por
`tempo_transiente_s` interpolado a cada 288 s; indice de zona/patch/lista nunca
e usado como identidade. Teste do script: 30 instantes (ate 8.640 s) e depois
as 300 amostras de 24 h.

**Importante (fato):** a comparacao completa de 24 h abaixo foi feita sobre as
**rodadas F01** (`workspace/termica_cad_e4/rodada24h_*`, jobs 7769433/7769435),
cujo preparo e byte-identico ao dos casos novos (item 2). Saida em
`workspace/d101_cad_e4/comparacao_f01_24h/` (gitignored). Rodar o mesmo script
nas rodadas novas e a checagem de determinismo pendente.

| Metrica (24 h, 20 zonas, 212 superficies, 300 instantes) | Valor |
|---|---|
| media abs. delta T (zona) | 0,307 K = 0,100 % de T(K) |
| RMS delta T | 0,382 K |
| maximo abs. delta T | 0,862 K = 0,276 %, `zona:b/terreo/sudoeste` em t = 45.216 s (snappy 312,330 K; Gmsh 311,468 K) |
| zona com maior media | `zona:c/superior/sudoeste` 0,559 K (0,181 %; 2,58 % da amplitude) |

| Execucao (F01) | snappy | Gmsh | Gmsh/snappy |
|---|---|---|---|
| celulas | 98.125 | 94.478 | -3,7 % |
| passos/trocas | 396.602 | 812.871 | +105 % |
| ClockTime (s) | 38.720 | 73.211 | +89 % |
| sacct Elapsed | 10:45:49 | 20:20:29 | |
| processos | 8 | 8 | |
| Courant max | 0,950 | 0,955 | |
| bounding | 0 | 0 | |
| modelo RAS no log | kEpsilon | kEpsilon | |

O modelo de turbulencia vem do `log`, nao do dicionario (armadilha do
`CLAUDE.md` da raiz do outro repositorio, aqui conferida no log).

## 5. Fatos x hipoteses

- Fato: diferencas de T entre malhas <= 0,86 K (0,28 %) em 24 h, por ID.
- **Hipotese:** parte da diferenca vem da malha (celulas, `ar_externo`
  Gmsh, 2x passos no Gmsh); **nao** foi isolada. A comparacao e diagnostica:
  nao valida a fisica nem a independencia de malha (F03); balanco energetico
  segue bloqueado (F06).
- **Hipotese:** rodadas novas reproduzem as F01 (mesmo preparo, 8 ranks MPI);
  nao verificado ate os jobs terminarem.

## 6. Pendencias

1. Aguardar jobs 7782903-7782906 e videos 7782908-7782911; conferir
   `termica_concluida.json`, `processor*` = 8, reconstrucao (`case.foam`),
   `sacct`, Courant, bounding, modelo RAS.
2. Rodar `compara_malhas_d101.py` nas rodadas novas (saida em pasta nova,
   `workspace/d101_cad_e4/comparacao_novas_24h`) e comparar nova x F01 por ID
   (determinismo).
3. Localizar videos: `workspace/d101_cad_e4/{snappy,gmsh}/resultados_24h/`
   (`solar.mp4`, `temperatura.mp4`, `temperaturas_internas.png`) e
   `resultados_planos/` (`vento_temperatura_z1p5.mp4`, `..._z4p5.mp4`).
4. Gerador de contrato ainda emite apelidos `terreo_qN`; trocar consumidores
   so depois que ele emitir o manifesto D101.
5. Nenhuma decisao nova em `DECISOES.md`.

## Testes

`testa_valida_caso_d101.py` (4), `testa_identificadores_e4.py`,
`valida_arquitetura_e4.py`, `testa_arquitetura_e4.py`,
`testa_adapta_quadrantes_cad.py`: ok. Suite C++ 8/8 (GCC 8.5 e 13.2).

## 7. Atualizacao 2026-12-09 -- snappy concluido e vista isometrica dos planos

- **Fato (snappy):** simulacao 7782903 COMPLETED (11 h 16; 396.602 passos, 8
  processos, 86.400 s -- mesmo numero de passos da F01); reconstrucao 7782904
  (10 min) e videos 7782908 (34 min) e 7782909 (18 min) COMPLETED. Videos em
  `workspace/d101_cad_e4/snappy/resultados_24h/` e `resultados_planos/`.
- **Gmsh:** 7782905 ainda RUNNING (19 h 41 min; t = 37.638 s fisicos).
- **Pedido do usuario:** vista isometrica de temperatura com os dois planos e a
  escala dos videos de planos, plano superior transparente.
- Script novo `geometria/gera_vista_isometrica_planos.py` (pvpython/OSMesa): fatias
  z = 1,5 e 4,5 m recortadas na janela dos videos (x -30..30, y -40..70);
  z = 4,5 m a 50 % de opacidade; escala 19,9 a 23,1 C lida do log do job de
  planos; casas/garagens/solo em cinza so como referencia (interpretacao do
  pedido: as temperaturas mostradas sao as do ar nos planos).

```bash
source ../ativar_v2606.sh; unset DISPLAY
C=workspace/d101_cad_e4/snappy
$PARAVIEW_BIN/pvpython --opengl-window-backend=OSMesa geometria/gera_vista_isometrica_planos.py \
    $C $C/resultados_planos/vista_isometrica_planos_t36000.png --tempo 36000
```

  Saida (gitignored): `workspace/d101_cad_e4/snappy/resultados_planos/vista_isometrica_planos_t36000.png`
  (t = 36.000 s = 15:00 BRT). Corrigido durante o desenvolvimento: a escala
  saia do intervalo dos dados e nao da escala fixa dos videos (re-escalonada
  apos os `Show`).
