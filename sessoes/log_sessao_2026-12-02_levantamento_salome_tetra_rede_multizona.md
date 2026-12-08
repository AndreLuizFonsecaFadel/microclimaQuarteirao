# Levantamento SALOME--OpenFOAM para a rede multizona

Data: 2026-12-02

## Escopo

Levantamento solicitado para sincronizar a preparacao da Fase 0 da rede
multizona configuravel. Nenhum caso CFD, lei de vazao, acoplamento
fluidodinamico, arquivo de codigo ou decisao canonica foi alterado.

## Estado verificado

- A D96 estabelece nucleo C++ sem OpenFOAM e uma Fase 0 de contrato
  parametrico, IDs estaveis, grafo generico e casos minimos.
- A D97 exige identificador temporario durante trabalho paralelo. Esta proposta
  usa `PENDENTE-salome-tetra-contrato-semantico`; nao foi criada decisao `DNN`.
- A referencia termica atual D93 possui 59 patches. Dela, 47 sao patches
  termicos das casas: paredes, coberturas ou laje e janelas. Os demais cobrem
  terreno, pavimentos, garagens e fronteiras externas.
- O C++ atual preserva a paridade com D93, mas o contrato ainda contem
  `corte <casa> x y`, pesos de quatro quadrantes, `quadranteDaZona` e chaves
  `(patch, quadrante)`. O functionObject tambem obtem a casa do formato de nome
  `casa_<casa>_...`. Essas sao dependencias da referencia, nao uma interface
  generica para uma malha tetraedrica importada.
- O OpenFOAM v2606 oferece `ideasUnvToFoam` para UNV. SALOME e
  `salomeToOpenFOAM` nao estavam no `PATH` da sessao anterior. A conversao
  UNV, a retencao de grupos e nomes e a preservacao de elementos apenas tetra
  ainda nao foram verificadas neste projeto.

## Proposta de interface

Criar na Fase 0 um manifesto versionado de associacao:

```text
id_estavel_da_entidade -> grupo_fisico_salome -> patch_openfoam
```

Cada entidade declara papel (envoltoria, abertura ou interface), zonas que
conecta e propriedades nominais. Areas, faces e conectividade efetivamente
usadas sao inventariadas a partir da malha OpenFOAM importada. Indices de
celulas, pontos e faces podem ser usados somente durante a leitura local da
malha; nunca como identidade persistente ou chave do contrato.

O adaptador devera resolver o patch por esse manifesto, e nao inferir a zona,
edificio ou quadrante pelo nome do patch. A compatibilidade inicial exige um
caso minimo SALOME -> UNV -> `ideasUnvToFoam` com grupos, nomes, tetraedros e
`checkMesh` conferidos antes de adaptar o acoplamento existente.

## Pendencias

- Definir e validar o esquema do manifesto semantico e sua conversao para o
  contrato C++ generico.
- Demonstrar a preservacao de grupos fisicos e nomes pelo caminho de conversao
  escolhido.
- Migrar gradualmente o contrato de quadrantes para o contrato semantico sem
  perder o oraculo Python nem a paridade D93.
