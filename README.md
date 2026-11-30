# microclimaQuarteirao

Estudo CFD do impacto de quatro casas construidas em etapas numa rua antes
vazia de uma cidade pequena: vento, radiacao solar, temperatura e temperatura
interna de cada casa. OpenFOAM v2606.

A e B sao casas terreas com telhado de duas aguas, C e um sobrado com telhado
de duas aguas e duas zonas termicas acopladas por uma laje intermediaria
(D73-D74), e D e terrea com laje de cobertura diretamente exposta (D75).

- Plano, cenarios e geometria tipica: [`PLANO.md`](PLANO.md)
- Estado atual para retomada: [`infoParaInteligencia`](infoParaInteligencia)
- Piloto termico externo e modelo interno acoplado, incluindo prototipo
  transiente metodologico D78: [`termica/`](termica/)
- Regras de trabalho: [`CLAUDE.md`](CLAUDE.md)
- Narrativa das sessoes: [`sessoes/`](sessoes/)

Ambiente: `source ../ativar_v2606.sh`.

Para preparar o piloto transiente E4 com janelas D82 e executar duas trocas:

```bash
python3 termica/prepara_caso_externo.py familias/quarteirao/cenarios/E4 \
  workspace/teste_janelas --transiente --duracao-s 0.2 --delta-t-s 0.1 \
  --janelas-reais
bash execucao/roda_transiente_termico.sh workspace/teste_janelas 0.1
```

O destino nao pode existir. O caso inclui `case.foam` e `caso_janelas.json`.
O teste verifica o acoplamento, nao a validade fisica; limites e pendencias
estao em [`infoParaInteligencia`](infoParaInteligencia).

Para gerar uma variante E4 com janelas na geometria e na malha (D83), use
destinos novos e distintos, com o ambiente v2606 ativo:

```bash
python3 geometria/gera_geometria.py E4 --janelas --destino=workspace/geometria_com_janelas
python3 malha/gera_malha.py E4 --geometria=workspace/geometria_com_janelas \
  --destino=workspace/malha_com_janelas --resolucao=1
bash workspace/malha_com_janelas/E4/system/Allmesh
python3 termica/prepara_caso_externo.py workspace/malha_com_janelas/E4 \
  workspace/solar_08h --transiente --duracao-s 0.2 --delta-t-s 0.1 \
  --intervalo-sol-s 0.1 --janelas-reais --hora-local-h 8
bash execucao/roda_transiente_termico.sh workspace/solar_08h 0.1 \
  > workspace/log_solar_08h 2>&1
```

O `checkMesh` de E1 e E4 ainda reporta falha de concavidade; leia o log,
pois o codigo de saida nao necessariamente sinaliza essa falha. As janelas
idealizadas sao aproximadas por faces da malha. O exemplo e sintetico.

As vistas de sol direto e sombra estao em
[`geometria/figuras/sol_sombra_D83/`](geometria/figuras/sol_sombra_D83/).
Para regerar com `pvpython` do ParaView 6 no `PATH` e OSMesa, use o instante
da ultima atualizacao solar identificado no log (neste exemplo, `0.2`):

```bash
unset DISPLAY
pvpython --opengl-window-backend=OSMesa geometria/gera_vistas_sol_sombra.py \
  workspace/solar_08h 0.2 workspace/vistas_08h 0.2
```

O ultimo argumento e o tempo efetivo da ultima atualizacao solar, nao o
intervalo configurado; depois da primeira atualizacao e obrigatorio. A
visualizacao foi verificada apenas para o piloto serial com janelas,
mostra radiacao **direta**, nao total, e nao valida a meteorologia ou fisica.

O Python continua trocando dados a cada passo. Nos tempos efetivamente gravados
pelo OpenFOAM, o piloto serial salva um checkpoint conjunto, com estado Python,
retorno `T.in` e verificacao dos campos CFD e das entradas. Apos SIGTERM ou
fim normal, o comando abaixo procura o ultimo checkpoint completo:

```bash
bash execucao/roda_transiente_termico.sh CASO DELTA_T_S --retomar
```

Ele arquiva tempos e trocas posteriores em `termica_retomada_arquivo_*`,
preserva o `T` original e ajusta automaticamente `startFrom` para `latestTime`.
Requer `endTime` posterior ao checkpoint, mesma entrada, codigo, solver,
malha e configuracao numerica. Casos antigos sem checkpoint conjunto nao podem
ser retomados por este mecanismo. Para gravacao, aceita `timeStep`, `runTime`
e `adjustableRunTime` com intervalo multiplo de `deltaT`; exige `deltaT`
fixo, ASCII sem compressao e `purgeWrite 0`. Diretivas no `controlDict` nao
sao suportadas.

**A retomada continua experimental: nao usar em producao.** Exige `solverFreq
1` e intervalo solar <= metade de `deltaT`; portanto o padrao de 300 s ainda
nao e aceito para retomar. Em 0,6 s a diferenca maxima de T CFD em relacao
ao continuo foi 0,110 K, apesar da recuperacao do estado Python. SIGKILL,
falha de no e paralelo nao foram testados. Detalhes e pendencias em
[`infoParaInteligencia`](infoParaInteligencia).

O supervisor encerra solver e callback ao receber SIGINT ou SIGTERM. Para
ensaiar o efeito da relaxacao, use `--relaxacao 1` para aplicar integralmente
o retorno em cada troca; sem a opcao permanece 0,2. A retomada experimental
exige a mesma relaxacao da rodada anterior. O ensaio de 1 s sem relaxacao nao
demonstrou convergencia nem valida seu uso em uma simulacao longa.

Para ensaio transiente **paralelo**, com 8 processos CFD e um callback Python:

```bash
bash execucao/submete_termico_paralelo.sh [-n] CASO DELTA_T_S
```

