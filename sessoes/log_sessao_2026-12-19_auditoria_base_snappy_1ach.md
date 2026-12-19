# Auditoria reprodutivel: base Snappy e smoke 1 ACH

Data: 2026-12-19.

## Objetivo

Recriar a malha Snappy E4 sem reutilizar `polyMesh`, preparar uma base solar
as 15 h a partir dela e isolar o efeito do manifesto de aberturas 1 ACH. A
auditoria tambem confere o ambiente executavel, as bibliotecas locais, os
campos e patches iniciais e os mecanismos de relaxacao termica e da rede de
pressao.

## Controle experimental verificado

A malha foi criada em
`workspace/d101_cidade_e4_semantica/auditoria_base_snappy_1ach/malha/E4`,
copiando somente `system/` e `constant/triSurface/` da fonte E4. Antes de
`Allmesh`, `polyMesh` nao existia. As 25 entradas copiadas tiveram MD5 igual
a fonte. Apos `blockMesh`, `snappyHexMesh`, `topoSet`, `createPatch` e
`changeDictionary`, os cinco arquivos fundamentais de `polyMesh` tiveram o
mesmo MD5 da malha E4 anterior (`points`, `faces`, `owner`, `neighbour` e
`boundary`): 0 % de arquivos distintos.

`checkMesh` preservou a ressalva conhecida: 3.545 celulas concavas e uma
checagem falha; o determinante minimo foi 0,125. Nao se declarou a malha
`Mesh OK` por isso.

A base `base_todas_aberturas` foi preparada da malha nova com 40 patches de
janelas/80 faces, area medida de 81,099 m2 e erro geometrico maximo de
7,96 %. Os MD5 de `0/T`, `0/U`, `0/k`, `0/epsilon`,
`constant/radiationProperties` e `caso_janelas.json` coincidem com a
referencia solar v3 historica.

| Comparacao de derivados coerentes | Verificacao | Resultado |
|---|---|---|
| `0/` | MD5 de 8 arquivos | 0 distintos (0 %) |
| `constant/` | MD5 de 17 arquivos | 0 distintos (0 %) |
| `system/` | MD5 de 8 arquivos | 0 distintos (0 %) |
| `caso_janelas.json` e `caso_quadrantes.json` | MD5 | 0 distintos (0 %) |
| `aberturas_cfd.json` | MD5 | unica diferenca planejada: v3 `09f59a197c380e1c6e6d30b708ee26f5`; 1 ACH `c448965db17e72b268f97d142d9efc8e` |
| Processos CFD | `numberOfSubdomains` | 8 nos dois casos (0 % de variacao) |

Os casos controlados sao
`smoke_v3_coerente_final` e `smoke_1ach_coerente_final`, sob o diretorio de
auditoria. Ambos passaram por `roda_termico_adaptativo.py --validar` e pela
submissao seca antes da execucao.

## Ambiente e bibliotecas

Foi carregado `../ativar_v2606.sh`: `WM_PROJECT_VERSION=v2606`,
`WM_OPTIONS=linux64GccDPInt32Opt` e `WM_MPLIB=SYSTEMOPENMPI`. Estao
disponiveis os executaveis usados pela cadeia: `blockMesh`, `snappyHexMesh`,
`topoSet`, `createPatch`, `changeDictionary`, `checkMesh`, `setExprFields`,
`decomposePar`, `reconstructPar`, `buoyantPimpleFoam`, `foamDictionary`,
`wmake`, `mpirun`, `sbatch`, `squeue` e `sacct`.

As tres bibliotecas locais necessarias existem e resolvem todas as
dependencias em `ldd`: `libmicroclimaControlePasso.so`,
`libmicroclimaAcoplamentoEsparso.so` e `libmicroclimaZonas.so`. Python
3.6.8 e matplotlib 3.0.3 tambem estao presentes. `foamListFunctionObjects`
nao esta instalado, mas nao e chamado pela cadeia; os function objects
efetivamente configurados carregaram durante as rodadas.

## FATO

- A preparacao de smoke para horario diferente de 05 h reinicializava campos
  de vento/turbulencia, temperatura dos patches, forcantes termicas e
  radiacao para o amanhecer. Isso misturava a forcante solar de 15 h com um
  estado de 05 h.
- Os preparadores agora preservam integralmente o estado inicial calculado
  pela base quando `hora_inicial != 5`, alterando apenas os controles curtos
  da rodada. O teste de regressao confere a preservacao binaria de `0/T` e
  `caso_janelas.json`; a auditoria no caso real conferiu os oito campos, as
  constantes e os dicionarios listados na tabela.
- A referencia v3 coerente concluiu 2 s e 12 trocas: simulacao `7832995`
  (`COMPLETED`, 35 s, 8 processos) e reconstrucao `7832996` (`COMPLETED`,
  12 s).
- O 1 ACH coerente falhou no job `7832997` (`FAILED`, 32 s, 8 processos) ao
  iniciar a troca 8, depois de atingir `Time = 1.39584`; fez 7 trocas, isto
  e 58,333 % das trocas da referencia e 69,792 % de 2 s. A reconstrucao
  `7832998` ficou pendente por dependencia nao satisfeita.
