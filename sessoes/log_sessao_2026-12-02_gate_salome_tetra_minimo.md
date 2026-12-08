# Gate minimo SALOME--UNV--OpenFOAM

Data: 2026-12-02

## Escopo executado

Na frente `PENDENTE-salome-tetra-contrato-semantico`, foram preparados os
insumos do gate minimo sem alterar a D93, outro caso CFD, leis de vazao ou
acoplamento fluidodinamico:

- `geometria/salome_tetra/gera_malha_tetra_minima.py`: entrada batch do
  SALOME para um cubo de ar com malha tetraedrica e seis grupos de fronteira.
- `geometria/salome_tetra/contrato_minimo_salome.json`: contrato de uma zona
  que associa a entidade estavel de parede ao grupo fisico
  `salome_parede_teste` e ao patch OpenFOAM de mesmo nome.
- `malha/salome_tetra/converte_unv_minimo.sh`: gera um caso descartavel,
  executa `ideasUnvToFoam`, `checkMesh`, a verificacao tetra e o extrator do
  inventario semantico, alem de MD5 dos insumos e da `polyMesh`.
- `malha/salome_tetra/verifica_tetra.py`: confere faces triangulares e quatro
  faces por celula; esses sao os dois criterios topologicos exigidos para o
  gate de tetraedros.

## Verificacoes executadas

- `py_compile` passou para os dois scripts Python novos.
- O validador da Fase 0 aceitou o contrato minimo SALOME.
- `bash -n` aceitou o conversor.
- A D93 foi rejeitada pelo verificador tetra, como esperado: 98.125 celulas
  tinham numero de faces diferente de quatro e 304.031 das 304.097 faces nao
  eram triangulares.

## Ambiente de conversao verificado

Foram inspecionados os caminhos fornecidos para a frente:

- `/nethome/dados/chave/br79/OpenFOAM/salome9-14/` contem somente
  `documentation/`, `geom/`, `kernel/`, `scripts/` e `smesh/`. O launcher
  `kernel/bin/appli/salome --help` falha antes de iniciar com `Fail to locate
  python* in /nethome/dados/chave/br79/OpenFOAM/salome9-14/lib`; esse
  diretorio `lib/` nao existe. Logo, este caminho nao e uma instalacao SALOME
  inicializavel nesta maquina.
- `/nethome/dados/chave/br79/OpenFOAM/salomeToOpenFOAM-EastEriq/` e o
  exportador direto de malha por API SALOME, origem
  `https://github.com/EastEriq/salomeToOpenFOAM.git`, revisao
  `0e01b608a813228ea0a5d80970f6486d61691725` (2019-06-04). Ele tambem requer
  `import salome` em uma sessao SALOME funcional. Portanto e uma alternativa
  a avaliar no gate, nao um conversor independente do SALOME nem evidencia de
  compatibilidade v2606.
- Apos `source /nethome/dados/chave/br79/OpenFOAM/br79-v2606/ativar_v2606.sh`,
  `ideasUnvToFoam -help` identificou OpenFOAM-v2606 API 2606, build
  `_481094fdf3-20260618`, e confirmou a entrada `.unv`. `checkMesh` esta no
  mesmo ambiente. O script de gate passou a carregar esse ativador de modo
  explicito antes da conversao; `bash -n` passou depois da alteracao.
- `/nethome/dados/chave/br79/OpenFOAM/paraview6/` oferece ParaView e leitor
  MED, mas nao foi adotado como conversor de malha para OpenFOAM: nao preserva
  por si so a semantica grupo SALOME--patch que o gate precisa demonstrar.

## Bloqueio inicial e pendencias

Neste ponto inicial ainda nao existia UNV produzido pelo SALOME. Por isso a
conversao real, a preservacao de grupos e nomes, `checkMesh`, a demonstracao
tetraedrica e o inventario da malha importada ainda nao tinham sido
executados. Essa pendencia foi resolvida na execucao registrada abaixo; nao
declarar equivalencia com a D93 apenas com este gate minimo.

Para retomar, disponibilizar o comando SALOME ou o caminho de uma instalacao
completa e executar o script batch com `SALOME_UNV` em destino novo; depois
rodar o conversor para um destino novo em `workspace/` e comparar o inventario
emitido com a fixture D93 da Fase 0. As diferencas de areas e de numero de
faces devem ser medidas e registradas, sem mudar IDs, zonas conectadas ou
papeis.

## Execucao do gate minimo

O SALOME completo foi localizado em
`/nethome/dados/chave/br79/OpenFOAM/SALOME-9.14.0/`; `salome --help` e a
execucao em terminal com `salome -t` funcionaram. A primeira execucao revelou
que a combinacao explicita de algoritmos deixava a hipotese 1D sem parametro.
O gerador foi corrigido para `NETGEN_1D2D3D`. A exportacao UNV do SALOME 9.14
retorna `None` mesmo quando cria o arquivo, por isso a verificacao do gerador
passou a conferir a existencia do UNV.

A conversao usa o ativador v2606 antes de `ideasUnvToFoam` e `checkMesh`. O
ativador examina argumentos posicionais da shell; o conversor os limpa antes
do `source`, e desabilita `nounset` somente enquanto o ambiente oficial e
carregado. O dicionario minimo de `fvSchemes` tambem foi completado para o
`checkMesh` v2606.

