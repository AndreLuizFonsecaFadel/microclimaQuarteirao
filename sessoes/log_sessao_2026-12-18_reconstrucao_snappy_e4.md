# Reconstrucao Snappy E4 semantica e acoplada

## Decisoes do autor recebidas

- Escada: manter somente o vao geometrico atual, sem transferencia termica ou
  de ar.
- Portas internas: manter conducao, sem vazao interzonal.
- Alvo: E4 equivalente reconstruido primeiro.
- Propriedades de solo, evaporacao e cobertura continuam hipoteses ate haver
  validacao por serie medida.

## FATO

- O preparador de solo anterior preservava `garagem_.*` em `fixedValue`; isto
  contrariava a decisao de tratar a garagem como calcada.
- `execucao/prepara_solo_cad.py` agora inclui cada patch `garagem_*` como
  concreto: condicao `externalCoupledTemperature`, radiacao do concreto,
  media de superficie e zona-reservatorio de solo propria.
- O teste correspondente passou: 14 testes em
  `verificacao/termica/testa_adiciona_solo.py`.
- O caso novo e nao versionado esta em
  `workspace/d101_cidade_e4_semantica/snappy_sotao_solo/`. Ele contem 23 zonas
  internas (incluindo tres sotaos) e sete patches de solo: grama, asfalto,
  calcada e quatro garagens; a irradiancia `fairWeather` foi ajustada de
  2229,78119355 para 1230.
- O primeiro smoke de 60 s (`7827530`) falhou antes de qualquer resultado:
  sobrou um bloco da regra coletiva de radiacao das garagens. A reconstrucao
  dependente `7827531` foi cancelada; o caso permanece como evidencia.
- A substituicao de radiacao passou a remover o bloco completo. O teste tem 14
  verificacoes e a leitura por `foamDictionary` do novo dicionario passou.
- O smoke `v2`, CFD completo sem vento congelado e oito processos, foi
  submetido como `7827538`; a reconstrucao dependente e `7827539`.

## HIPOTESE

- Fracao evaporativa da grama 0,6, absortancia de cobertura 0,4 e solo profundo
  293,15 K sao escolhas opt-in nao validadas. A garagem usa as propriedades de
  concreto da calcada por decisao do autor, tambem sem validacao local.

## Limite atual

O adaptador CAD ainda emite aliases de patch E4 (`casa_A_*` etc.) por
compatibilidade com OpenFOAM. A identidade do contrato termico permanece D101;
a migracao completa de aliases exige o adaptador CAD generico, ainda pendente.
