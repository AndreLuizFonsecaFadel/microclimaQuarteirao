# Malhas comparaveis a partir do CAD E4

Frente `PENDENTE-malhas-cad-e4-comparaveis`. Sem DNN, commit, push,
alteracao da D93 ou de casos CFD existentes.

## Pedido

Construir malhas snappyHexMesh e Gmsh com numeros aproximadamente iguais de
celulas, examinando as duas malhas anteriores como exemplos.

## Evidencias verificadas

- `workspace/alternativa_salome_tetra_D93/openfoam_gmsh_cumeeira1m_078_semantico_v1/log.checkMesh`:
  97.706 celulas, `Mesh OK` e `Face tets OK`.
- `workspace/alternativa_salome_tetra_D93/snappy_salome_cumeeira1m_v3/log.checkMesh`:
  98.125 celulas, `Face tets OK` e uma verificacao falha por 3.562 celulas
  concavas. A diferenca de contagem e -0,427% em relacao a snappy.
- As duas malhas anteriores representam o dominio de ar exterior; o CAD novo
  tem ainda as zonas internas e corpos solidos. O inventario estrutural e
  `geometria/cad_salome_e4/artefatos/inventario_estrutural.json`.
- O Gmsh 4.10.3, iniciado pelo ambiente SALOME, importou o BREP novo e encontrou
  29 volumes e 216 superficies, consistentes com o inventario CAD. Comando:

  ```sh
  salome shell -- python3 geometria/salome_tetra/inventaria_brep_gmsh.py \
    geometria/cad_salome_e4/artefatos/e4_casas_cad.brep \
    workspace/malhas_cad_e4/inventario_brep_gmsh.json
  ```

- O codigo do conversor `gmshToFoam` v2606 trata superficies internas como
  `faceZone`, nao como patches de fronteira. A estrategia para preservar
  interfaces internas e sua comparacao com snappy precisa ser verificada
  efetivamente, nao inferida da conversao anterior.
- Uma tentativa exploratoria de chamar `python3 -c` pelo `salome shell` falhou
  por passagem de argumentos; nao produziu malha nem alterou a geometria.

## Escopo escolhido e construcao

O autor escolheu malhar **somente o ar exterior**. Zonas internas, portas,
escada, lajes e corpos solidos nao foram discretizados. O volume de ar foi
extraido do BREP novo por volume, centroide e caixa do inventario, e reaberto
e verificado pelo SALOME: `workspace/malhas_cad_e4/ar_externo_e4.brep`.

Fontes novas em `geometria/malhas_cad_e4/`: `extrai_ar_externo.py`,
`exporta_superficies_externas.py` e `gera_gmsh_externo.py`. As 50 superficies
de edificio foram associadas aos grupos do inventario por assinatura CAD;
seus STL alimentam o snappy. O Gmsh usa o mesmo BREP e identifica as
superficies das casas para refino; o reclassificador existente atribui os
62 nomes aos triangulos por geometria, nao por indices como identidade.

O primeiro exportador anterior classificava faces CAD pelo centroide e
confundiu paredes recortadas com janelas: a primeira malha snappy teve
48 patches e foi rejeitada. O novo exportador usa centroide, area e caixa,
exige correspondencia unica e exporta todos os 50 grupos. A repeticao do
manifesto das superficies gerou o mesmo SHA-256.

## Resultados

| Item | Gmsh HXT + Netgen | snappyHexMesh |
|---|---:|---:|
| Caso em `workspace/malhas_cad_e4/` | `gmsh_hxt079_netgen_openfoam/` | `snappy_e4_externo_v2/` |
| Celulas | 94.478 tetraedros | 98.125 mistas |
| Faces | 196.455 | 304.097 |
| Patches | 62 | 62 |
| `checkMesh` | 1 falha: 1 determinante abaixo de 0,001 | 1 falha: 3.562 celulas concavas |
| Determinante minimo | 0,000976446 | 0,125 |
| Nao ortogonalidade maxima | 66,1965 graus | 25,823575 graus |
| Skewness maxima | 1,18362 | 0,33604274 |

A diferenca de celulas e -3,7167% em relacao a snappy. `Face tets OK` nas
duas; o verificador tetra confirmou todas as 94.478 celulas Gmsh com quatro
faces e todas as faces triangulares. Nenhuma das duas malhas esta aprovada
para CFD enquanto o seu `checkMesh` falhar.

Os extratores mediram 62 patches nao vazios em cada malha. O comparador
`workspace/malhas_cad_e4/comparacao_final.json` encontrou os mesmos 135 IDs do
manifesto e estrutura declarada equivalente; **so 62 IDs tem vinculo de
malha medido**. Os 73 restantes sao dados do contrato, nao superficies
internas medidas nem prova de conectividade interna. A maior diferenca entre
area de patch de edificio e a face CAD foi 8,04e-10 m2 para Gmsh e 0,565 m2
para snappy. Os valores de area de cada patch estao nos respectivos
`inventario_semantico.json`; diferencas entre malhadores estao na comparacao.

Foram testados tambem Delaunay fator 1,59 (100.416 celulas, 220 determinantes
baixos), HXT sem otimizacao Netgen (96.560 celulas, 500 determinantes baixos)
e HXT + Netgen fatores 0,78 e 0,77 (97.261 e 102.754 celulas; 2 e 1
determinantes baixos, respectivamente). Nao se alterou o limiar do checkMesh.
O fator 0,79 foi escolhido por ter uma falha e ficar a menos de 4% da snappy.