O artefato final do gate curto e
`workspace/alternativa_salome_tetra_D93/gate_minimo_openfoam_v3/`, gerado a
partir de `gate_minimo_salome_tetra_sucesso_v2.unv`. Fatos medidos:

- `ideasUnvToFoam` preservou os seis grupos como patches:
  `salome_solo`, `salome_topo`, `salome_entrada`, `salome_saida`,
  `salome_lateral_oeste` e `salome_parede_teste`.
- A malha importada tem 21 pontos, 74 faces, 28 celulas e seis patches. O
  verificador independente confirmou 28 celulas com quatro faces e nenhuma
  face nao triangular; portanto ela e exclusivamente tetraedrica.
- O inventario semantico foi emitido. Para a entidade estavel
  `entidade:teste/terreo/parede/parede-teste`, ele registra grupo e patch
  `salome_parede_teste`, seis faces, area medida 4,0 m2, a zona
  `zona:teste/terreo/sala`, os dois papeis e SHA-256 de `points`, `faces` e
  `boundary`. Os MD5 do UNV, contrato e arquivos da `polyMesh` estao em
  `gate_minimo_openfoam_v3/md5sum.txt`.

## Limitacao atual

`checkMesh -allTopology -allGeometry` executou, confirmou topologia, volume
total de 8 m3 e demais testes de geometria, mas terminou com uma verificacao
falha: oito celulas com determinante abaixo de 0,001. Portanto este gate
demonstrou a cadeia SALOME--UNV--OpenFOAM e o contrato semantico, mas a malha
ainda nao e aceita como base para CFD. Nao foram executados solver serial,
MPI, acoplamento termico ou comparacao fisica com D93.

Pendencia imediata: ajustar a configuracao/algoritmo volumetrico no SALOME
ate `checkMesh` terminar sem falhas; somente depois repetir o inventario e
avancar para os testes curtos do caso alternativo.

## Handoff para a Fase 0 multizona

O contrato minimo SALOME foi novamente validado pelo validador da Fase 0, e a
suite Python da frente multizona passou. O artefato a consumir pela outra
frente e
`workspace/alternativa_salome_tetra_D93/gate_minimo_openfoam_v3/inventario_semantico.json`.
Ele foi conferido quanto a cadeia semantica completa:

`entidade:teste/terreo/parede/parede-teste` ->
`salome_parede_teste` -> `salome_parede_teste` ->
`zona:teste/terreo/sala`, com area medida de 4,0 m2 e origem
`SALOME-OpenFOAM`.

Este handoff valida somente a estrutura independente da origem. A fixture
`microclimaQuarteiraoCpp/testes/dados/rede_multizona/inventario_d93_snappy.json`
permanece a referencia estrutural da D93/snappy, com 75 entidades. Nao ha
equivalencia geometrica, de areas ou de quantidade de entidades entre o cubo
minimo e a D93; essa comparacao fica para a reproducao SALOME da geometria de
referencia.

## Tentativa de entrega D93 equivalente

### Fatos verificados

- `geometria/salome_tetra/gera_geometria_d93_salome.py` criou no SALOME o
  solido de ar exterior com a caixa e os quatro edificios E4 da D93, lendo
  `geometria/gera_geometria.py` e seus parametros. O BREP produzido e
  `workspace/alternativa_salome_tetra_D93/geometria_d93_v2.brep`.
- `geometria/salome_tetra/gera_contrato_d93_salome.py` leu somente a
  topologia canonica de `workspace/D93_quadrantes_24h_preparado/caso_quadrantes.json`;
  gerou `geometria/salome_tetra/contrato_d93_salome.json`, validado pelo
  validador da Fase 0, com 75 entidades, 47 vinculos e cadeia explicita
  `entidade -> grupo_fisico_salome -> patch_openfoam -> zonas`.
- O primeiro meshing NETGEN no SALOME, com tamanho maximo de 2 m, terminou.
  A classificacao por coordenadas criou 58 dos 59 grupos D93; faltou somente
  `casa_C_janela_sul_superior`. Antes disso foram corrigidos 12 triangulos de
  frontao, que pertencem a paredes acima do beiral. Como grupo vazio nao e
  um patch semantico valido, o UNV nao foi exportado.
- O segundo meshing, com 1 m para obter faces em toda janela 2 x 1 m,
  permaneceu ativo por 600 s e consumiu cerca de 3,6 GB sem escrever UNV; o
  `timeout` encerrou o ensaio. Nao houve importacao, `checkMesh`, inventario
  medido ou execucao CFD dessa tentativa.

### Decisao de projeto

Os grupos foram definidos no SMESH por classificacao geometrica de faces,
usando nomes D93 e coordenadas parametrizadas; indices de elementos servem
somente para compor o grupo local e nao entram no contrato. Areas serao
extraidas da polyMesh importada quando existir UNV completo.

### Limitacao e pendencia

Esta nao e uma entrega da malha D93: ainda falta uma estrategia de tamanho
local ou particao CAD das janelas que garanta os 59 grupos sem tornar o
meshing global de 1 m uma rodada longa. O portao da Fase 0 permanece aberto;
nao declarar `checkMesh` aprovado, equivalencia geometrica/fisica, nem iniciar
testes serial, MPI ou acoplamento.

## Refinamento local implementado

### Fatos verificados

- A geometria SALOME passou a ter uma caixa interna conforme
  `[-20,20] x [-44,44] x [0,16] m`. Ela nao toca o contorno externo: cria
  somente faces internas e preserva a caixa D93 e os obstaculos.
