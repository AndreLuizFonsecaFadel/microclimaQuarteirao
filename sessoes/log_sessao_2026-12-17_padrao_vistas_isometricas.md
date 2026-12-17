# Padrao das vistas isometricas dos planos D101

## Pedido

Repetir os MP4 isometricos das rodadas completas Snappy e Gmsh, aproximando o
enquadramento da area visivel dos videos de vento e reduzindo a margem visual.

## Alteracao

`geometria/gera_vista_isometrica_planos.py` conserva a janela em planta usada
pelos videos de vento: x = -30..30 m e y = -40..70 m. A escala paralela da
camera foi calibrada em 46; o triedro foi retirado e textos/barras foram
reposicionados para as bordas.

## FATO

- A mesma janela x/y e usada por `geometria/gera_videos_vento_termico.py`.
- Os MP4 novos usam o sufixo `vista_isometrica_planos_padrao_24h.mp4`; os
  videos anteriores nao sao sobrescritos.

## HIPOTESE

- A escala 46 ocupa melhor a tela 16:9 sem excluir casas ou terreno da janela
  dos videos de vento. A conferencia visual dos MP4 deve confirmar isso.

## Execucao

Os primeiros envios 7818192/7818193 falharam antes da renderizacao por uma
raiz incorreta na chamada do script; nenhum MP4 anterior foi alterado. A
calibracao visual mostrou que a camera era reinicializada no primeiro
`Render`; a configuracao foi movida para depois dessa inicializacao.

Os jobs finais foram 7818199 (Snappy, 4 min 07 s) e 7818200 (Gmsh, 1 min 56 s),
ambos `COMPLETED`, oito processos. `ffprobe` confirmou, em cada MP4, um stream
de video com 300 quadros e 150 s a 2 fps:

- `workspace/d101_cad_e4/snappy_completo_opcoes_20261215/resultados_planos/vista_isometrica_planos_padrao_46_24h.mp4`
- `workspace/d101_cad_e4/gmsh_completo_opcoes_20261215_v2/resultados_planos/vista_isometrica_planos_padrao_46_24h.mp4`

Limite: o enquadramento garante a janela geometrica comum aos videos de vento;
nao e uma validacao fisica das temperaturas ou das linhas de corrente.
