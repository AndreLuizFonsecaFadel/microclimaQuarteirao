# Tutoriais do v2606 relevantes ao projeto

**Estatuto destas notas: referencia de sintaxe, nao base do projeto.** Nenhum
tutorial tem a fisica completa deste estudo (vento atmosferico sobre casas, sol,
solo aquecido e parede com massa termica). O
`atmDownstreamDevelopment` e uma excecao de escopo: serve para reproduzir e
verificar a manutencao de uma camada limite atmosferica neutra em dominio
vazio, mas nao e validacao experimental do escoamento urbano deste projeto.
Os demais tutoriais ajudam a nao escrever do zero dicionarios como
`radiationProperties` (`solarLoad`), `boundaryRadiationProperties` e a cadeia
de regioes do CHT. **Decisao do autor: nao executar os tutoriais de radiacao**;
o custo que importa e o da nossa malha.

Notas de leitura. `$FOAM_TUTORIALS` e `tutorials/` dentro da instalacao
OpenFOAM-v2606 (`$WM_PROJECT_DIR/tutorials`). Nada aqui e resultado do projeto:
sao fatos lidos nos dicionarios dos tutoriais, para decidir o que reaproveitar.

## O que foi lido e o que foi executado

- **Lido:** dicionarios e scripts dos cinco tutoriais abaixo, nos trechos citados.
  Nao foram lidos `fvSchemes`, `fvSolution`, `meshQualityDict` nem a maioria dos
  campos de `0.orig`.
- **Executado:** so o estagio de malha do `windAroundBuildings`, em paralelo
  (ver `infoParaInteligencia`). **Nenhum solver de nenhum tutorial foi
  executado.** Portanto nao se sabe ainda se os tutoriais de radiacao rodam
  neste build, nem quanto custam.

## Resumo

| Tutorial | Serve a | Solver | Radiacao | Fase do plano |
|---|---|---|---|---|
| `incompressible/simpleFoam/windAroundBuildings` | pipeline de vento sobre STL | `simpleFoam` | nao | 1, 2, 4 |
| `incompressible/simpleFoam/turbineSiting` | unico exemplo de BC atmosferica em `simpleFoam` | `simpleFoam` | nao | 5 |
| `verificationAndValidation/atmosphericModels/*` | validar o perfil de entrada | ver abaixo | nao | 7 |
| `heatTransfer/buoyantSimpleFoam/simpleCarSolarPanel` | STL + `snappyHexMesh` + `solarLoad` com empuxo | `buoyantSimpleFoam` | `solarLoad` | 9 |
| `heatTransfer/chtMultiRegionFoam/externalSolarLoad` | predio solido + chao em CHT, com sol por data e latitude | `chtMultiRegionFoam` | `viewFactor` + `solarLoad` | 9, 10 |

## windAroundBuildings (vento, Fase A)

- `simpleFoam` estacionario, `kEpsilon`, `nu = 1.5e-5`; 400 iteracoes
  (`deltaT 1`, escrita a cada 50).
- Geometria: `buildings.obj.gz` de `$FOAM_TUTORIALS/resources/geometry/`, copiada
  para `constant/triSurface`. Dominio de `blockMesh` de 350 x 280 x 140 m
  (x de -20 a 330, y de -50 a 230, z de 0 a 140).
- Cadeia: `surfaceFeatureExtract`, `blockMesh`, `snappyHexMesh -overwrite`
  (`Allrun.pre`).
- `snappyHexMesh`: `castellatedMesh on`, `snap on`, **`addLayers off`**.
  Superficie no nivel (3 3), feicoes no nivel 1, `locationInMesh (1 1 1)`. O
  bloco de camadas existe, com `nSurfaceLayers 2`, mas desligado.
- Campos `0.orig`: `U`, `p`, `k`, `epsilon`, `nut`.
- **Entrada com perfil uniforme**: `U` `fixedValue` de `(10 0 0)`, saida
  `pressureInletOutletVelocity`, parede `noSlip`. **Nao usa condicao de camada
  limite atmosferica**, que o nosso projeto precisa.
