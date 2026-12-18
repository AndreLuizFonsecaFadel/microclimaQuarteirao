# Lei de vazao para aberturas CFD

## FATO

- O CFD atual resolve somente o exterior; janelas e portas sao patches de
  parede com `externalCoupledTemperature`. Eles nao permitem passagem de massa.
- Foi adicionada `termica/aberturas.py`, lei opt-in de orificio:
  `mdot = Cd A sinal(dp) sqrt(2 rho |dp|)`. A transferencia sensivel e
  conservativa entre os dois nos: suas potencias sempre somam zero.
- A rede de pressao resolve por Newton as pressoes de N zonas, as aberturas
  exterior--zona e as arestas internas (porta/escada). Cada componente da rede
  precisa de referencia externa; caso contrario e recusado como indeterminado.
- O contrato C++ ganhou registro `abertura`; o oraculo Python e o C++ foram
  comparados para a mesma porta com os dois sinais de vazao.
- A rede de pressao foi portada para `mqc::resolveRedePressao`: aceita N nos,
  caminhos em paralelo, bifurcacoes e ciclos; retorna pressoes e vazoes. O
  teste C++ confere a solucao Python de duas zonas (pressoes +2/-2 Pa) e uma
  bifurcacao com duas portas em paralelo topologico.
- A biblioteca identifica componentes desconectadas e as resolve na mesma
  chamada, sem criar fluxo entre elas. Cada componente exige ao menos uma
  abertura externa; o teste cobre duas casas independentes, cada uma com duas
  janelas e pressao resultante de 0 Pa no caso simetrico.
- `termica/configuracao_aberturas.py` materializa um catalogo de 60 aberturas
  E4 por ID semantico (20 portas e 40 janelas individuais), todas fechadas.
  Um cenario sobrescreve apenas as abertas por `estado` e `fracao_aberta`; ver
  `termica/cenario_aberturas_exemplo.json`. A configuracao ainda nao converte
  a abertura em patch CFD, portanto e declarativa e nao muda rodadas atuais.
- `geometria/gera_janelas_piloto.py --individuais` produz 40 patches, um por
  janela fisica, sobre as faces ja existentes da malha copiada. Nao remalha e
  preserva o modo agrupado atual como padrao. O catalogo associa cada ID de
  janela ao patch individual futuro; falta o adaptador termico para consumir
  essa variante no caso CFD.
- `prepara_caso_externo.py --janelas-individuais` propaga a variante para o
  contrato termico: cada janela vira um componente com sua area e
  `patch_cfd` individual, e escreve condicoes termicas para os 40 patches.
  O smoke na base `d101_cidade_e4_semantica/base` foi recusado corretamente:
  ela ja contem patches agrupados. A proxima preparacao deve partir de uma
  copia da malha exterior limpa, sem patches de janela, para entao criar os
  individuais; nenhum caso existente foi modificado.
- `verificacao/termica/testa_aberturas.py` passou oito testes, inclusive duas
  janelas e duas zonas ligadas por porta. Tambem passaram `testa_modelo_zona.py`,
  `testa_multizona_quadrantes.py` e `ctest` 8/8.

## HIPOTESE

- A lei de orificio e uma aproximacao de baixa velocidade. Area, Cd,
  pressao/volume interno e horario de abertura ainda nao foram medidos.

## Limite e proxima entrega

Nao foi submetido smoke CFD: a rede ainda nao recebe pressao, temperatura e
densidade das faces CFD nem devolve condicoes ao patch. A proxima entrega deve
adaptar o `zonasTermicas` para ler pressao/temperatura no patch, aplicar
temperatura de zona em inflow e criar um caso novo cujo patch geometrico seja
`patch`, nao `wall`.

## Transmissao solar independente (2026-12-18)

### FATO

- `fracao_solar_transmitida` foi incluida no catalogo de cada janela; o padrao
  e 1,0. Ela nao consulta `estado` nem `fracao_aberta`, que continuam sendo
  somente da troca de ar.
- No contrato com `--janelas-individuais`,
  `--cenario-aberturas ARQUIVO` multiplica a transmitancia solar do vidro pelo
  fator da janela correspondente. Assim, uma janela fechada para o ar e com
  fator solar 0,25 continua transmitindo 25 % da parcela antes transmitida pelo
  vidro. Portas nao aceitam esse campo.