- O NETGEN recebeu tamanho maximo de 8 m no campo distante e 1 m no solido
  interno, sem refino global. O artefato
  `workspace/alternativa_salome_tetra_D93/malha_d93_refino_local_v4.unv`
  contem 341.066 tetraedros e 59 grupos SMESH.
- A cadeia UNV -> `ideasUnvToFoam` funcionou em
  `workspace/alternativa_salome_tetra_D93/openfoam_refino_local_v2/`.
  A malha importada preservou 59 patches; `verifica_tetra.py` confirmou
  somente tetraedros. `checkMesh` mediu bounding box `(-52,-76,0)` a
  `(52,156,56)` m e volume total `1,34933e6 m3`.
- `checkMesh` ainda falhou em uma unica verificacao: 333 celulas com
  determinante abaixo de 0,001. Os demais testes topologicos e geometricos
  passaram; nao se trata de grupo ausente nem de refino indevidamente global.

### Pendencia

O proximo ajuste e de qualidade da transicao/refinamento tetraedrico. Ate
`checkMesh` terminar sem falhas, esta malha nao e aceita para CFD nem fecha o
portao da Fase 0.

## Niveis espaciais da D93/snappy aplicados

As tres caixas de `familias/quarteirao/cenarios/E4/system/snappyHexMeshDict`
foram reproduzidas no CAD SALOME sem mudar a geometria: nivel 1
`[-52,52] x [-76,76] x [0,44]`, nivel 2 `[-37,37] x [-61,61] x [0,30]` e
nivel 3 `[-22,22] x [-46,46] x [0,16]` m. As hipoteses NETGEN foram 8, 4, 2 e
1 m, respectivamente, do campo distante ao nivel 3.

Fatos medidos no artefato `malha_d93_niveis_snappy_v1.unv`: 593.446
tetraedros, 59 grupos e importacao OpenFOAM valida em
`openfoam_niveis_snappy_v1/`. A caixa, o volume total de `1,34933e6 m3` e a
topologia tetraedrica passaram. O `checkMesh` ainda falhou somente por 409
determinantes abaixo de 0,001, portanto a aplicacao literal das caixas D93
nao e suficiente para a qualidade tetraedrica NETGEN; nao declarar sucesso.

## Tentativa por superficie e transicao gradual

### Fatos verificados

- O gerador `geometria/salome_tetra/gera_malha_d93_salome.py` passou a aceitar
  a estrategia `superficie`: discretizacao 1D de fundo, pele 2D das casas a
  1 m e tetraedrizacao 3D NETGEN a 6 m no campo distante. Nao ha caixas ou
  interfaces volumetricas artificiais nessa variante. Os nomes dos 59 grupos
  continuam ser classificados semanticamente antes da exportacao UNV.
- Com 50 passos de otimizacao, o artefato
  `workspace/alternativa_salome_tetra_D93/malha_d93_superficie_gradual_v6.unv`
  conteve 46.872 tetraedros. Em
  `workspace/alternativa_salome_tetra_D93/openfoam_superficie_gradual_v3/`,
  `ideasUnvToFoam` preservou 59 patches; o verificador independente encontrou
  46.872 celulas de quatro faces e nenhuma face nao triangular.
- O `checkMesh -allTopology -allGeometry` dessa importacao confirmou caixa
  `(-52,-76,0)`--`(52,156,56)` m e volume `1,34933e6 m3`. Todos os testes,
  exceto determinante, passaram: aspecto maximo 17,66, nao-ortogonalidade
  maxima 78,58 graus e skewness maximo 1,222. Restaram 52 celulas com
  determinante abaixo de 0,001; elas se concentram nos cantos vivos de
  paredes, beirais e cumeeiras das casas.
- A tentativa `superficie_integrada`, que delega tamanhos locais de face a uma
  unica hipotese NETGEN 1D2D3D, foi executada mas piorou para 401
  determinantes baixos. A pele de 0,5 m tambem foi medida: 121.985 tetraedros,
  976 determinantes baixos, 1.480 faces severamente nao ortogonais e duas
  faces de baixo peso. Nenhuma das duas e candidata.

### Comparacao de contagem

| Variante | Tetraedros | Variacao contra D93 (98.125 celulas) | Determinantes < 0,001 |
|---|---:|---:|---:|
| D93/snappy (referencia) | 98.125 | 0,0% | nao reavaliado nesta sessao |
| caixas 8--4--2--1 m | 593.446 | +504,8% | 409 |
| superficie 1--6 m, 50 otimizacoes | 46.872 | -52,2% | 52 |
| superficie 0,5--6 m, 50 otimizacoes | 121.985 | +24,3% | 976 |

### Decisao de projeto

Manter a variante `superficie` como a base de menor contagem e melhor
qualidade entre os ensaios. O limite do `checkMesh` nao foi alterado nem
suprimido; a malha ainda nao e apta para CFD, teste serial, MPI ou
acoplamento termico. Celulas mistas nao foram introduzidas, pois violariam o
requisito atual de malha exclusivamente tetraedrica.

### Pendencia

Projetar uma transicao tetraedrica local nos cantos (por exemplo, particao CAD
ou envelopes de proximidade somente ao redor das casas) que elimine os 52
determinantes baixos sem retornar ao refinamento volumetrico global. Depois,
repetir conversao, `checkMesh`, inventario com areas medidas e comparacao
estrutural com a D93.

