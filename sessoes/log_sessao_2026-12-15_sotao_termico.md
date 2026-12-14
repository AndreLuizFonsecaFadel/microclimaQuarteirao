# Sessao 2026-12-15 — sotao termico das casas A, B e C

Pedido: registrar as temperaturas do sotao. O modelo E4 nao tem sotao (a
cobertura e um solido); implementou-se a opcao "zona termica extra".
Decisao nao consolidada: `PENDENTE-d101-sotao-casas-ABC`.

## Fatos verificados

- Geometria: inclinacao 0,30; planta da casa 9 x 12 m; subida da cumeeira
  1,35 m; faixa plana da cumeeira 1 m (`CUMEEIRA_LARGURA`). Volume do sotao
  = 0,5*(9+1)*1,35*(1-0,5/4,5)*12 = 72,0 m3 por casa.
- A, B e C tem `cobertura == telhado_2_aguas`; D e `laje_exposta` e nao foi tocada.
- ID D101: `zona:<casa>/sotao/unico`, `fatia 4`. Patches de telhado/empena
  recebem `pesos 0 0 0 0 1`.
- Caso novo `workspace/d101_cad_e4/snappy_construcao_sotao` (copia de
  `snappy_construcao`; contrato 401 linhas, 95 linhas `pesos`) e
  `..._sotao_vento_congelado` (`--intervalo-trocas 100`, 8 processos
  MPI / 8 `processor*`, 4277 trocas por casa).
- md5 `constant/zonasTermicas.contrato` = a23105315a57606f295b90cdeb47763d;
  md5 `caso_quadrantes.json` = 1e4449b551496f296ebfe69f8ed55161.
- sha256 libs em `workspace/bibliotecas_microclima_sotao/`:
  `libmicroclimaZonas.so` 3dfac425…456257 (recompilada),
  `libmicroclimaAcoplamentoEsparso.so` 3df62d98…dfea5a,
  `libmicroclimaControlePasso.so` 862084eb…bd54 (as duas ultimas copiadas).
- Testes: `testa_adiciona_sotao.py` 8 OK; `testa_gera_contrato_d101.py` 8 OK;
  `testa_superficie_zona_construcao.py` 7 OK; ctest C++ 8/8 (C++ nao alterado).

## Comandos

```bash
python3 termica/adiciona_sotao.py caso_quadrantes.json saida.json
python3 execucao/prepara_vento_congelado.py $D/snappy ... --intervalo-trocas 100
export MQC_BIBLIOTECAS=$PWD/workspace/bibliotecas_microclima_sotao
bash execucao/submete_termico_adaptativo.sh --tempo 06:00:00 CASO
bash execucao/submete_termico_adaptativo.sh --retomar --tempo 06:00:00 CASO
python3 termica/extrai_temperaturas_sotao.py $D/snappy_construcao_sotao_vento_congelado \
  $D/comparacao_sotao --referencia $D/snappy_construcao_vento_congelado_v2
```

## Erros e correcoes

| Job | Problema | Evidencia | Correcao |
|---|---|---|---|
| 7811145 | falhou em 17 s: `registro desconhecido 'fatia'` | `libmicroclimaZonas.so` de 09/12 anterior ao registro `fatia` | `wmake libso` em copia de trabalho -> `bibliotecas_microclima_sotao/`; logs movidos para `falha_fatia_7811145/` |
| 7811158 | t = 5707 s em 31 min | esqueci `--intervalo-trocas 100` (padrao 1) | cancelado; caso renomeado `..._vc_intervalo1_abortado` (nao apagado) e recriado |
| 7811297 | TIMEOUT em 45:28, t = 31129 s | walltime padrao curto | reconstrucao dependente 7811298 cancelada; retomada manual: `startFrom latestTime` (o `prepara_retomada_cpp.py` exige `termica_concluida.json`, inexistente apos TIMEOUT); ultimo tempo 31104 s = `termica_estado.json` |
| 7811556 | — | COMPLETED, 14:47 de retomada, t = 86400 s, troca 4277 | — |
| 7811557 | — | COMPLETED em 10:18; 301 entradas numericas no caso; `case.foam` presente | — |

## Resultado: temperatura do ar do sotao (eixo = tempo transiente, grade de 288 s)

| ID | min C | media C | max C (t, s) | pavimento de topo max C | topo com − sem sotao, media K |
|---|---|---|---|---|---|
| `zona:a/sotao/unico` | 20,0 | 34,28 | 49,43 (33696) | 26,53 | −5,33 |
| `zona:b/sotao/unico` | 19,99989 | 35,60 | 51,10 (33408) | 27,34 | −5,84 |
| `zona:c/sotao/unico` | 19,99998 | 34,86 | 49,55 (33696) | 28,37 | −6,44 |

Maximo absoluto da diferenca topo com − sem sotao: 11,96 / 12,72 / 13,20 K
(A / B / C). "Topo" = media simples dos 4 quadrantes do ultimo pavimento
(A, B: `terreo`; C: `superior`). Referencia: `snappy_construcao_vento_congelado_v2`.
Arquivos (nao versionados): `workspace/d101_cad_e4/comparacao_sotao/`
(`sotao_{A,B,C}.csv`, `resumo.json`, `sotao.png`). Dados por troca:
`termica_trocas/troca_NNNN.json`, `casas[].zonas[].temperatura_ar_interno_C`.

## Hipoteses (nao medidas)

- Forro = propriedades da laje do projeto (R 0,1142857; C 4e5 J/m2K; h 3/2; eps 0,9;
  area 27 m2 por quadrante); renovacao 1/h; ganho interno 0; volume 72,0 m3.
- O efeito de 10-13 K no pavimento de topo vem dessas hipoteses (o telhado
  deixa de aquecer o quadrante diretamente); nao e validacao fisica.
- A retomada em 31104 s nao e bit-exata (limite documentado ~1e-5 K); desvio
  deste caso nao medido.
- Mapeamento tempo transiente -> hora local nao verificado (caso: 2026-01-15, 05:00 local).

## Pendencias

- Aprovar ventilacao e forro do sotao; medir sensibilidade (ACH, R do forro).
- Conjunto de materiais de solo (grama 0,78/0,95; asfalto 0,90/0,93; concreto 0,60/0,90) segue nao aprovado.
- `PENDENTE-d101-modelo-termico-solo`, `PENDENTE-d101-cobertura-por-construcao`.