- `testa_configuracao_aberturas.py` cobre esse caso (ar fechado, solar 0,25),
  a multiplicacao 0,75 x 0,25 = 0,1875 no contrato e a recusa antecipada de
  cenario sem patches individuais. Tambem passaram `testa_acoplamento.py`,
  `testa_transiente.py` e `testa_patches_janelas_individuais.py`.

### HIPOTESE

- O fator solar representa a fracao transmitida pela janela como um todo. Ele
  nao calcula ainda o feixe, a posicao de incidencia nem a sombra projetada no
  interior; estes exigem geometria/traçado interno posterior.

### Limite

- A configuracao altera o contrato termico da janela, mas ainda nao transforma
  a janela em abertura de massa do CFD. Isto continua dependente da nova base
  com patches individuais e do adaptador no `zonasTermicas`.

## Base limpa e smoke de patches individuais (2026-12-18)

### FATO

- Foi regenerada a malha Snappy E4 limpa em
  `workspace/d101_cidade_e4_semantica/malha_janelas_individuais/E4`, somente
  com paredes e coberturas. Ela nao continha patches de janela legados.
- O preparador criou 40 patches individuais (80 faces), com area total medida
  de 81,099 m2 e maior diferenca individual de 7,96 % contra a area ideal. O
  smoke serial novo `smoke_janelas_individuais_v4` chegou a 2,0 s e concluiu
  duas trocas do `externalCoupled`.
- O verificador de area ideal foi corrigido: patch agrupado tem duas caixas
  (4 m2), mas patch individual tem uma (2 m2). Antes ele exigia 4 m2 tambem no
  patch individual e rejeitava a base limpa.
- O callback termico agora associa cada componente individual ao proprio
  `patch_cfd`; continua aceitando o contrato legado agrupado. O smoke confirmou
  40 componentes de janela; `casa_A_janela_norte_1` mediu 2,15912689 m2 e
  manteve transmitancia solar 0,75.
- `roda_transiente_termico.py` agora cria `comms/` antes do lock; caso novo nao
  depende de diretorio residual para iniciar o supervisor.

### HIPOTESE

- A diferenca maxima de 7,96 % e aceitavel apenas para este piloto de malha
  grosseira; nao e uma validacao da area real de caixilhos.

### Proxima entrega

Converter somente os patches declarados abertos no cenario em condicoes de
fronteira de massa e acoplar a rede de pressao (p, T e rho) ao CFD. A
transmissao solar continuara independente desse estado de massa.

## Patches de massa e retorno CFD (2026-12-18)

### FATO

- `--cenario-aberturas` com `--janelas-individuais` agora transforma somente
  as janelas exteriores abertas em patches `patch` do grupo `janelasAbertas`.
  Janelas fechadas permanecem `wall` no grupo `casasCoupled`; nenhum caso de
  referencia foi alterado.
- O preparador grava `aberturas_cfd.json` com ID, patch, zona do adaptador
  legado, area medida da malha, fracao aberta, area efetiva e Cd. A area
  efetiva entra na lei de orificio; a velocidade devolvida e distribuida na
  area inteira do patch, sem remalhar para 50 %, 25 % ou 10 %.
- O `externalCoupled` nativo grava `p`, `rho`, `T` e `U` do grupo de janelas.
  O callback le p/rho, resolve a rede de pressao, devolve U normal e devolve T
  da zona somente no sentido zona--CFD; para CFD--zona, T usa gradiente nulo.
  O retorno da rede fica registrado no JSON de cada troca.
- Smoke serial novo de 1 s em
  `workspace/d101_cidade_e4_semantica/smoke_aberturas_cfd_preparo_v4` concluiu
  uma troca. O cenario tem apenas uma janela exterior aberta, portanto a rede
  devolveu vazao de modulo menor que `1e-9 kg/s`, como exige o balanco de massa
  estacionario. O patch aberto nao recebeu mais `wallHeatFlux`.
- Passaram `testa_configuracao_aberturas.py`, `testa_acoplamento.py`,
  `testa_transiente.py`, `testa_patches_janelas_individuais.py` e
  `testa_arquitetura_e4.py`.

### HIPOTESE

- O Cd padrao 0,60 e uma hipotese de abertura de borda viva. O cenario pode
  sobrescreve-lo por janela; o valor nao foi calibrado contra medicao.

### Limite e proxima entrega

