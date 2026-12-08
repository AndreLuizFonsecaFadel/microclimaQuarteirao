# Videos padrao das rodadas CAD E4 — 2026-12-04

## Escopo

Por solicitacao do autor, foi preparado o encadeamento dos videos padrao das
rodadas termicas CAD E4 e submetido um teste curto que le apenas resultados
Gmsh ja fechados. A simulacao Gmsh 7769435, seus oito `processor*/` e a
reconstrucao dependente 7769436 permanecem intocados.

## Evidencia de entrada

Consulta realizada em 2026-12-04, com `squeue`:

- 7769435 estava em execucao; 7769436 aguardava `afterok`.
- Cada um dos ranks `processor0` a `processor7` continha o tempo 9504 s.
- Em cada rank, `9504/T` e `9504/qprimaryRad_0` existiam e nao estavam vazios.
- `termica_trocas/troca_9504.json` existia. O tempo 9792 s observado foi
  excluido por poder estar sendo escrito.

Assim, o teste usa 33 quadros nos tempos 288, 576, ..., 9504 s; ele nao e
resultado de 24 h nem valida fisicamente a rodada.

## Teste submetido

O job 7773056 (`vidTesteGmsh`) usa o proprio
`execucao/pos_termico_adaptativo.slurm`, com:

```text
caso: workspace/termica_cad_e4/rodada24h_gmsh
destino: workspace/analises/video_gmsh_parcial_9504s
intervalo: 288 s
quadros: 33
```

O destino fica fora do caso ativo. O job gera os videos de superficies
termicas/solar e o grafico das temperaturas internas; ele nao gera os cortes
de vento, pois estes exigem os campos reconstruidos na raiz do caso.

## Encadeamento final preparado

Foi criado `execucao/submete_videos_termicos.sh`. Ele recebe caso, job de
reconstrucao, dois destinos, intervalo e numero de quadros e enfileira, ambos
com `afterok` da reconstrucao:

1. `pos_termico_adaptativo.slurm` para `temperatura.mp4`, `solar.mp4` e o PNG
   das zonas;
2. `pos_vento_termico.slurm` para os cortes `z=1p5` e `z=4p5`.

O modo seco foi validado para a snappy com 7769434, intervalo 288 s e 300
quadros. Ele confirmou que todos os caminhos de destino sao absolutos no
comando entregue ao SLURM.

Com autorizacao posterior do autor, foram submetidos os quatro
pos-processamentos finais:

| Malha | Superficies termicas | Planos de vento/temperatura | Dependencia |
|---|---:|---:|---|
| snappy | 7773058 | 7773059 | `afterok:7769434` |
| Gmsh | 7773061 | 7773062 | `afterok:7769436` |

No momento da submissao, os dois jobs da snappy estavam em execucao. Os dois
do Gmsh ficaram corretamente pendentes ate a reconstrucao 7769436. A primeira
versao do submetedor exigia `case.foam` cedo demais para Gmsh; foi corrigida
para validar `system/decomposeParDict` na submissao e deixar `case.foam` ser
exigido pelo pos-processador somente apos a reconstrucao.

## Limitacoes e proximo passo

O teste ainda precisa concluir e ter os MP4 conferidos por `ffprobe`. Os jobs
finais Gmsh dependem de a reconstrucao 7769436 terminar com sucesso; se ela
falhar, os dependentes nao executarao.