## Envelopes CAD locais rejeitados

Foi implementada e medida uma geometria SALOME alternativa com envelopes
locais em torno de cada casa. Os envelopes nao tocam a fronteira D93 e apenas
particionam o mesmo volume fluido; a classificacao semantica continuou a
produzir os 59 grupos esperados.

O envelope simples, de 1 m em volta das casas, foi malhado a 1 m, com o campo
distante a 6 m. O UNV teve 71.796 tetraedros. A importacao em
`workspace/alternativa_salome_tetra_D93/openfoam_envelopes_v1/` preservou os
59 patches, a caixa D93 e o volume `1,34933e6 m3`, mas `checkMesh` encontrou
317 determinantes abaixo de 0,001.

O envelope duplo usou uma casca interna de 1 m, anel intermediario de 3 m e
campo distante de 6 m. Produziu 67.073 tetraedros e foi convertido em
`workspace/alternativa_salome_tetra_D93/openfoam_envelopes_duplos_v1/`.
Topologia, caixa, volume, skewness e nao-ortogonalidade passaram; restaram
319 determinantes abaixo de 0,001. A particao volumetrica, portanto, piorou
o indicador comparada aos 52 da estrategia por superficie.

Decisao: rejeitar ambos os envelopes como candidatos. Eles nao alteram a D93,
mas tambem nao fecham o portao. A estrategia por superficie permanece a melhor
e nenhuma rodada CFD, serial, MPI ou de acoplamento foi iniciada.

## Tentativa MG-Tetra/MeshGems bloqueada pela instalacao

O SALOME 9.14 instalado contem os plugins `MG-CADSurf` (BLSURF) e `MG-Tetra`
(GHS3D). Foi acrescentado ao gerador o seletor experimental
`SALOME_MESHER=mgtetra`, com superficie MG-CADSurf, tamanho local de 1 m nas
casas, tamanho 6 m no restante, e volume MG-Tetra em otimizacao forte. O
MG-CADSurf iniciou, mas falhou antes de criar a pele por nao carregar:

`/home/salome-public/prerequis/LICENCE/libSalomeMeshGemsKeyGenerator-2.15-1-CO7.so`.

Para separar superficie de volume, foi testado tambem
`SALOME_MESHER=mgtetra_superficie_netgen`: a superficie NETGEN foi gerada com
3.613 nos e o `mg-tetra.exe` foi iniciado. O volume falhou pela mesma
biblioteca ausente, sem UNV de saida. Portanto nao e um problema da malha
NETGEN de superficie nem da conversao OpenFOAM, e sim dependencia/licenca
incompleta da instalacao MeshGems. Nenhum caso CFD foi alterado ou executado.

Pendencia externa: disponibilizar essa biblioteca/licenca em uma instalacao
SALOME autorizada, ou escolher outro gerador tetra que preserve grupos SMESH e
exporte UNV. Ate entao, a melhor evidencia continua a variante NETGEN por
superficie, que nao passa `checkMesh` por 52 determinantes baixos.

## Criterio de tipo de celula revisto pelo autor

O autor retirou a exigencia de que a variante contenha somente tetraedros. A
referencia D93 e os requisitos de grupos semanticos, caixa, volume, conversao
para OpenFOAM e `checkMesh` permanecem inalterados. Daqui em diante, cada
candidato devera declarar as contagens por tipo de celula e nao podera afirmar
equivalencia fisica antes dos testes previstos.

O plugin `HYBRIDPlugin` do SALOME foi verificado como candidato a malha mista:
ele oferece nucleos tetra-dominante, hexa-dominante e cartesiano. A propria
documentacao instalada informa que usa MeshGems-Hybrid comercial e requer
licenca. Como BLSURF e MG-Tetra ja falharam pela ausencia de
`libSalomeMeshGemsKeyGenerator-2.15-1-CO7.so`, nao foi iniciado um ensaio
HYBRID redundante: sem essa dependencia, ele nao e um caminho executavel nesta
instalacao. A pendencia e obter uma instalacao/licenca MeshGems funcional ou
selecionar outro mesher que produza formato conversivel e preserve os grupos.

## Gate minimo Gmsh--OpenFOAM com celulas mistas

O Gmsh 4.10.3 que acompanha o SALOME foi executado com o ambiente correto:

```text
SALOME-9.14.0/salome shell -- BINARIES-CO7/gmsh/bin/gmsh --version
```

O binario nao funciona chamado diretamente porque nao recebe as bibliotecas
SALOME; pelo `salome shell` respondeu `4.10.3`. O arquivo de entrada proprio
`geometria/salome_tetra/teste_gmsh_misto_minimo.geo` cria um cubo de 2 m com
seis grupos fisicos de superficie e um volume, e usa transfinito/recombinacao
para produzir hexaedros. Ele nao copia geometria, malha ou dicionarios da D93.

O Gmsh produziu `gate_minimo_gmsh_misto_v1.msh` em MSH2. O `gmshToFoam` do
OpenFOAM v2606 preservou os grupos como os patches `salome_entrada`,
`salome_saida`, `salome_lateral_oeste`, `salome_lateral_leste`, `salome_solo`
e `salome_topo`, e preservou o volume como cellZone `salome_ar`.
`checkMesh -allTopology -allGeometry` em
`workspace/alternativa_salome_tetra_D93/gate_minimo_gmsh_misto_openfoam_v1/`
terminou com `Mesh OK`: 125 pontos, 240 faces, 64 hexaedros, zero tetraedros,
volume total 8 m3, nao-ortogonalidade e skewness maximas zero e determinante
minimo 0,125. Os MD5 do `.geo`, `.msh` e cinco arquivos `polyMesh` estao em
`gate_minimo_gmsh_misto_openfoam_v1/md5sum.txt`.

