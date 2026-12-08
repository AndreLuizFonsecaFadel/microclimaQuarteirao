# Termica e CFD completo nas malhas CAD E4

Frente `PENDENTE-termica-cfd-malhas-cad-e4`. O autor pediu adaptar o modelo,
corrigir a zona Gmsh, testar CFD completo e submeter duas rodadas de 24 h
somente apos aprovacao. D93 e casos anteriores permanecem sem alteracao.

## Decisoes e limites

- As portas usam a area medida do CAD e as propriedades termicas da parede,
  por escolha do autor. O vao de escada usa a laje medida de 23 m2 no
  quadrante sudoeste de C, com 4 m2 de abertura sem transferencia termica ou
  vazao. A infiltracao anterior continua; nao ha vazao por portas/escada.
- O autor ja aceitou as 3.562 celulas concavas da snappy. O `checkMesh`
  continua reprovando esta verificacao.
- A Gmsh contem uma celula com determinante 0,0009764457, abaixo de 0,001.
  O autor aprovou explicitamente usa-la como excecao apos ver os resultados
  dos testes curtos. Isso nao torna a malha `Mesh OK` e nao comprova impacto
  desprezivel em 24 h.
- CFD externo completo com `buoyantPimpleFoam`; o acoplamento de zonas C++
  executa a cada passo. Nao e vento congelado nem CFD de ar interno.
- Para ambas as malhas, o teto inicial e 0,05 s, cresce 10% a cada 1.800 s
  e termina em 4,40987426295 s; `maxCo` 0,95. Turbulencia usa `bounded Gauss
  upwind` e correcao nao ortogonal limitada a 0,33. Ambas diferem
  numericamente do piloto original e usam os mesmos esquemas entre si.

## Implementacao e evidencias

- `termica/adapta_quadrantes_cad.py` acrescenta cumeeiras, volumes, paredes,
  portas, lajes e piso do inventario medido. O preparador
  `execucao/prepara_cad_e4.py` mede as areas externas nas proprias malhas,
  confere a conectividade dos 50 patches das casas contra o CAD, inicializa
  campos de vento na malha nova e prepara o acoplamento C++.
- `geometria/salome_tetra/reclassifica_fronteira_d93_msh.py` atribui ao
  volume um ID fisico distinto de todos os patches e retaggeia os tetraedros.
  Nova conversao: `workspace/termica_cad_e4/gmsh_corrigida/`; a zona passou a
  chamar-se `ar_externo`. Hashes de `points`, `faces`, `owner` e `neighbour`
  sao identicos aos da malha Gmsh anterior. O checkMesh dessa copia ainda tem
  uma unica falha de determinante.
- Cada malha tem 62 patches e 20 zonas termicas. As tres cumeeiras tem quatro
  componentes cada. Area total medida por cumeeira: 12 m2 no Gmsh e
  aproximadamente 12,163 m2 no snappy. C/terreo sudoeste tem 76,4 m3.
- Verificacao independente: `python3
  verificacao/termica/testa_adapta_quadrantes_cad.py` passou quatro testes;
  `py_compile`, diagnosticos do editor e `git diff --check` passaram.

## Ensaios curtos

| Ensaio | Simulacao / reconstrucao | Resultado |
|---|---|---|
| snappy 8 s, solar, esquemas originais | 7769381 / 7769382 | concluiu; 40 trocas, sem bounding |
| Gmsh 8 s, solar, esquemas originais | 7769384 / 7769385 | concluiu, mas 66 eventos `bounding k/epsilon`, Co max 1,073; reprovado |
| Gmsh 8 s, teto 0,02 s | 7769406 / 7769407 | Newton nao reduziu residuo em C na primeira troca; reconstrucao cancelada |
| Gmsh 8 s, upwind | 7769408 / 7769409 | concluiu, mas 7 eventos de bounding; reprovado |
| Gmsh 8 s, upwind e teto 0,05 s | 7769411 / 7769412 | concluiu, mas 4 eventos de bounding; reprovado |
| Gmsh 8 s, upwind e teto 0,04 s | 7769414 / 7769415 | concluiu, mas 4 eventos de bounding; reprovado |
| Gmsh 8 s, solar, configuracao final | 7769417 / 7769418 | 145 trocas, Co max 0,2791, sem bounding |
| snappy 60 s, 05h, configuracao final | 7769419 / 7769420 | 1.203 trocas, Co max 0,03099, residuo max 8,17e-7 W/m2, sem bounding |
| Gmsh 60 s, 05h, configuracao final | 7769422 / 7769423 | 1.203 trocas, Co max 0,27911, residuo max 8,03e-7 W/m2, sem bounding |
| snappy 8 s, solar, configuracao final | 7769429 / 7769430 | 145 trocas, Co max 0,03643, sem bounding |

As rodadas curtas sao verificacao operacional; nao demonstram estabilidade de
24 h, convergencia temporal ou validacao fisica. A fonte e os logs em
`workspace/termica_cad_e4/`. As mensagens OpenMPI sobre `libcudart.so.12`
foram marcadas como ignoradas e nao impediram os jobs concluidos.

## Rastreabilidade

SHA-256:

| Artefato | Hash |
|---|---|
| `geometria/cad_salome_e4/artefatos/e4_casas_cad.brep` | `b7922d23bf56f9a2e8b1c2c25299c84bcc1aad1668706d8ef88a73a827b58f1a` |
| `geometria/cad_salome_e4/artefatos/inventario_estrutural.json` | `3ac0656b5d65dda0df7eaa3768a26f3de39110b3209b6789662e69521eeb518b` |
| `geometria/salome_tetra/reclassifica_fronteira_d93_msh.py` | `3a575501de49d533c542a7fa037fb39851a481d2301b3dd5ef6774db7bfcc3e8` |
| `termica/adapta_quadrantes_cad.py` | `19ad34198ef875b0373c19228a2ffa9154cd6d3b25b81fb60e4db2a82864715a` |
| `execucao/prepara_cad_e4.py` | `8429a441842591c8ba8c56edb87405f445c33a0ea5dbced2d564fd636870564c` |
| `workspace/termica_cad_e4/gmsh_corrigida/semantica.msh` | `e1e8d95344ad35c6d3763a3d515e1c819d635b7ee96803526e44a2dc1dc35306` |
| `rodada24h_snappy/constant/polyMesh/points` | `dab189f095257510937b64023973b3566618d8fa1e30ae533b6ed5ba4ae2b3a3` |
| `rodada24h_gmsh/constant/polyMesh/points` | `1878ffa0bef3577dc8d4d8ab7fb45892a13cd696c676136181da30ad0fe9db6b` |
| `workspace/bibliotecas_microclima/libmicroclimaZonas.so` | `18a8e53d1acf3cbfa09e95b804272fdfeed4e9eeb34fecec1890a32c124a6b17` |

## Rodadas de 24 h

Preparadas em `workspace/termica_cad_e4/rodada24h_snappy/` e
`workspace/termica_cad_e4/rodada24h_gmsh/`, com `endTime 86400` e 300
gravacoes. O tempo de parede solicitado e 72 h; a duracao real ainda nao
foi medida para estes casos.

Submissao por `bash execucao/submete_termico_adaptativo.sh --longo CASO`:
snappy 7769433 (simulacao) e 7769434 (reconstrucao afterok); Gmsh 7769435
(simulacao) e 7769436 (reconstrucao afterok). `squeue` confirmou as duas
simulacoes em execucao e as reconstrucoes aguardando a dependencia. Depois
avaliar o estado final, balanco energetico e sensibilidade numerica; nao
interpretar o sucesso dos testes curtos como resultado fisico.
