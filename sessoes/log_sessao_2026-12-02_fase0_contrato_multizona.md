# Fase 0 — contrato e inventario semantico D93/snappy

Data: 2026-12-02

## Escopo executado

Foi concluida a entrega inicial da frente
`PENDENTE-multizona-contrato-v1`, sem alterar nenhum caso CFD e sem
implementar lei de vazao ou acoplamento fluidodinamico.

- `microclimaQuarteiraoCpp/contratos/rede_multizona.schema.json` define a
  estrutura versionada de edificios, apartamentos, pisos, subdivisoes, zonas e
  entidades.
- `microclimaQuarteiraoCpp/execucao/valida_rede_multizona.py` valida IDs
  estaveis, referencias, volumes positivos, zonas conectadas e a associacao
  nao ambigua de patch a entidade. O ID da entidade e independente de nomes de
  patch, quadrantes e indices de malha.
- `microclimaQuarteiraoCpp/execucao/extrai_inventario_semantico.py` le somente
  `points`, `faces` e `boundary` da `polyMesh` ASCII. Ele mede area e numero de
  faces por patch, registra hashes SHA-256 dos tres arquivos e serializa em
  ordem canonica.
- A migracao somente-leitura da D93 converte os antigos setores `_q0`--`_q3`
  em IDs semanticos por orientacao; os nomes legados permanecem somente como
  vinculos `patch_openfoam`, nao como identidade.
- A fixture
  `microclimaQuarteiraoCpp/testes/dados/rede_multizona/inventario_d93_snappy.json`
  registra 20 zonas, 75 entidades e 47 vinculos com patches termicos da D93.

## Validacao

- `python3` do ambiente ativado: 3.6.8; `testes/testa_rede_multizona.py`
  passou.
- A serializacao e invariavel ao inverter a ordem das entidades; o teste
  compara byte a byte a fixture D93.
- Com `source ../../ativar_v2606.sh`, `cmake --build build` e
  `ctest --test-dir build --output-on-failure`: 7/7 testes passaram.
- A primeira tentativa de `ctest` fora do ambiente ativado falhou porque os
  executaveis GCC 13 carregaram a `libstdc++` do sistema. A repeticao ativada,
  com recompilacao forcada por `touch` conforme a armadilha NFS conhecida,
  passou. Avisos preexistentes de referencias pendentes em `saida_json.cpp`
  permanecem fora do escopo desta frente.

## Pendencia para a frente SALOME

Gerar o mesmo inventario para uma malha tetraedrica minima, preenchendo tambem
`grupo_fisico_salome` nos vinculos. A comparacao deve usar IDs, zonas,
conectividade, areas medidas e serializacao; a origem e os nomes dos patches
nao podem se tornar identidade.

## Complemento — grafo generico e casos minimos

Foi concluida a segunda entrega estrutural da Fase 0, ainda sem introduzir
leis de vazao, solver de rede, leitura de CFD ou alteracao de casos CFD.

- O contrato declara explicitamente quatro camadas: entradas configuradas,
  grandezas derivadas, estado da rede e resultados. A Fase 0 apenas cataloga
  esses campos; nao calcula pressao, vazao ou qualquer resultado fisico.
- `execucao/valida_rede_multizona.py` valida tipos de componente e os papeis
  ventilatorios `exterior`, `interzonal` e `vertical`. Uma janela exterior
  gera uma aresta zona--exterior; porta e escada geram arestas entre duas
  zonas. Parede e laje permanecem entidades termicas, sem se tornarem arestas
  de ventilacao por inferencia.
- `nucleo/include/mqc/rede_multizona.hpp` e
  `nucleo/src/rede_multizona.cpp` fornecem um grafo C++ de nos e arestas com
  IDs estaveis, validacao de referencias e serializacao ordenada. Ele nao le
  patches, faces, celulas, pontos, quadrantes ou nomes de casas.
- `execucao/gera_casos_minimos_rede.py` gera em `contratos/casos/` os seis
  contratos: uma zona, duas zonas, quatro setores nomeados por orientacao,
  dois pisos, dois apartamentos e vinte zonas. As quantidades decorrem dos
  arquivos de configuracao; nao existem constantes equivalentes no nucleo.

## Validacao do complemento

- O teste Python valida os seis contratos, a separacao das camadas, escada
  vertical e dois apartamentos. Tambem exige que a serializacao do grafo seja
  invariavel a ordem de zonas e entidades e que nenhum ID de no derive de
  patch ou do sufixo legado de quadrante.
- Com o ambiente v2606 ativado, `python3 testes/testa_rede_multizona.py`
  passou e `cmake --build build && ctest --test-dir build --output-on-failure`
  passou 8/8 testes. `git diff --check` nao reportou espacos invalidos.