- A rede ja impõe o fluxo ao CFD, mas sua parcela sensivel ainda nao e somada
  ao balanco transiente da zona. Assim, temperaturas absolutas de casos com
  janela aberta nao sao resultado fisico utilizavel. A proxima entrega deve
  injetar essa parcela conservativa no integrador termico e testar duas janelas
  abertas submetidas a pressoes externas distintas.

## Energia de ventilacao e substituicao de ACH (2026-12-18)

### FATO

- O contrato termico agora aceita `ventilacao_aberturas`. Para cada fluxo que
  entra na zona, soma `mdot*cp*(Texterna-Tzona)`; o fluxo de saida e implicito
  pelo fechamento de massa e leva a temperatura da propria zona.
- Uma zona com ao menos uma janela aberta recebe, por padrao, a declaracao
  explicita `renovacoes_residuais_h = 0`: sua renovacao de fundo anterior de
  1/h nao e somada a ventilacao das janelas. Sem janela aberta, 1/h permanece.
- O teste analitico confirma: entrada de 0,1 kg/s zera a infiltracao de fundo,
  aparece como 0,1 kg/s de abertura, aquece a zona quando o ar de entrada esta
  quente e fecha o residuo energetico.
- O smoke serial de 2 s com o novo cenario de duas janelas da casa A concluiu
  duas trocas. Na segunda, as pressoes medias foram 101636,9584 Pa (norte) e
  101639,6511 Pa (sul); a rede devolveu respectivamente -2,269239330144 e
  +2,269239330140 kg/s. A soma foi menor que 5e-12 kg/s e o registro termico
  confirmou ACH de fundo igual a zero.

### HIPOTESE

- O fechamento usa a temperatura media da face CFD como temperatura do ar que
  entra. Cd, area efetiva e o volume interno ainda nao foram calibrados; a
  vazao de aproximadamente 2,27 kg/s deste smoke e demonstracao de conexao,
  nao resultado fisico plausivel.

### Proxima entrega

- Calibrar/limitar Cd e area efetiva, e trocar o alias termico por zonas D101
  reais antes de uma rodada longa com janelas abertas.

## Referencia semantica D101 por janela (2026-12-18)

### FATO

- O catalogo das 40 janelas individuais agora atribui uma zona D101 a cada
  abertura a partir de sua fachada e de sua posicao geometrica: por exemplo,
  `entidade:a/terreo/janela/norte-1` referencia
  `zona:a/terreo/noroeste`; `leste-2` do pavimento superior de C referencia
  `zona:c/superior/nordeste`.
- `aberturas_cfd.json` passa a levar tanto `zona_d101` quanto
  `zona_modelo`. O novo campo `adaptador_zona: legado-agregado` impede que a
  saida do CFD seja confundida com uma resolucao por quadrante.
- A bateria revelou e a correcao restaurou uma regressao no balanco
  multizona: a renovacao de fundo estava usando o volume total da casa em cada
  zona. Ela agora usa `volume_ar_m3` do proprio no; a paridade com o resolvedor
  multizona foi restaurada.
- Passaram compilacao Python, `testa_configuracao_aberturas.py`,
  `testa_patches_janelas_individuais.py`, `testa_aberturas.py` e
  `testa_arquitetura_e4.py`, `testa_modelo_zona.py`,
  `testa_multizona_quadrantes.py` e `testa_acoplamento.py`; `git diff --check`
  nao apontou espacos invalidos.

### HIPOTESE

- A correspondencia usa a ordenacao atual das duas janelas de cada fachada do
  piloto E4. Se a geometria permitir mais janelas ou as deslocar entre
  quadrantes, o gerador deve entregar explicitamente a zona dona, em vez de
  ampliar esta tabela.

### Limite e proxima entrega

- Isto estabelece a referencia correta, mas nao muda o resolvedor termico
  agregado. A proxima implementacao deve alimentar os nos D101 reais e so
  depois usar janelas abertas em rodada longa; Cd e area efetiva continuam sem
  calibracao experimental.
- `testa_acoplamento_quadrantes.py`, `testa_gera_quadrantes.py` e
  `testa_interrupcao_real.py` exigem argumentos de caso; por isso nao possuem
  modo autonomo sem argumento. `testa_gravacao_glue_cpp.py` ainda falha sem
  argumento com `IndexError`, pendencia ja registrada em `infoParaInteligencia`.

## Janela externa ligada ao no D101 (2026-12-18)

### FATO