Foi feito tambem um cubo tetraedrico Gmsh como controle de conversao. Seus seis
grupos foram preservados, mas 399 tetraedros deixaram 48 determinantes abaixo
de 0,001 no `checkMesh`; ele nao e candidato. O sucesso hexaedrico prova a
cadeia Gmsh MSH2 -> `gmshToFoam` v2606 para celulas nao tetraedricas, mas nao
reproduz ainda a geometria, grupos termicos, areas ou acoplamento da D93.

## Candidato D93 Gmsh gradual, revisao v2

### Fatos verificados

- O BREP SALOME `workspace/alternativa_salome_tetra_D93/geometria_d93_v2.brep`
  foi importado pelo Gmsh 4.10.3 dentro de `salome shell`. O inventario
  `inventario_brep_gmsh_d93_v1.json` mediu um volume e 29 superficies: seis
  da caixa externa e 23 de edificios. Portanto, as janelas nao existem como
  faces CAD separadas nesse BREP.
- `gera_malha_d93_gmsh.py` gerou um MSH2 a partir desse BREP, com tamanho
  caracteristico de 1 m junto aos edificios, transicao por distancia ate 8 m
  a 20 m e campo distante de 8 m. O arquivo intermediario tem 44.845 tetras.
- `reclassifica_fronteira_d93_msh.py` atribuiu os 59 patches D93 pelos centros
  dos elementos de fronteira, sem usar tags OCC, indices de celula, pontos ou
  faces como identidade. A revisao corrigida
  `d93_salome_gmsh_semantico_v2.msh` foi importada por `gmshToFoam` v2606 em
  `openfoam_gmsh_gradual_semantico_v2/`.
- `checkMesh -allTopology -allGeometry` terminou com `Mesh OK`: 9.944 pontos,
  94.331 faces, 44.845 celulas, 59 patches, caixa `(-52,-76,0)`--
  `(52,156,56)` m, volume `1,34933e6 m3`, aspecto maximo 5,2058,
  nao-ortogonalidade maxima 52,4882 e skewness maxima 0,714862.
  `tipos_celula.json` confirmou 44.845 celulas tetraedricas, nenhuma celula
  de numero de faces diferente de quatro e nenhuma face nao triangular.
- `inventario_semantico.json` foi gerado com as 75 entidades do contrato. Os
  MD5 da geometria, dois MSH e dos cinco arquivos `polyMesh` da alternativa,
  alem dos cinco arquivos da referencia D93 somente para comparacao, estao em
  `md5sum_alternativa_e_referencia.txt`.
- O comparador contra
  `microclimaQuarteiraoCpp/testes/dados/rede_multizona/inventario_d93_snappy.json`
  reportou 47 divergencias de area/vinculo; a maior diferenca absoluta e
  1,372668971 m2. Nao houve divergencia de ID semantico reportada.

### Hipotese e decisao de projeto

A funcao de tamanho por distancia e uma aproximacao da intencao de transicao
gradual da D93/snappy, e nao uma reproducao de suas celulas cartesianas. A
reetiquetagem pos-malha foi usada apenas para testar a cadeia SALOME--Gmsh--
OpenFOAM com todos os nomes semanticos enquanto o BREP nao contem recortes CAD
de janela.

### Limitacoes e pendencias

As janelas foram classificadas pelo centro das faces triangulares; suas
fronteiras nao sao conformes aos retangulos das janelas no CAD. As areas de
janela e das paredes complementares, portanto, ainda nao sao aceitaveis para
o acoplamento termico. O `checkMesh` aprovado fecha somente o portao de
qualidade e conversao dessa malha candidata; nao autoriza teste CFD, MPI ou
acoplamento, e nao declara equivalencia fisica com a D93. O proximo trabalho
e particionar no CAD as fachadas pelos contornos de janela (ou produzir BREP
equivalente com essas faces) e repetir inventario/comparacao.

## Particao CAD das janelas e candidato v1

### Fatos verificados

- `gera_geometria_d93_salome.py` recebeu a opcao `SALOME_PARTICAO=janelas`.
  Ela constroi faces sem espessura nos 80 retangulos de abertura (duas por
  patch) e as imprime no contorno fluido--edificio, sem mudar os volumes.
- O SALOME exportou `geometria_d93_janelas_v1.brep`. O inventario Gmsh
  encontrou um unico volume de ar e 69 superficies, contra 29 no BREP sem as
  impressoes: os contornos CAD de janela estao presentes.
- O candidato `openfoam_gmsh_janelas_semantico_v1/` passou `checkMesh`:
  10.022 pontos, 94.436 faces, 44.826 tetraedros, 59 patches, caixa
  `(-52,-76,0)`--`(52,156,56)` m e volume `1,34933e6 m3`. Determinante minimo
  0,0056938, aspecto maximo 4,63635 e skewness maxima 0,769936.
  `tipos_celula.json` confirma somente tetraedros.
- As janelas agora sao faces CAD conformes: a polyMesh mede 4,0 m2 para cada
  patch de janela, correspondente a duas aberturas de 2 m x 1 m. Os MD5 estao
  em `openfoam_gmsh_janelas_semantico_v1/md5sum.txt`.
