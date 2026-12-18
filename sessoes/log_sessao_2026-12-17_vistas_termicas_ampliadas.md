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

## Correcao final solicitada

### FATO

- `le_superficies()` excluia os patches `garagem_*`; por isso essas areas eram
  fundo branco nos mapas termicos, e nao uma temperatura branca ou ausente.
- A malha D101/E4 define o primeiro refino no nivel 3: `x=[-22, 22] m` e
  `y=[-46, 46] m`, obtido do quarteirao de referencia `[-12, 12] x [-36, 36] m`
  com margem de 10 m em `malha/parametros_malha.json`.

### Alteracao

- Os patches `garagem_*` passam a ser lidos com temperatura e fluxo solar.
- As duas vistas isometricas dos MP4s termicos usam apenas o primeiro refino;
  edificacoes ficam completas e as faces de piso sao selecionadas pelo centro
  dentro desse retangulo.
- O teste `verificacao/termica/testa_videos_termicos.py` cobre o recorte e a
  preservacao de garagem.

### HIPOTESE

- Selecionar a face de piso pelo centro evita ampliar artificialmente o
  enquadramento nas transicoes de nivel e e visualmente mais legivel do que
  cortar poligonos na fronteira. Nao altera os resultados CFD.

## Pendencia para a proxima simulacao

### FATO

- A garagem usa hoje `T fixedValue 293,15 K`; a calcada tem tratamento termico
  proprio no preparo do caso.

### Acao solicitada

- Na proxima rodada nova, configurar `garagem_.*` com o mesmo tratamento da
  `calcada`. Nao alterar as rodadas existentes para manter sua reprodutibilidade.

## Padrao solicitado para MP4s termicos

### FATO

- O formato anterior tinha dois arquivos independentes, `temperatura.mp4` e
  `solar.mp4`, e duas vistas obliquas em cada arquivo. A rosa estava no plano
  do terreno e podia ficar pouco visivel.

### Alteracao

- Cada quadro passa a comparar temperatura e insolacao lado a lado.
- `norte_acima.mp4` usa a camera com Norte acima e Leste a direita; a rosa fixa
  no canto superior esquerdo confirma essa orientacao.
- `invertida.mp4` usa a camera oposta e a mesma grade, escalas, rosa e margens.

### HIPOTESE

- A comparacao no mesmo instante e o par de orientacoes opostas reduzem a
  ambiguidade de leitura espacial sem alterar campos ou valores CFD.

## Posicao do observador solicitada

### Alteracao

- Nos dois painéis de cada MP4, temperatura e insolacao usam o mesmo azimute,
  elevacao, distancia e limites da camera.
- Em `norte_acima.mp4`, o observador fica 30 graus a leste da posicao sul
  (`azimute -60 graus`) para revelar paredes de incidencia matinal.
- Em `invertida.mp4`, fica 30 graus a oeste da posicao norte (`azimute 120
  graus`) para revelar paredes de incidencia vespertina.

### HIPOTESE

- Esses angulos tornam mais legiveis as fachadas leste e oeste, respectivamente;
  o ganho visual deve ser confirmado nos MP4s, sem inferir mudanca na irradiancia.

## Grafico de superficies do solo

### FATO

- O grafico de zonas le `temperatura_ar_interno_K`. Nas zonas-reservatorio de
  solo esse campo e imposto a 293,15 K e, por definicao, permanece em 20 °C.
- A temperatura que varia esta no campo CFD `T` dos patches
  `terreno_grama`, `rua_asfalto` e `calcada`.

### Acao solicitada

- O proximo grafico deve apresentar a media temporal do campo CFD `T` para os
  tres patches. Nao incluir a temperatura interna imposta do reservatorio de
  solo, pois ela nao descreve a superficie.