- O resolvedor multizona generico passou a aceitar
  `ventilacao_aberturas` no mesmo contrato que ja representa as zonas D101.
  Para um no com abertura, a entrada soma `mdot*cp*(Texterna-Tzona)` e o ACH
  de fundo e substituido apenas nesse no.
- O supervisor `external_coupled_adaptativo.py` le `aberturas_cfd.json`, fecha
  a rede de pressao por `zona_d101`, aplica a ventilacao a uma copia do
  contrato daquela troca e devolve p/T/U das janelas. Contratos legados ainda
  usam `zona_modelo` como compatibilidade.
- O teste novo cria `zona:a/terreo/noroeste`, aplica 0,1 kg/s a 320 K e
  confirma que a vazao fica no proprio no, ACH de fundo fica em zero e a
  temperatura desse no sobe acima de 300 K. Passaram tambem
  `testa_multizona_quadrantes.py`, `testa_gera_contrato_d101.py`,
  `testa_modelo_zona.py`, `testa_acoplamento.py`,
  `testa_configuracao_aberturas.py` e `testa_composicao_termica.py`.

### HIPOTESE

- A temperatura media da face CFD ainda representa o ar que entra, e Cd/area
  efetiva continuam sem calibracao. O teste analitico confirma encanamento e
  conservacao local; nao valida uma vazao ou temperatura absoluta reais.

### Proxima entrega

- Preparar um caso novo curto com contrato D101 e uma janela aberta para
  exercitar simultaneamente os grupos `casasCoupled` e `janelasAbertas` no CFD.
  Uma rodada longa permanece bloqueada por essa fumaca e pela calibracao.

## Ensaios de orientacao e caminhos internos (2026-12-18)

### FATO

- `testa_ensaios_aberturas_orientacao.py` executou cinco redes D101 e o
  resolvedor termico generico. Em todas, o residuo de massa por zona foi menor
  que `1e-9 kg/s`, a abertura de entrada aqueceu o no correspondente e portas
  ou escada seguiram o sentido de pressao calculado.

| Ensaio | Caminho exercitado | Soma dos modulos externos [kg/s] | maior delta termico [K] |
|---|---|---:|---:|
| 1 | janela protegida norte + referencia frontal | 4,692462615 | 19,786081819 |
| 2 | janela lateral leste + referencia protegida | 3,205562226 | 19,688783331 |
| 3 | janela frontal sul + referencia protegida | 4,692462615 | 19,786081819 |
| 4 | janela frontal -> porta interna -> janela lateral | 4,692462615 | 19,786081819 |
| 5 | janela frontal -> porta -> escada -> janela superior | 4,631390351 | 19,517795429 |

- As portas usaram a area geometrica declarada de 0,8 x 2,1 m. A escada usou
  a projecao da caixa de 1,0 x 4,0 m somente para exercitar a rede.

### HIPOTESE

- O ensaio impoe +10 Pa na face frontal, +2 Pa na lateral e -5 Pa na face
  protegida/sotavento, com Cd 0,60, densidade 1,2 kg/m3 e ar de entrada a
  320 K. Esses valores explicam as vazoes altas e nao representam resultado
  CFD ou medicao.
- Uma unica janela exterior isolada fecha em vazao liquida nula nesta lei
  estacionaria. Cada ensaio inclui uma segunda abertura exterior de referencia
  para permitir conservacao de massa; ventilacao bidirecional por unico vao
  permanece fora do modelo.

### Limite e proxima entrega

- O catalogo ja nomeia portas, mas o preparador ainda publica no manifesto CFD
  somente janelas exteriores. Porta e escada foram injetadas como arestas da
  rede neste ensaio; falta serializa-las a partir do cenario opt-in para a
  fumaca CFD curta.

## Fumaca CFD com janelas abertas e contrato D101

### FATO

- O caso novo `workspace/d101_cidade_e4_semantica/smoke_d101_nos_abertos_v10`
  concluiu 2 s fisicos, 12 trocas e 8 processos. Ele acionou os grupos
  `casasCoupled` e `janelasAbertas` simultaneamente, com as janelas norte-1 e
  sul-1 da casa A abertas.
- A preparacao agora instala opt-in os controles adaptativos exigidos pelo
  supervisor, preserva a convencao de nome de janelas individuais da casa C e
  carrega a temperatura de ceu do contrato externo.
- O callback combina as superficies fechadas e as janelas abertas, fecha a
  ventilacao pelo ID D101 e escreve `T.in` para ambos os grupos.