- A comparacao estrita com D93/snappy ainda apresenta 47 divergencias. Todas
  incluem o grupo fisico SALOME, ausente na referencia; a maior diferenca de
  area e 1,111317878 m2, sobretudo nas paredes da casa C por pavimento. As
  diferencas de janela agora refletem a discretizacao snappy da referencia,
  nao contornos ausentes na alternativa.

### Limitacoes e pendencias

O candidato passou qualidade/conversao e tem contornos de janela CAD, mas o
comparador atual conta a ausencia de `grupo_fisico_salome` na referencia como
divergencia de vinculo. Falta definir comparacao de proveniencia separada da
identidade `entidade -> patch` e tolerancias de area por discretizacao antes de
autorizar CFD ou acoplamento. Nenhuma rodada CFD, MPI ou termica foi iniciada.

## Comparacao semantica portavel

O comparador `microclimaQuarteiraoCpp/execucao/compara_inventarios_semanticos.py`
foi corrigido para separar a identidade portavel da proveniencia da malha.
Ele agora compara os nomes dos patches OpenFOAM como parte da semantica e
mantem `grupo_fisico_salome` em `proveniencia_a`/`proveniencia_b`, apenas para
rastreabilidade. Areas e numero de faces permanecem medidas e evidencias, sem
virarem identidade de uma entidade.

O resultado em
`openfoam_gmsh_janelas_semantico_v1/comparacao_semantica_portavel_d93_snappy.json`
verificou 75 entidades correspondentes, nenhuma somente em uma origem e
`estrutura_equivalente: true`. As 47 divergencias restantes tem unicamente o
campo `area_m2`; a maior diferenca absoluta e 1,111317878 m2. Nao foi aplicada
tolerancia nem declarada aceitacao de areas.

Para preparar futuramente o caso CFD separado, foi verificado que
`termica/gera_quadrantes.py` le as faces e areas da `polyMesh` do proprio caso
e reconstroi `caso_quadrantes.json`. Portanto, a rede pode conservar os mesmos
parametros fisicos e programacao, mas deve receber o contrato regenerado pela
malha SALOME/Gmsh; nao deve copiar as areas medidas da D93/snappy. Nenhum caso
nem arquivo da referencia foi modificado ou copiado nesta etapa.

## Origem CAD comum para Gmsh e snappyHexMesh

Para tornar a comparacao de malhadores controlada, a geometria SALOME passou a
imprimir tambem a linha da laje da casa C nas quatro fachadas. O BREP comum e
`geometria_d93_janelas_v2.brep`. A exportacao SALOME
`exporta_stl_semantico_d93_salome.py` produziu 47 STLs de edifícios em
`superficies_salome_janelas_v2/`, mais o manifesto explicito
`grupo_fisico_salome -> patch_openfoam`; as 67 faces CAD agrupadas incluem
janelas e fachadas C de térreo/superior separadas.

O Gmsh recebeu esse mesmo BREP e produziu
`openfoam_gmsh_janelas_v2_semantico_v1/`: 44.398 tetraedros, 59 patches e
`checkMesh` com `Mesh OK`. A variante independente
`snappy_salome_janelas_v1/` recebeu os mesmos 47 STLs no
`snappyHexMeshDict`, preservou os 59 patches e produziu 98.125 células. O seu
`checkMesh` marcou 3.553 células côncavas e encontrou cinco `face tets` de
baixa qualidade ou decomposição de volume negativa. Portanto, a entrega permite
ao outro chat verificar o contrato e as áreas de uma origem comum, mas a malha
snappy nova não está autorizada para CFD até isolar os `face tets`. Nenhum caso
D93 foi alterado.

### Controle da concavidade contra D93

Foi executado `checkMesh -allTopology -allGeometry` na referência D93 somente
para controle. Ele também marcou 3.545 células côncavas e falhou uma verificação;
o conjunto `constant/polyMesh/sets/concaveCells` criado por esse diagnóstico foi
removido imediatamente da referência. A variante `snappy_salome_janelas_v1`
marca 3.553, isto é, oito a mais (+0,23%). Logo, o diagnóstico de concavidade
não pode ser atribuído, com a evidência disponível, a uma única face dividida
em quatro partes coplanares: o próprio D93, antes dessa subdivisão semântica,
apresenta essencialmente o mesmo aviso. Esta é uma observação sobre a métrica do
`checkMesh`, não uma prova de adequação CFD. O defeito adicional verificável da
nova variante são os cinco `face tets`, inexistentes no controle D93 e ainda
pendentes de localização.

### Localizacao dos `face tets` e ensaio de controle

O conjunto `lowQualityTetFaces` da variante snappy contem tres faces:
`303455`, `303478` e `17692`. As duas primeiras pertencem, respectivamente,
a `casa_C_telhado_leste` e `casa_C_telhado_oeste`; a terceira e interna entre
as celulas 3533 e 3563. As tres incidem na mesma cumeeira da casa C. Em cada
uma ha dois labels de ponto distintos com a mesma coordenada
`(5,5; 12,065996; 7,35)` m, criando aresta de comprimento zero. Isso explica
os quatro pontos de `shortEdges` e a decomposicao tetraedrica degenerada.

