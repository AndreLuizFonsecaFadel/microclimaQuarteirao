# Comparacao completa CAD E4 e vista de malhas pelo lado oposto

## Escopo

Foram comparadas as temperaturas internas das 20 zonas das rodadas completas
CAD E4 snappy e Gmsh. Em paralelo, foi gerada a segunda vista conjunta das
malhas, observada pelo lado oposto do mesmo plano diagonal de Crinkle Clip.
As atividades leem resultados ja concluidos; nao alteraram caso, malha, campo,
tempo ou job.

## Comparacao snappy x Gmsh

O script `verificacao/termica/analisa_parcial_cad_e4.py` foi executado com
intervalo de 288 s e fim seguro de 86400 s. Ele alinha os resultados por
`tempo_transiente_s`, por interpolacao linear; o indice da troca nao e usado
como identidade.

**Fatos verificados:** foram comparados 300 instantes e 20 zonas, totalizando
6.000 pares. A diferenca e definida como `T_snappy - T_gmsh`:

| Casa | Media de `abs(diferenca)` (K) | Maximo de `abs(diferenca)` (K) |
|---|---:|---:|
| A | 0,266154 | 0,758488 |
| B | 0,436621 | 0,862046 |
| C | 0,280525 | 0,857324 |
| D | 0,269813 | 0,637699 |

A media absoluta global foi 0,306728 K. O maior valor individual ocorreu em
B/`terreo_q0`, em 45216 s (12,56 h): snappy = 312,330236 K, Gmsh =
311,468190 K e diferenca = +0,862046 K.

Os artefatos regeneraveis, fora do Git, estao em
`workspace/analises/comparacao_completa_cad_e4_20261204_086400/`:

- `temperaturas_por_zona.png` (linhas cheias: snappy; tracejadas: Gmsh);
- `diferencas_por_zona.png`;
- `zonas_por_instante.csv` (6.000 linhas de dados mais cabecalho);
- `resumo_por_zona.csv` e `resumo_global.json`.

MD5 dos dois graficos: `a8d03ff339a19ee99c767dd9c1689086`
(`temperaturas_por_zona.png`) e `9ad4676adf723fd254670c6d3694b0d6`
(`diferencas_por_zona.png`).

Comando reprodutivel:

```bash
python3 verificacao/termica/analisa_parcial_cad_e4.py \
  workspace/termica_cad_e4/rodada24h_snappy \
  workspace/termica_cad_e4/rodada24h_gmsh \
  workspace/analises/comparacao_completa_cad_e4_20261204_086400 \
  --fim-seguro 86400 --intervalo 288
```

## Vista pelo lado oposto

O script `verificacao/termica/gera_vista_malhas_cad_e4.py` agora aceita
`--lado-oposto`. A opcao inverte a posicao da camera **e a normal do plano**
para `(-1, -0,3, 0)`, mantendo `Invert = 0`; assim preserva a metade
complementar e orienta a face do Crinkle Clip para a camera. O plano geometrico
continua sendo `x + 0,3 y = 0`.

Imagem gerada (2400 x 1200 px):
`workspace/analises/vista_malhas_cad_e4_20261204/malhas_corte_crinkle_diagonal_lado_oposto.png`.

Comando reprodutivel:

```bash
env -u DISPLAY /nethome/dados/chave/br79/OpenFOAM/paraview6/bin/pvpython \
  --opengl-window-backend=OSMesa \
  verificacao/termica/gera_vista_malhas_cad_e4.py --lado-oposto \
  workspace/analises/vista_malhas_cad_e4_20261204/malhas_corte_crinkle_diagonal_lado_oposto.png
```

## Limites e pendencias

**Fato:** os dois casos completaram 24 h e a comparacao cobre esses 300
instantes gravados. **Nao se conclui**, contudo, validacao fisica,
independencia de malha, convergencia temporal ou equivalencia entre as malhas:
elas possuem topologias e excecoes de qualidade distintas. O balanco energetico
global continua bloqueado pela ausencia de parcelas gravadas por troca.