- A compilacao ainda emite avisos preexistentes em `saida_json.cpp` sobre
  referencias possivelmente pendentes; nenhum arquivo dessa area foi mudado.
  O NFS tambem emite aviso de relogio defasado, por isso os fontes foram
  tocados antes da compilacao, conforme o estado do subprojeto.

## Pendencia restante da Fase 0

A frente SALOME deve produzir seu inventario medido e validar a preservacao de
grupos fisicos, patches, tetraedros e `checkMesh`. A comparacao com o
inventario D93/snappy deve usar somente IDs, conectividade e medidas derivadas,
nunca ordem de elementos ou o nome do patch como identidade. A consolidacao do
identificador temporario depende do agente integrador, conforme D97.

## Complemento — validacao do inventario minimo SALOME

Foi lido, sem alterar a geometria, a malha ou qualquer caso CFD, o inventario
emitido em `workspace/alternativa_salome_tetra_D93/gate_minimo_openfoam_v3/`.
O inventario da origem `SALOME-OpenFOAM` foi validado estruturalmente: possui
um ID de entidade estavel, a zona conectada, os papeis termico e ventilatorio,
o grupo fisico SALOME `salome_parede_teste`, o patch OpenFOAM de mesmo nome,
seis faces e area medida de 4,0 m2. Os hashes de `points`, `faces` e
`boundary` tambem estao presentes.

Foi criado `execucao/compara_inventarios_semanticos.py`. Ele valida o
inventario derivado e associa entidades exclusivamente pelo ID estavel. Grupo
SALOME, patch OpenFOAM, area e numero de faces sao carregados como evidencia;
nao sao chaves de identidade. Para entidades correspondentes, o resultado
registra as duas listas de vinculos e a diferenca de area, sem reprovar apenas
porque nomes de patch ou areas diferem. Diferencas de tipo, papeis ou zonas
conectadas permanecem estruturais.

O resultado versionado em
`microclimaQuarteiraoCpp/testes/dados/rede_multizona/comparacao_salome_minimo_d93.json`
nao declara equivalencia prematura: ha uma entidade exclusiva do gate minimo
SALOME e 75 exclusivas do inventario D93/snappy; portanto nao existe entidade
equivalente cuja area ou patch possa ser confrontado neste momento. Isso e a
evidencia esperada para um gate minimo, nao uma divergencia fisica da D93.

O teste Python confirma tambem que, para a mesma entidade, mudar apenas nome
de patch e area preserva a equivalencia estrutural e deixa a diferenca e os
vinculos registrados. Assim, a futura comparacao SALOME D93 nao dependera de
ordem de faces, indices ou nomes de patch.

## Estado do portao

O portao da Fase 0 permanece aberto. A frente SALOME precisa primeiro eliminar
a falha de determinante de oito tetraedros em `checkMesh` e depois produzir a
geometria/inventario semanticamente equivalentes a D93. Quando esse inventario
existir, o comparador deve registrar cobertura completa de IDs, conectividade,
papeis, areas medidas e mapeamentos de patch. Somente apos as duas origens
passarem sua validacao estrutural sera possivel fechar o portao.

## Fechamento estrutural — inventario SALOME D93/Gmsh

Foi consumido o inventario somente-leitura de
`workspace/alternativa_salome_tetra_D93/openfoam_gmsh_janelas_semantico_v1/`.
Segundo a evidencia da frente SALOME, essa variante passou `checkMesh`, tem
59 patches, 44.826 tetraedros, caixa e volume da D93. Nenhuma geometria, malha
ou caso CFD foi alterado por esta frente.

O comparador foi executado entre esse inventario e
`testes/dados/rede_multizona/inventario_d93_snappy.json`; o resultado esta em
`testes/dados/rede_multizona/comparacao_salome_d93_gmsh_janelas.json`.
Foram correspondidos todos os 75 IDs de entidade, sem entidade exclusiva em
qualquer origem. Os 47 vinculos de malha tambem estao presentes nas duas
origens; todos os patches OpenFOAM correspondem por entidade e todo vinculo
SALOME possui grupo fisico. Tipo, papel termico, papel ventilatorio e zonas
conectadas sao identicos para os 75 IDs.

Existem 47 divergencias registradas, todas limitadas a `area_m2` e ao detalhe
de `vinculos_malha` (grupo SALOME adicional e numero de faces da discretizacao).
A maior diferenca absoluta de area medida e 1,1113178776 m2. Elas nao foram
aceitas nem rejeitadas fisicamente: sao evidencia de discretizacoes distintas,
e exigem criterio de tolerancia ou estudo de sensibilidade antes de qualquer
uso termico ou CFD. Elas nao comprometem a equivalencia estrutural porque nao
alteram IDs, papeis, conectividade ou mapeamento de patch.

