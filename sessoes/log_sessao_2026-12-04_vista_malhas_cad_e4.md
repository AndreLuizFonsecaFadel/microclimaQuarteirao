# Vista comparativa das malhas CAD E4 com Crinkle Clip

## Pedido e escopo

Foi gerada uma unica imagem PNG, com uma vista isometrica para cada malha CAD
E4. O recorte e um plano vertical diagonal e usa o filtro Crinkle Clip do
ParaView; o enquadramento limita-se ao quarteirao das casas, em vez do dominio
CFD completo. Esta atividade e apenas de visualizacao: nao alterou casos,
malhas, campos, tempos nem jobs.

## Artefatos

- Script reproduzivel:
  `verificacao/termica/gera_vista_malhas_cad_e4.py`.
- PNG (resultado regeneravel, fora do Git):
  `workspace/analises/vista_malhas_cad_e4_20261204/malhas_corte_crinkle_diagonal.png`.

O script le `internalMesh` e o grupo `casasCoupled` em cada caso. Primeiro
restringe a visualizacao a x = -14--14 m, y = -28--28 m e z = -1--11 m; em
seguida aplica o plano `x + 0,3 y = 0`. As celulas do ar ficam transparentes
para tornar visiveis as superficies das casas submetidas ao mesmo corte.

## Evidencias verificadas

O ParaView 6 (OSMesa) gerou a imagem em 2400 x 1200 px. O MD5 do PNG produzido
foi `ede891dc4dbb27d1f4bab05c7d4f0391`.

Comando reprodutivel:

```bash
env -u DISPLAY /nethome/dados/chave/br79/OpenFOAM/paraview6/bin/pvpython \
  --opengl-window-backend=OSMesa \
  verificacao/termica/gera_vista_malhas_cad_e4.py
```

## Limites

A imagem compara a topologia visual das malhas, nao qualidade numerica,
independencia de malha ou resultado CFD. O Crinkle Clip mantem as celulas
interceptadas inteiras; portanto a fronteira mostrada nao e uma secao plana
interpolada.