Depois de acrescentar checagens de entrada ao gerador, nova execucao com o
mesmo fator produziu 95.001 celulas e um determinante baixo, com SHA-256
diferente: reproducibilidade bit a bit nao foi demonstrada. Os hashes dos
artefatos selecionados e das fontes atuais estao em
`workspace/malhas_cad_e4/sha256sum_principais.txt`; `sha256sum -c` passou.
Uma verificacao posterior foi chamada fora da raiz e nao encontrou os caminhos
relativos; repetida na raiz do projeto, todos os 20 hashes passaram.

## Comandos e pendencias

Na raiz do projeto, com `SALOME` apontando para o launcher 9.14 e
`GMSH_PYTHON` para o modulo Gmsh dessa instalacao:

```sh
SALOME_E4_SAIDA=workspace/malhas_cad_e4 "$SALOME" start -t geometria/malhas_cad_e4/extrai_ar_externo.py
SALOME_E4_AR=workspace/malhas_cad_e4/ar_externo_e4.brep SALOME_E4_STL=workspace/malhas_cad_e4/superficies_v2 "$SALOME" start -t geometria/malhas_cad_e4/exporta_superficies_externas.py
"$SALOME" shell -- python3 geometria/malhas_cad_e4/gera_gmsh_externo.py workspace/malhas_cad_e4/ar_externo_e4.brep workspace/malhas_cad_e4/gmsh_hxt079_netgen.msh 0.79
SALOME_CUMEEIRA_LARGURA=1 python3 geometria/salome_tetra/reclassifica_fronteira_d93_msh.py workspace/malhas_cad_e4/gmsh_hxt079_netgen.msh workspace/malhas_cad_e4/gmsh_hxt079_netgen_semantico.msh
python3 malha/salome_tetra/prepara_snappy_superficies_salome.py --telhados-unificados workspace/malhas_cad_e4/superficies_v2 workspace/malhas_cad_e4/snappy_e4_externo_v2
```

Os destinos acima devem ser novos. Apos carregar `../ativar_v2606.sh`, o
snappy foi executado pelo `system/Allmesh` do caso novo; Gmsh foi convertido
por `gmshToFoam` e verificado por `checkMesh -allGeometry -allTopology`.
Os dicionarios minimos para conversao e verificacao foram copiados do exemplo
anterior, sem copiar ou modificar seu `polyMesh`.

`py_compile`, diagnosticos do editor e `git diff --check` passaram. Falta
corrigir ou avaliar explicitamente as falhas de qualidade, investigar a
reproducibilidade da geracao e, se necessario para a Fase 0, criar uma
frente separada para malhar e medir as interfaces internas. Sem CFD, MPI,
termica, commit ou push.

## Localizacao da celula com determinante baixo

O autor informou que nao considera problematicas as celulas concavas e
perguntou onde se encontra a unica celula Gmsh com determinante baixo.
O `cellSet` `cellDeterminant` do proprio `checkMesh`, combinado com as
faces, pontos e `boundary` da `polyMesh`, identificou um tetraedro adjacente
ao patch `casa_B_parede_oeste`. Seu centro, calculado pela media dos quatro
vertices, e aproximadamente `(-11,1251, -18,8523, 2,7280) m`; volume
calculado pelos vertices: `0,0124985 m3`. Sua face de contorno esta no plano
`x = -11 m`, entre as cotas `z = 2,8` e `3,0 m`.

O valor 0,000976446 esta 2,3554% abaixo do limiar 0,001. Uma celula em
94.478 equivale a 0,001058% da malha. Sua quantidade e localizacao, por si
so, nao demonstram impacto desprezivel numa futura simulacao. O indice local
do conjunto serve apenas para localizar esta celula nesta versao da malha;
nao e identidade persistente.

Na mesma inspeção foi encontrada outra pendencia: a unica `cellZone`, que
contem as 94.478 celulas do ar externo, chama-se `calcada` em vez de
`ar_externo`. O MSH atribui o ID fisico 1 tanto a superficie `calcada`
quanto ao volume `ar_externo`; o `gmshToFoam` registra nomes por ID sem
separar dimensoes. O log da conversao mostra `Writing zone 0 to cellZone
calcada`. Isso nao altera os 62 nomes de patch, mas a zona volumetrica
deve ser corrigida e a conversao repetida antes de se depender desse nome.
Nenhuma malha foi alterada nesta verificacao.

## Compatibilidade com os casos originais de 24 horas

O autor perguntou se os casos de 24 h e seus modelos termicos internos podem
ser executados com as novas malhas. Comparacao somente de leitura: o contrato
de `D93_quadrantes_24h_preparado` usa 47 patches de casa; as novas malhas
possuem esses 47 e mais as tres cumeeiras. A geracao termica atual cria apenas
telhados leste/oeste; as cumeeiras precisam de componentes, condicoes de
contorno e acoplamento correspondentes. O gerador de quadrantes mede as areas
na `polyMesh`; o contrato anterior nao deve ser copiado com suas areas.

Os campos iniciais U e p de D93 e U, p, k, epsilon e phi de D95 sao
nao uniformes, por isso uma troca de malha exige inicializacao ou mapeamento
apropriado; o vento congelado e o fluxo de massa exigem verificacao propria na
nova malha. As 20 zonas do modelo atual sao termicas e nao implicam CFD de ar
interno nem vazao por portas/escada. Antes de 24 h, preparar caso novo e
validar as condicoes e um teste curto; nenhum caso foi preparado ou executado
nesta verificacao. Persistem as pendencias de determinante e nome da
`cellZone` Gmsh.