O teste Python agora exige essa cobertura 75/75, verifica que as divergencias
nao incluem campo estrutural e confirma que inverter a ordem das entidades do
inventario SALOME deixa a comparacao identica. Junto ao `checkMesh` aprovado
da frente SALOME, isto fecha o portao **estrutural** da Fase 0 para as duas
origens de malha. Nao fecha equivalencia fisica, nao inicia leis de vazao ou
acoplamento CFD e nao substitui a consolidacao pelo agente integrador segundo
D97.

## Handoff — mesma geometria CAD para Gmsh e snappyHexMesh

Por solicitacao do autor, foi avaliada a regeneracao das duas malhas a partir
da mesma geometria e dos mesmos nomes fisicos. O BREP SALOME D93 ja e a fonte
CAD da variante Gmsh, e o contrato SALOME possui 20 zonas, 75 entidades, 47
vinculos e 47 grupos fisicos. A cadeia Gmsh ja preserva esses grupos no
inventario.

O `snappyHexMeshDict` E4 existente, porem, recebe somente oito superficies de
edificios (`paredes`, `telhado` ou `laje_cobertura` por casa). Ele nao recebe
as superficies individuais de janelas e fachadas que compoem os 47 vinculos;
por isso uma simples rerodada nao demonstraria uma fonte geometrica comum nem
preservaria a semantica desejada.

Foi enviada, pelo quadro raiz, a solicitacao `PENDENTE-salome-tetra-contrato-semantico`
para a frente SALOME exportar do mesmo BREP superficies trianguladas por grupo
fisico e preparar um caso **novo** de `snappyHexMesh`, sem alterar a D93. A
entrega deve indicar BREP, superficies exportadas, `snappyHexMeshDict`,
`checkMesh` e inventario. A frente multizona comparara os inventarios somente
por ID estavel, zonas e papeis; grupo, patch, area e numero de faces serao
evidencia, nao identidade.

## Verificacao das duas malhas novas — Gmsh v2.078 e snappy com telhado C soldado

Foram lidos sem alterar os casos, a geometria ou qualquer malha os `polyMesh`
em `workspace/alternativa_salome_tetra_D93/openfoam_gmsh_janelas_v2_078_semantico_v1/`
e `workspace/alternativa_salome_tetra_D93/snappy_salome_janelas_telhadoC_soldado_v1/`.
Foram gravados como artefatos derivados, fora desses casos, os inventarios
`testes/dados/rede_multizona/inventario_gmsh_v2_078.json` e
`testes/dados/rede_multizona/inventario_snappy_salome_telhadoC_soldado.json`,
e a comparacao
`testes/dados/rede_multizona/comparacao_gmsh_v2_078_snappy_telhadoC_soldado.json`.

Fatos medidos pelo extrator: ambas possuem 75 entidades e 47 vinculos
semanticos; todos os IDs, tipos, papeis termicos/ventilatorios, zonas
conectadas, grupos fisicos SALOME e patches OpenFOAM correspondem. A Gmsh
soma 1.112,715930887 m2 em 5.716 faces desses vinculos; a snappy soma
1.112,710895554 m2 em 1.092 faces. As 47 divergencias sao exclusivamente de
area medida: maior modulo 0,570332359 m2 (1,9616 % na entidade afetada); a
soma assinada das diferencas e -0,005035333 m2. Assim, a equivalencia
estrutural e verdadeira e as areas permanecem evidencia, sem criterio fisico
de aceitacao nesta Fase 0.

Fato de qualidade de malha: o `log.checkMesh` armazenado pela candidata
snappy confirma `Face tets OK`, mas tambem registra duas arestas curtas
(minimo 5e-07) e 3.553 celulas concavas; termina com `Failed 1 mesh checks`.
Logo, a equivalencia semantica nao torna essa candidata aprovada para uso CFD.
A evidencia registrada pela frente SALOME para a Gmsh v2.078 e `Mesh OK`; esta
frente nao reexecutou `checkMesh`, evitando qualquer escrita no caso reservado.

Foi corrigido o comparador para cumprir o contrato ja documentado: nomes de
patch e grupos CAD sao rastreabilidade, nao identidade estrutural. O teste de
serializacao correspondente foi alinhado com a chave atual `medidas_b`.
`python3 testes/testa_rede_multizona.py` e `ctest --test-dir build
--output-on-failure` passaram (8/8). Nao houve lei de vazao, acoplamento CFD,
alteracao da D93, commit ou nova decisao DNN.