### HIPOTESE E LIMITES

- A temperatura de ceu de 298,15 K e herdada do valor padrao ja existente no
  acoplador externo; nao e medicao meteorologica.
- `janelasAbertas` fornece T, qr e radiacao primaria, mas nao qDot. Para esse
  grupo o fluxo sensivel de envoltoria foi posto em zero e a troca sensivel e
  contabilizada pela vazao de ar. Portanto o ensaio verifica encanamento, nao
  plausibilidade fisica absoluta.

### Proxima entrega

- Serializar porta e escada do cenario opt-in em `aberturas_cfd.json`, depois
  repetir esta fumaca com janela--porta--escada--janela superior.

## Porta e escada serializadas no smoke CFD

### FATO

- `configuracao_aberturas.py` agora inclui as 20 portas, 40 janelas e a escada
  principal da casa C. Todos os elementos continuam fechados por padrao.
- `aberturas_cfd.json` passou a carregar `aberturas_internas`; o callback as
  resolve na mesma rede de pressao e entrega as arestas ao contrato termico.
- O caso novo `workspace/d101_cidade_e4_semantica/smoke_d101_porta_escada_v1`
  concluiu 2 s fisicos, 12 trocas e 8 processos. Na troca final, as duas
  janelas tiveram modulo 5,241038095 kg/s e porta/escada reproduziram esse
  modulo na cadeia interna.

### HIPOTESE E LIMITES

- A escada recebeu area equivalente de 4,0 m2, calculada pela projecao
  horizontal da caixa, e Cd=0,60. Sem patch interno, rho usa a media das faces
  externas da troca. Nenhum desses valores foi calibrado.
- O smoke demonstra topologia, conservacao da rede e transmissao ao modelo
  termico; nao e validacao de vazao, temperatura ou conforto absolutos.

### Proxima entrega

- Calibrar Cd/areas e obter dados medidos antes de usar aberturas em rodada
  longa ou interpretar temperaturas absolutas.

## Smoke com todas as aberturas abertas

### FATO

- `cenario_aberturas_todas.json` abre explicitamente todo o catalogo: 40
  janelas exteriores, 20 portas internas e uma escada. O padrao sem cenario
  permanece fechado.
- O caso novo `workspace/d101_cidade_e4_semantica/smoke_d101_todas_aberturas_v3`
  concluiu 2 s fisicos, 12 trocas e 8 processos. Na troca 12, a rede de 20
  zonas fechou 40 vazoes externas e 21 internas com residuo maximo de
  7,43e-10 kg/s; modulos externo/interno: 264,83 e 85,08 kg/s.
- A rede completa revelou necessidade de busca de passo na atualizacao de
  Newton; o teste unitario passou a cobrir uma rede ciclica de 20 nos.

### HIPOTESE E LIMITES

- O adaptador CFD permite residual operacional de 1e-7 kg/s e ate 1000
  iteracoes para a rede densa; o resultado final deste smoke foi mais estrito.
- As vazoes altas decorrem de areas/Cd hipoteticos e do dominio de 2 s; so
  demonstram topologia e acoplamento, nao ventilacao real.

## Cenario opt-in normalizado para 1 troca/h (2026-12-18)

### FATO

- O cenario novo `termica/cenario_aberturas_1ach.json` mantem abertas as 40
  janelas, 20 portas e a escada, sem tocar no padrao fechado nem em caso
  existente. Ele declara `Cd=0,20` e `fracao_aberta=0,01141881125` para cada
  elemento.
- Na troca 12 do smoke `smoke_d101_todas_aberturas_v3`, a entrada exterior foi
  132,413082837 kg/s. Com rho=1,2 kg/m3 e 20 zonas de 75,6 m3, isto equivale a
  262,724370708 trocas/h para o conjunto de 1.512 m3.
- O produto `Cd x area efetiva` do novo cenario e
  0,003806270417 do produto anterior. Como todas as condutancias da rede foram
  multiplicadas pelo mesmo fator, a solucao de pressao permanece a mesma e as
  vazoes escalam linearmente: 262,724370708 x 0,003806270417 = 1,000000000
  troca/h. O teste do catalogo confere os 61 elementos e o produto declarado.

### HIPOTESE E LIMITE