- Terreno e predios compartilham o patch `wall`; o nosso projeto precisa de
  superficies separadas por material, entao a geometria tera de fornecer mais
  patches.
- `decomposeParDict` com 6 subdominios, `scotch`; existe `Allrun-parallel`.

## turbineSiting (condicao atmosferica em `simpleFoam`)

- Unico tutorial fora de `verificationAndValidation` que usa
  `atmBoundaryLayerInletVelocity`, com `#include "include/ABLConditions"`.
- Patches de `U`: entrada atmosferica, `terrain` e `ground` (dois tipos de
  chao). Lido so um trecho do `U`; modelo de turbulencia nao conferido.

## verificationAndValidation/atmosphericModels (Fase 7)

- `atmDownstreamDevelopment`: verifica que o perfil de entrada se mantem ao
  longo de um trecho vazio, com as BCs `atmBoundaryLayerInlet{Velocity,K,Epsilon,Omega}`.
  README e `Allrun` foram lidos; `plot` e cabecalhos/trechos iniciais dos dados
  foram inspecionados; o caso nao foi executado. Compara `U`, `k`, `epsilon` e
  viscosidade turbulenta com perfis
  publicados/digitalizados, incluindo Hargreaves e Wright (2007), Fig. 6, e
  Richards-Hoxey. E adequado para verificacao de ABL e reproducao de benchmark,
  nao para validacao experimental independente nem para esteiras de obstaculos.
  Parametros de referencia: `Zref = 6 m`, `Uref = 10 m/s`, `z0 = 0,01 m`,
  dominio 5000 x 100 x 500 m. Os de E0a diferem; nao comparar valores brutos
  sem uma reproducao com os parametros originais.
- `atmFlatTerrain` (`precursor` e `successor`) e `atmForestStability`: so listados.
- Nenhum tutorial usa `kEpsilonLopesdaCosta`.

## simpleCarSolarPanel (STL + snappy + `solarLoad` com empuxo)

- `buoyantSimpleFoam` estacionario, **`laminar`**, `endTime 50` com `deltaT 1`
  (iteracoes), escrita a cada 5.
- Cadeia: `simpleCar.stl.gz` copiado, `blockMesh`, `surfaceFeatureExtract`,
  `snappyHexMesh -overwrite`, solver. E a mesma cadeia que usaremos.
- Radiacao `solarLoad` direto (nao `viewFactor`):
  `sunDirectionModel constant`, `sunDirection (-1 0.7 -1.5)`; Los Angeles
  (latitude 34,05, longitude -118,24), dia 22, 10 h.
  `sunLoadModel fairWeather` com `A 2229.78`, `B 0.142`, `C 0.058`;
  **nao reutilizar A no D101**: a tabela ASHRAE de janeiro adota `A 1230`,
  `B 0.142`, `C 0.058` (fonte em `FONTES_A_BUSCAR.md`, secao 5),
  `groundReflectivity 0.2`, raios refletidos 10 x 10, duas bandas espectrais.
  `wallCoupled true`, `solidCoupled false`.
- `boundaryRadiationProperties`, por patch: padrao `".*"` `transparent`; corpo e
  painel `opaqueDiffusive` com absortividade e emissividade `(0.3 0.7)` por
  banda; parede refletora `opaqueReflective` com `(0.03 0.07)`.
- Termo: `heRhoThermo`, `perfectGas`, `hConst`, `Cp 1006.43`, `mu 1.846e-5`,
  `Pr 0.706`. `T` inicial 300 K; paredes `zeroGradient` (**sem conducao de calor
  na parede**); contornos abertos `inletOutlet`.
- Limites para nos: laminar, 50 iteracoes, sem aquecimento do solo, sem parede
  com massa termica. Mostra que `solarLoad` funciona com `snappyHexMesh` e STL;
  nao mostra o acoplamento termico que a temperatura interna exige.

## externalSolarLoad (predio solido + chao, CHT, Fase B)