A hipotese de que a aresta era perdida por os dois telhados serem regioes
separadas foi testada sem alterar a malha-base: a variante
`snappy_salome_janelas_multiregion_v1/` foi gerada com
`multiRegionFeatureSnap true`. Ela repetiu exatamente 98.125 celulas, 59
patches, cinco `face tets` e 3.553 celulas concavas. Portanto essa opcao nao e
uma correcao. O ensaio seguinte indicado e substituir, somente para a
cumeeira, os dois STLs independentes por uma unica triSurface soldada que
contenha duas regioes nomeadas (`casa_C_telhado_leste` e
`casa_C_telhado_oeste`). O `snappyHexMesh` recebe assim uma conectividade unica
na aresta, enquanto os nomes semanticos dos patches continuam vindos das
regioes. Se esse ensaio falhar, a alternativa de menor risco e adotar a malha
Gmsh, que ja passou `checkMesh`, para a variante SALOME; nao ha justificativa
para mascarar ou ignorar os cinco `face tets` em CFD.

### Distribuicao espacial das celulas marcadas como concavas

Os 3.553 centros de `concaveCells` da variante snappy ocupam a caixa
`x=[-48,0006; 48,0009] m`, `y=[-72,0002; 78,4626] m` e
`z=[1,0001; 50,4668] m`; portanto, nao formam um defeito local na casa C.
Os maiores agrupamentos estao nas faixas horizontais `z=[16;17) m` (922
celulas), `z=[33;34) m` (506) e junto ao topo `z=[50;51) m` (247), coerentes
com interfaces de refinamento da malha de fundo. Nao ha centro marcado no
recorte do telhado C (`x=[0,8;10,2]`, `y=[10,8;23,2]` e `z=[5,5;8]` m).
Logo, esta classificacao global deve ser mantida separada do defeito local
verificavel na cumeeira, os cinco `face tets`.

### Ensaio de triSurface unica com duas regioes no telhado C

Foi criado o caso independente
`snappy_salome_janelas_telhadoC_unificado_v1/` por
`prepara_snappy_superficies_salome.py --telhado-c-unificado`. Ele reuniu as
quatro triangulacoes dos dois planos de cobertura C em
`constant/triSurface/casa_C_telhado.stl`, com os `solid` nomeados
`casa_C_telhado_leste` e `casa_C_telhado_oeste`. O dicionario declarou essas
duas regioes com os mesmos dois nomes de patch termico. O `snappyHexMesh`
reconheceu os dois patches; ao final, a malha conservou 59 patches e 98.125
celulas.

O ensaio **nao resolveu** a degenerescencia: `checkMesh` repetiu cinco
`face tets`, quatro pontos em arestas de comprimento zero e 3.553 celulas
concavas. O conjunto ruim continuou com tres faces (as duas de telhado, agora
com indices 303689 e 303712, e a interna 17692). Assim, nesta versao do
OpenFOAM, uma triSurface STL com regioes semanticas distintas nao solda os
pontos na fronteira entre as regioes. A proposta esta refutada para essa
cadeia; nao se deve promovê-la como correcao. A alternativa limpa permanece a
malha Gmsh importada, que preserva a semantica e obteve `Mesh OK`.

### Ensaio aprovado: cobertura SALOME unica e separacao posterior por normal

O exportador SALOME passou a produzir adicionalmente
`superficies_salome_janelas_v3/casa_C_telhado_unificado.stl`: as duas faces
CAD de cobertura C sao exportadas juntas, em uma unica triSurface, sem regioes
STL separadas. O caso novo
`snappy_salome_janelas_telhadoC_soldado_v1/` recebeu essa unica superficie
como `casa_C_telhado`; depois de `snappyHexMesh`, seu `topoSetDict` selecionou
as faces por normal e `createPatch` criou `casa_C_telhado_leste` e
`casa_C_telhado_oeste`, reproduzindo a estrategia dos dicionarios D93.

O resultado verificavel e: 98.125 celulas, 59 patches, ambos os patches C de
telhado presentes e `Face tets OK`. O mesmo `log.checkMesh`, de 20:53, ainda
registra duas arestas curtas, de minimo `5e-07 m`, e gravou o conjunto
`shortEdges` com os pontos 8595 e 6799. `checkMesh` falha uma unica
verificacao pelas 3.553 celulas concavas globais; a D93 marca 3.545 no mesmo
teste. Portanto, a cobertura soldada eliminou o defeito novo de decomposicao
tetraedrica na cumeeira, mas nao autoriza CFD enquanto as duas arestas curtas e
a diferenca de oito marcacoes de concavidade em relacao a referencia nao forem
analisadas e aceitas ou corrigidas explicitamente.

### Ajuste de densidade Gmsh para a faixa de ±10 % do snappy

O gerador `gera_malha_d93_gmsh.py` passou a aceitar o fator explicito
`GMSH_SIZE_FACTOR`, aplicado uniformemente aos limites e a funcao gradual de
tamanho. O ensaio com fator `0,78`, sempre a partir do mesmo BREP SALOME
`geometria_d93_janelas_v2.brep`, produziu o MSH
`d93_salome_gmsh_janelas_v2_078_semantico_v1.msh` e o caso convertido
`openfoam_gmsh_janelas_v2_078_semantico_v1/`.

