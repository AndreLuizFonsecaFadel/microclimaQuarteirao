# Vistas isometricas ampliadas de insolacao e temperatura

## Escopo

O pedido refere-se somente aos videos de superficies `solar.mp4` e
`temperatura.mp4`, que contem duas vistas isometricas. As vistas de vento nao
sao alteradas.

## FATO

- Os videos de vento usam uma representacao diferente em planos horizontais.
- `geometria/gera_vistas_termicas_paralelas.py` gera as duas vistas de
  superficies e e chamado por `geometria/gera_videos_termicos_paralelos.py`.
- O enquadramento anterior tinha margem ampla; a previsualizacao confirmou que
  as duas vistas ocupavam pouco do quadro.

## HIPOTESE

- Menor folga lateral, distancia de camera 3,4 e posicao vertical ajustada
  aproximam a dimensao visual de casas e terreno daquela dos videos de vento,
  preservando a geometria sem deformar a altura das casas.

## Reversao

A tentativa anterior mudou somente a vista isometrica dos planos de vento e
gerou artefatos incorretos. O codigo correspondente foi restaurado. Os
artefatos nao versionados foram movidos, de forma reversivel, para
`workspace/analises/artefatos_isometricos_revertidos_20261217/`.