- O erro exato foi `ERRO: Newton da rede de pressao nao reduziu o residuo`.
  Nao houve nova excecao de ponto flutuante no ponto inicial. Logo, esta
  rodada separa a incoerencia de inicializacao da falha posterior de rede.
- A rede de pressao nao possui fator escalar de relaxacao configuravel: usa
  Newton com Jacobiano por diferenca finita e busca de passo deterministica
  de 1 ate 1/1024. O fracasso da busca no 1 ACH prova que essa salvaguarda
  nao e suficiente para esse estado transiente.
- A relaxacao termica configurada e 0,20. A referencia v3 completou sob esse
  valor, e os testes de abertura e de orientacao passam; isso mostra
  operacionalidade no caso de referencia, nao uma calibracao geral.

## HIPOTESE

O baixo produto `Cd x area efetiva` do manifesto 1 ACH torna a rede de
pressao mais dificil de resolver quando acoplada aos campos CFD evoluidos.
Ainda nao ha evidencia para atribuir a falha a uma abertura, zona, passo de
tempo ou aproximacao do Jacobiano especificos. Reduzir a relaxacao termica
nao e um corretivo justificado para esse erro, porque ele ocorre no Newton da
rede e nao no retorno termico relaxado.

## Verificacoes de codigo

Passaram: `py_compile` dos arquivos alterados,
`verificacao/termica/testa_transiente.py`,
`verificacao/termica/testa_tempo_adaptativo.py`,
`verificacao/termica/testa_aberturas.py` (9 testes) e
`verificacao/termica/testa_ensaios_aberturas_orientacao.py`.

## Pendencias

1. Instrumentar a rede de pressao para registrar residuo, vetor de pressao e
   tentativa de passo no ponto de falha, sem mudar simultaneamente a lei de
   vazao.
2. Definir e testar uma estrategia de convergencia da rede (por exemplo,
   passo inicial mais conservador ou alternativa ao Jacobiano por diferenca
   finita) em ensaio de diferenca unica.
3. Nao usar o 1 ACH para resultado fisico enquanto ele nao concluir a rodada
   controlada de 2 s e uma extensao de estabilidade apropriada.

## Repeticao basal: 05 h por 4 s

Por solicitacao posterior, foram preparados em
`workspace/d101_cidade_e4_semantica/auditoria_base_snappy_1ach/smokes_05h_4s/`
os casos `smoke_v3_05h_4s` e `smoke_1ach_05h_4s`. Ambos usam hora local
05:00:00, ceu a 293,15 K, `Uref=0,25 m/s`, 4 s, quatro gravacoes e oito
subdominios. O perfil hidrostatico padrao foi aplicado.

### Controle experimental verificado

| Grupo | Arquivos | MD5 distintos v3 x 1 ACH | Variacao |
|---|---:|---:|---:|
| `0/` | 8 | 0 | 0 % |
| `constant/` | 17 | 0 | 0 % |
| `system/` | 8 | 0 | 0 % |
| `caso_janelas.json` | 1 | 0 | 0 % |
| `caso_quadrantes.json` | 1 | 0 | 0 % |
| `aberturas_cfd.json` | 1 | 1 | 100 % planejado |

Os MD5 do manifesto foram `09f59a197c380e1c6e6d30b708ee26f5` (v3) e
`c448965db17e72b268f97d142d9efc8e` (1 ACH). Ambos os casos passaram pela
validacao e pela submissao seca antes da fila.

### FATO

- A referencia v3 (`7832999`) e o 1 ACH (`7833001`) falharam em 20 s de
  relogio, com `ExitCode 8:0`, oito processos e o mesmo ultimo instante
  `Time = 0.12` s.
- Nenhum dos dois chegou a uma troca do callback termico; portanto a rede de
  pressao, a relaxacao termica e o manifesto de aberturas ainda nao foram
  avaliados por esta repeticao.
- O erro comum e `Floating point exception` no
  `Foam::constrainPressure`, durante a primeira iteracao PIMPLE. As
  reconstrucoes dependentes `7833000` e `7833002` foram canceladas, pois as
  simulacoes haviam falhado.

### Parecer

O smoke de 05 h e um controle basal apropriado de reprodutibilidade, mas o
preparador hidrostatico atual nao passa esse controle nesta base. Como v3 e
1 ACH falharam de modo indistinguivel antes do acoplamento, seria incorreto
atribuir esse resultado ao 1 ACH ou usá-lo para aprovar a rede de nos. O smoke
solar de 15 h continua sendo o unico que exerceu a rede: nele o v3 concluiu e
o 1 ACH falhou posteriormente no Newton.

### HIPOTESE

O perfil hidrostatico de 05 h pode deixar `p` e `p_rgh` internamente
incoerentes: o preparador recalcula o campo de `p`, mas so escreve a expressao
hidrostatica no contorno norte de `p_rgh`. A sequencia e compativel com o
local da FPE, mas ainda nao e prova causal.

### Pendencias adicionais

4. Verificar em ensaio isolado a consistencia de `p`, `p_rgh`, `rho` e `gh`
   no instante inicial de 05 h, incluindo o campo interno de `p_rgh`.
5. So depois de esse controle v3 concluir 4 s, repetir o 1 ACH como diferenca
   unica e comparar a estabilidade da rede de pressao.
