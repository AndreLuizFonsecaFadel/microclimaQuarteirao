# Sessao 2026-12-09 -- D101 aplicavel a qualquer composicao

## Pedido

O usuario perguntou se a nomenclatura servia a varias casas, varios pisos,
corredores, sotaos e poroes e lembrou que ja havia pedido isso. A primeira
resposta foi insuficiente: confirmou so a gramatica de IDs.

## Fatos verificados (antes de alterar)

- `identificadores_e4.py` era so um modulo de funcoes; nenhum validador o
  aplicava e quatro geradores montavam IDs por concatenacao de texto
  (`extrai_inventario_semantico.py`, `gera_casos_minimos_rede.py`,
  `gera_manifesto_canonico.py`, `valida_arquitetura_e4.py`).
- Duas gramaticas de zona coexistiam: `zona:a/terreo/sudoeste` (E4 e modulo)
  e `zona:teste/principal/terreo/sala` (fixtures da Fase 0).
- `valida_arquitetura_e4.py` impedia porao e sotao: mesma planta e mesmo
  pe-direito para todos os pisos de todos os edificios, cota negativa
  rejeitada, `referencia_envelope` obrigatoriamente `casa:*`, laje so dentro
  de um apartamento.
- Termica e C++ presos ao E4: `gera_quadrantes.py` e `acopla_externo_interno.py`
  aceitam so `terreo`/`superior` com `range(4)`; `adapta_quadrantes_cad.py` usa
  `QUADRANTES` e `"terreo"` fixos; `glue.cpp::quadranteDaZona` exige `_q0..3`
  e `FaceCfd.pesos` tem 4 posicoes.

## Alteracoes

| Arquivo | Mudanca |
|---|---|
| `geometria/identificadores_e4.py` | gramatica completa (`analisa_id`, `valida_id`); apartamento e conteiner e nao compoe o ID; `dominio` reservado; `normaliza_rotulo(s)` (acento, ordinal, colisao = erro); `nome_execucao`/`zona_de_nome_execucao` (`zona__ed__piso__zona`, inversivel porque tokens nao tem `_`); `zona_de_apelido` aceita o nome novo e o legado `<piso>_qN` |
| `geometria/valida_arquitetura_e4.py` | IDs validados pela gramatica e pertencentes ao edificio; `envelope_local_m` e `espessura_laje_m` por edificio, `planta_local_m` por piso; pe-direito livre por piso; cota negativa; laje/escada entre apartamentos do mesmo edificio; `referencia_envelope` opcional; `rede_da_arquitetura()` |
| `microclimaQuarteiraoCpp/execucao/valida_rede_multizona.py` | `valida(doc, gramatica=True)` e `--gramatica` |
| `microclimaQuarteiraoCpp/execucao/gera_casos_minimos_rede.py` | gera IDs pelo modulo; fixtures `contratos/casos/*.json` regeneradas (piso com varias unidades vira `esquerdo-terreo`) |
| `geometria/testa_composicao_generica.py` | teste novo, composicao sintetica em memoria |

## Verificacao

```bash
python3 geometria/testa_composicao_generica.py     # ok
python3 geometria/testa_identificadores_e4.py      # ok
python3 geometria/valida_arquitetura_e4.py         # ok: 45 entidades internas
python3 microclimaQuarteiraoCpp/testes/testa_rede_multizona.py   # ok
python3 -m unittest verificacao.termica.testa_valida_caso_d101   # 4 ok
python3 verificacao/termica/testa_adapta_quadrantes_cad.py       # OK
python3 geometria/gera_manifesto_canonico.py /tmp/x.json         # md5 60561748f15af843da8de47da2f11ffc
```

Regressao E4: o manifesto regenerado e **byte-identico** ao versionado
(`geometria/manifestos/E4_salome_cumeeira1m.json`, md5 acima);
`arquitetura_e4.json` inalterado (md5 a2ce2b10...). Nenhum caso em
`workspace/` foi tocado.

A composicao sintetica tem 3 edificios, 11 zonas e 4 apartamentos: `predio-17`
8x10 m com porao (cota -2,5 m), terreo com `corredor-1` e duas salas,
`andar-1` e sotao de 1,8 m, laje entre os apartamentos `inferior` e
`superior`; `casa-b` 6x6 m com sotao; `casa-c` sem envelope declarado. Confere:
contrato multizona valido com `gramatica=True`, grafo igual com listas
invertidas, nomes de execucao unicos e inversiveis, e rejeicao de piso
duplicado, de ID de outro edificio, de cota nao crescente, de zona fora da
planta, de codigo `dominio` e de rotulos que colidem.

## Limites que continuam (fato)

1. Termica e C++ ainda atribuem face a zona por 4 quadrantes e so conhecem
   `terreo`/`superior`. Fixar isso exige decidir como cada face de patch e
   repartida entre zonas fora do E4: proposta `PENDENTE-d101-zonas-por-id`,
   registrada no `infoParaInteligencia`.
2. O manifesto E4 D93 versionado ainda tem `interface:a/parede-terreo-q0-q1`,
   que carrega o quadrante no ID e nao passa em `--gramatica`. Reescreve-lo muda
   os md5 dos manifestos dos casos D101 em andamento; nao foi feito.
3. `valida_arquitetura_e4.py` supoe zonas retangulares e adjacencia por
   paredes retas; o sotao com telhado inclinado e representado por planta
   retangular e altura livre unica.

## Estado dos jobs Gmsh (09/12, 07:50)

7782905 RUNNING (21 h 37), 7782906/7782910/7782911 pendentes por `afterok`. A
comparacao nova x F01 continua pendente.

## Video da vista isometrica (snappy)

`geometria/gera_vista_isometrica_planos.py` ganhou `--sequencia` (quadros por
tempo, `--particao I/N`); `execucao/video_isometrica_planos.slurm` roda 8
particoes e monta o mp4 com ffmpeg. Job 7787126, COMPLETED em
1 min 39 s: 300 quadros (t = 288 a 86400 s, passo 288 s; o tempo 0 nao e lido
pelo OpenFOAMReader), 1920x1080, 2 fps, 150 s.
Saida (nao versionada): `workspace/d101_cad_e4/snappy/resultados_planos/vista_isometrica_planos_24h.mp4`
(md5 cd35051a77a06d869de402f68b3901ce); quadros em `quadros_isometrica/`.
Mesmos planos, escala 19,9-23,1 C e opacidade de 50 % no plano superior do PNG.
Pendente: equivalente no Gmsh quando a rodada terminar.