- A reparticao do fator em Cd=0,20 e 1,141881125% da area nominal nao vem de
  levantamento de janela, porta, escada ou ensaio de pressao. E uma regulagem
  numerica para este campo CFD de 2 s, nao uma caracterizacao de ventilacao
  residencial real.
- Antes de uma rodada longa ou interpretacao termica, executar smoke com este
  cenario e calibrar area efetiva/Cd contra medicao de vazao ou pressao.

## Tentativa de smoke CFD do cenario 1 ACH (2026-12-18)

### FATO

- O caso `smoke_d101_todas_aberturas_1ach_v2` foi gerado e submetido como job
  `7830048`. Ele abortou em `t=0,12 s` com sinal FPE (8), dentro de
  `constrainPressure`/operacao de divisao do `buoyantPimpleFoam`; a
  reconstrucao `7830049` ficou com dependencia nunca satisfeita.
- A investigacao mostrou que o caminho de smoke descartava
  `aberturas_cfd.json` e forçava a inicializacao hidrostatica. O preparador
  agora preserva o manifesto quando ele existe e `prepara_quadrantes_adaptativo.py`
  aceita `--sem-hidrostatico`; os testes de tempo e transiente passaram.
- O caso corrigido `smoke_d101_todas_aberturas_1ach_v3` confirmou no manifesto
  40 janelas, 20 portas, uma escada, Cd=0,20 e fracao=0,01141881125. Mesmo sem
  inicializacao hidrostatica, o job `7830158` abortou no mesmo instante e no
  mesmo ponto do solver; `7830159` tambem ficou dependente nunca satisfeita.
- Em ambos os abortos, a falha ocorreu antes da primeira troca callback/termica.
  Portanto nao ha vazao CFD nova e a meta de 1 troca/h so esta verificada pela
  escala analitica da rede, nao pelo smoke CFD.

### HIPOTESE E PROXIMA ACAO

- O zero usado por `constrainPressure` parece pertencer ao estado CFD inicial
  do smoke de todas as aberturas, mas essa causa ainda nao foi isolada: o
  smoke historico v3 concluiu e deve ser comparado campo a campo antes de
  alterar uma condicao de contorno.
- Nao usar estes dois abortos para inferir ventilacao ou temperatura. A proxima
  acao e reproduzir o estado inicial estavel do smoke historico em novo caso e
  testar primeiro sem mudar a lei de vazao; so depois validar o cenario 1 ACH.

## Diagnostico do estado inicial do smoke (2026-12-18)

### FATO

- A comparacao de `processor0/0` do smoke historico que concluiu com o caso
  1 ACH que abortou encontrou 303,15 K no `T` interno, contornos externos e
  referencias termicas do caso estavel, contra 293,15 K no novo caso.
- O novo smoke foi preparado para hora solar 15 h, mas
  `prepara_amanhecer.py` sempre o reinicializa em 05 h/293,15 K antes de a
  opcao posterior alterar somente a hora da radiacao. Assim, a forcante e o
  estado inicial nao representam o mesmo instante.

### HIPOTESE

- Essa inconsistencia de 10 K, junto da inicializacao observada de campos
  `externalCoupled`, e a explicacao mais provavel do FPE em
  `constrainPressure`; ainda nao e causalidade demonstrada. O teste seguinte
  deve preservar 303,15 K e repetir o smoke sem alterar Cd, areas ou patches.

## Repeticao a 303,15 K do smoke 1 ACH (2026-12-18)

### FATO

- Os preparadores aceitam agora `--temperatura-inicial`; a opcao foi propagada
  ate o caso de 20 zonas e coberta pelos testes de tempo/transiente.
- O caso novo `smoke_d101_todas_aberturas_1ach_v4` foi conferido antes da fila:
  `T` interno e entradas externas em 303,15 K; o manifesto preservou 40
  janelas, 20 portas, escada, Cd=0,20 e fracao=0,01141881125.
- Mesmo assim, o job `7830353` abortou em `t=0,12 s` dentro de
  `constrainPressure`, igual aos v2/v3. A reconstrucao `7830354` ficou com
  dependencia nunca satisfeita. A hipotese de que somente a temperatura
  inicial causava o FPE esta refutada.

### PROXIMA ACAO

- O defeito ocorre antes do callback e da primeira medicao de vazao. Comparar
  `controlDict`, campos de fluxo e caminho de decomposicao do smoke historico
  que concluiu antes de modificar qualquer condicao de contorno ou alegar
  confirmacao CFD da meta 1 ACH.