- `chtMultiRegionFoam` **transiente**: `endTime 18000` s, `deltaT 1`,
  `adjustTimeStep yes`, `maxCo 15`, escrita ajustavel a cada 1000.
- Tres regioes (`regionProperties`): fluido `air`; solidos `solid` e `floor`.
  `solid` e uma caixa de 9 x 9 x 9 m, de (15.5, 15.5, 0) a (24.5, 24.5, 9);
  `floor` e uma camada de 1 m abaixo, criada por `extrudeToRegionMesh` com 5
  camadas. Dominio de `blockMesh` de 40 x 40 x 61 m (z de -1 a 60), 30 x 30 x 45
  celulas. E o tutorial mais parecido **em estrutura** (predio sobre solo), nao
  em fisica.
- Cadeia (`Allrun.pre`): `blockMesh`, `topoSet`, `splitMeshRegions -cellZones`,
  remocao dos campos de fluido nas regioes solidas, `restore0Dir`,
  `changeDictionary` por regiao; depois `viewFactorsGen -region air` e o solver.
  `Allrun-parallel` termina com `reconstructPar -allRegions`.
- Radiacao `viewFactor` com `useSolarLoad true`: sol por rastreio
  (`sunDirectionModel tracking`), Toquio (latitude 35,658, longitude 139,74,
  meridiano 9), dia 204, partida as 15 h, atualizacao a cada 800 s.
  `fairWeather` com `A 500`, `B 0.142`, `C 0.058`; `groundReflectivity 0.2`;
  raios refletidos 10 x 10; duas bandas; `solidCoupled true`.
- Turbulencia do ar: `RAS`, `kEpsilon`. Ar: `heRhoThermo`, `perfectGas`,
  `Cp 1000`, `mu 1.8e-5`, `Pr 0.7`.
- Radiacao por patch: `air_to_solid` `opaqueReflective` com `(0.1 0.1)`;
  `air_to_floor` `opaqueDiffusive` com `(0.3 0.7)`; demais `transparent`.
- Solidos com propriedades de metal, **nao de edificacao**: `solid` com
  `kappa 80`, `Cp 250`, `rho 5000`; `floor` com `kappa 80`, `Cp 450`,
  `rho 8000`. Sao valores de tutorial; nao servem para tijolo, laje ou solo.
- `T` no ar: `inletOutlet` nos contornos abertos; interface com o chao usa
  `compressible::turbulentTemperatureRadCoupledMixed`.

## O que cada achado muda no plano

- A Fase B tem exemplos de partida concretos: o `simpleCarSolarPanel` para a
  parte externa (STL, `snappyHexMesh`, `solarLoad`) e o `externalSolarLoad` para
  predio solido com chao em CHT.
- Cuidados a verificar antes da Fase B (**hipoteses, nao medidos**):
  - o `externalSolarLoad` precisa de `viewFactorsGen`, e o custo de `viewFactor`
    cresce com o numero de faces de superficie; com 10^5 celulas e varias
    casas isso pode pesar;
  - e transiente de 18000 s; o ciclo diurno do nosso estudo e de 86400 s ou mais;
  - o tutorial nao tem janela nem vidro.
- A Fase A nao tem tutorial com perfil atmosferico sobre predios. Por D63, a
  validacao externa tutorial/cubo foi retirada do escopo atual; os casos ficam
  registrados para avaliacao futura.
- Todos os valores de radiacao e de material acima sao dos tutoriais e **nao**
  foram escolhidos para este projeto.

## Pendente

- Ler `fvSchemes`, `fvSolution` e os campos `0.orig` do que formos consultar.
- D62-D63: `atmDownstreamDevelopment` e o cubo de 6 m ficam registrados para
  avaliacao futura; nenhum deles sera executado na Fase 7 atual.
- Ler `turbineSiting` se a entrada atmosferica em `simpleFoam` for adotada.
- Nao se planeja executar `simpleCarSolarPanel` nem `externalSolarLoad`.