Fatos medidos: 95.246 tetraedros, 20.267 pontos, 59 patches, volume total
`1,34933e6 m3`, aspecto maximo 4,66444, skewness maxima 0,742379 e
`checkMesh` com `Mesh OK`. Contra as 98.125 celulas da variante snappy com
cobertura C soldada, a diferenca e de −2.879 celulas (−2,934 %), dentro da
faixa pedida de ±10 % (`[88.313; 107.938]`). Os conjuntos de nomes dos 59
patches sao identicos entre os dois casos; isso nao declara equivalencia
fisica, que continua pendente de comparacao de areas e testes CFD curtos.

### Localizacao das arestas curtas remanescentes

`shortEdges` contem os pontos 6799 e 8595, a `5e-07 m` entre si, nas
coordenadas `(-6,4999998; 21,934004; 4,3499998) m` e
`(-6,5000003; 21,934004; 4,3499998) m`. Eles pertencem a uma face interna e
aos patches `casa_A_telhado_leste` e `casa_A_telhado_oeste`: sao vertices
quase coincidentes na cumeeira A, deixados pelas duas superficies STL
independentes. A correcao indicada e repetir para A e B a estrategia que
eliminou os `face tets` em C: uma cobertura SALOME unica no snappy, seguida de
separacao leste/oeste por `normalToFace` e `createPatch` na polyMesh.

### Tentativa de padrao para todas as cumeeiras: reprovada no snappy

O exportador foi estendido para gerar superficies unificadas SALOME de A, B e
C, e o caso `snappy_salome_janelas_telhados_soldados_v1/` foi regenerado com
as tres coberturas unicas e separacao posterior por normal. Ele conservou
98.125 celulas e 59 patches, mas `checkMesh` piorou para seis `face tets`,
quatro arestas de comprimento zero e 3.554 celulas concavas (duas falhas).
Logo, a generalizacao nao esta aprovada e nao e promovida a padrao. O Gmsh foi
regenerado independentemente do mesmo BREP com fator 0,78 e repetiu 95.246
tetraedros/59 patches no MSH semantico v2; a conversao validada continua sendo
a v1 com `Mesh OK`.

### Autorizacao de cumeeiras planas

O autor autorizou a alternativa geometrica com faixa plana de 1 m nas
cumeeiras A, B e C e confirmou que cada faixa sera uma entidade termica nova:
`casa_{A,B,C}_telhado_cumeeira`. O gerador SALOME passou a aceitar
`SALOME_CUMEEIRA_LARGURA`; valor zero preserva a geometria anterior e valor
um cria o corte trapezoidal no topo. A propagacao para classificacao semantica,
exportacao e as duas malhas ainda esta pendente; nenhuma malha com a nova
geometria foi aprovada nesta sessao.

### Entrega: cumeeiras planas de 1 m

#### Fatos verificados

- O BREP SALOME novo esta em
  `workspace/alternativa_salome_tetra_D93/geometria_d93_cumeeira1m_v1.brep`
  (MD5 `1bd8d9a07a6931294027c23d3482b0e7`). Ele tem a faixa horizontal de 1 m
  em A, B e C; a exportacao produziu 50 grupos CAD, incluindo
  `casa_{A,B,C}_telhado_cumeeira`.
- A cadeia SALOME BREP -> Gmsh MSH2 -> `gmshToFoam` v2606 gerou
  `openfoam_gmsh_cumeeira1m_078_semantico_v1/`: 20.734 pontos, 203.780 faces,
  97.706 celulas, 62 patches, caixa `(-52,-76,0)`--`(52,156,56)` m, volume
  `1,34933e6 m3` e `Mesh OK`. `tetraedros.json` confirma quatro faces por
  celula e faces triangulares; logo as 97.706 celulas sao tetraedros. A
  diferenca para 98.125 celulas e -419 (-0,427 %).
- A cadeia SALOME STL conectado -> snappy -> `topoSet`/`createPatch` gerou
  `snappy_salome_cumeeira1m_v3/`: 108.055 pontos, 304.097 faces, 98.125
  celulas mistas e 62 patches. Cada nova cumeeira recebeu 12 faces. O
  `checkMesh` confirma `Face tets OK`, comprimento minimo de aresta
  `0,4854379 m`, aspecto maximo `2,60339`, skewness maxima `0,336043` e
  determinante minimo `0,125`.
- A snappy falha somente pelo teste de concavidade: 3.562 celulas concavas e
  `Failed 1 mesh checks`. Esse numero e proximo, mas nao identico, ao D93
  (3.545), portanto nao foi tratado como aceitacao por heranca. Os hashes dos
  principais arquivos de cada candidata estao nos respectivos
  `md5sum_principais.txt`.

#### Decisao e limitacao

O padrao implementado para coberturas de cumeeira e explicitamente opt-in:
`SALOME_CUMEEIRA_LARGURA=1` cria a faixa plana e
`--telhados-unificados` fornece ao snappy uma superficie conectada antes da
redivisao semantica por normal. Ele preserva identidade semantica, mas ainda
nao e promovido como padrao CFD para snappy: falta eliminar ou justificar a
falha de concavidade. A rota Gmsh, que e tetraedrica e passou `checkMesh`, esta
entregue como candidata valida de malha.

#### Pendencias

- Integrar os tres novos IDs no inventario canônico e comparar areas medidas
  com a variante snappy sem confundir nomes de grupo com identidade.
- Decidir se a concavidade herdada da snappy deve ser corrigida, aceita por
  criterio explicitamente revisado, ou se Gmsh sera a rota CFD desta geometria.
- Antes de simulacao longa: adaptar o acoplamento termico aos 62 patches e
  executar teste serial curto e smoke MPI real.