O script enfileira a simulacao e uma reconstrucao `afterok`, mantendo os
`processor*/`. **Este modo nao produz checkpoint conjunto nem suporta
retomada paralela**; nao usar para producao. Cada troca ainda grava
`termica_trocas/troca_NNNN.json` e o estado corrente em `termica_estado.json`.
Quando `caso_janelas.json` declara `temperatura_ceu_K`, o supervisor paralelo
passa esse valor ao callback; se ausente, permanece o padrao de 298,15 K.

O preparador `python3 execucao/prepara_amanhecer.py BASE DESTINO` reproduz o
ensaio D88 de 05h a 09h, com 50 passos de 288 s e temperaturas iniciais de
20 C. **Esse ensaio falhou no primeiro passo**; nao e uma configuracao
validada. O diagnostico e as pendencias estao no
`sessoes/log_sessao_2026-11-27_1105.md`.

O smoke experimental com `maxCo 0.95` usa
`execucao/prepara_smoke_adaptativo.py` e o submissor
`bash execucao/submete_termico_adaptativo.sh [-n] [--longo] CASO`; a cada troca, um
functionObject publica tempo e passo CFD para o callback, que verifica a
sequencia antes de atualizar o modelo termico. O MPI usa `--bind-to none`:
os ranks compartilham as CPUs alocadas, sem afinidade exclusiva por rank.
Nao ha checkpoint conjunto
ou retomada paralela. O valor de `maxCo` controla o proximo passo a partir
do escoamento atual, nao garante que o Courant posterior sera menor que ele.
O preparador aceita `--duracao` e `--gravacoes`; `--longo` solicita 72 h na
particao `cpu`. O tempo inicial `0/` existe alem das gravacoes solicitadas.
Para o piloto de 20 C, `--hidrostatico` e opcional: inicializa a pressao do
ar como atmosfera isotermica e aplica a pressao reduzida correspondente na
saida. Rejeita parametros diferentes dos pressupostos do ensaio. Usa
`exprFixedValue`, disponivel no v2606 mas descontinuado; nao e validacao
fisica nem garante estabilidade longa. Ver
`sessoes/log_sessao_2026-11-27_1132.md`.

### Piloto experimental de 20 aposentos

Cada pavimento tem quatro quadrantes; a casa C conserva a laje entre
pavimentos. O acoplamento distribui fluxos e temperaturas pelas faces da
malha; paredes internas usam propriedades hipoteticas da parede externa e nao
ha troca de ar por portas. A inicializacao e a 20 C, as 05h. O teto do passo
parte de 0,2 s e aumenta 10% a cada 1.800 s simulados, mantendo `maxCo`.
No intervalo final de uma rodada de 24 h, o teto e aproximadamente 17,64 s;
o passo efetivo pode ser menor devido ao Courant e as gravacoes.

Com v2606 ativo, compilar a biblioteca local e preparar um destino novo:

```bash
mkdir -p workspace/bibliotecas_microclima
export FOAM_USER_LIBBIN="$PWD/workspace/bibliotecas_microclima"
wmake libso execucao/controle_passo
python3 execucao/prepara_quadrantes_adaptativo.py BASE DESTINO
bash execucao/submete_termico_adaptativo.sh -n DESTINO
```

`BASE` e um caso E4 preparado com janelas reais, como o usado no piloto
adaptativo anterior. Os padroes do preparador sao 24 h e 300 gravacoes; opcoes
`--duracao`, `--periodo`, `--gravacoes` e `--hora-inicial` permitem smoke
curto em outros horarios. O job carrega
a biblioteca de `workspace/bibliotecas_microclima`. O limitador usa
`writeControl runTime` e limita o passo depois do controle de Courant; nao
usar `adjustableRunTime`, que pode elevar o passo acima do teto.
O submissor so enfileira simulacao e reconstrucao; o pos-processamento deve
ser enfileirado apos a reconstrucao, conforme abaixo. Para 24 h, o intervalo
e 288 s e o numero de quadros 300.

O smoke MPI de 8 s passou, inclusive com degraus fora dos tempos de escrita.
Nao prova estabilidade de 24 h, convergencia temporal ou validade fisica.
Nao ha retomada paralela; `--longo` solicita 72 h, nao tempo ilimitado.
Para solicitar outro limite na particao `cpu`, usar `--tempo 7-00:00:00`
no lugar de `--longo`; a aceitacao do limite depende da fila e das politicas
do cluster. Nao ha estimativa validada de duracao da rodada de 24 h. No
ciclo de 05h a 05h o `solarCalculator` nativo usa uma direcao diferente da
referencia apos meia-noite; a diferenca de irradiancia foi desprezivel nas
condicoes particulares deste ciclo. Isso nao valida outros horarios ou dias.
Veja limites e evidencias em [`infoParaInteligencia`](infoParaInteligencia).

Para pos-processar os 50 tempos de 288 s, apos conclusao da rodada:

```bash
python3 geometria/gera_videos_termicos_paralelos.py CASO DESTINO
```

O destino nao pode existir. O script le os oito `processor*/`, gera dois
MP4 de 50 quadros a 2 quadros/s e um PNG com as temperaturas internas. As
escalas dos videos sao fixas ao longo da rodada; o solar e o fluxo direto
absorvido, sem parcela difusa. O script exige todas as gravacoes e a troca
termica final. Em fila, `execucao/pos_termico_adaptativo.slurm` aceita raiz,
caso e destino e pode ser submetido com `afterok` da reconstrucao.
Para o piloto de 24 h com 300 gravacoes, usar
`python3 geometria/gera_videos_termicos_paralelos.py CASO DESTINO --intervalo 288 --quadros 300`;
no job de pos-processamento, passar `288 300` apos raiz, caso e destino.
