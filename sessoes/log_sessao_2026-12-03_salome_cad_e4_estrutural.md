# Log de sessao — materializacao CAD SALOME do E4 (estrutural)

Identificador temporario: `PENDENTE-salome-cad-e4-estrutural` (sem DNN).
Escopo: BREP SALOME das quatro casas do E4 a partir de `geometria/arquitetura_e4.json`,
grupos fisicos e inventario estrutural medido no BREP. **Sem** malha tetraedrica, lei de vazao,
acoplamento, CFD, MPI ou termica. D93 e casos existentes intocados. Sem commit/push.

## Pedido, em resumo

Materializar paredes externas e internas, vaos de porta, lajes, escada, coberturas e volumes de ar;
criar grupos para as 135 entidades do manifesto `geometria/manifestos/E4_salome_cumeeira1m.json`;
extrair inventario do BREP; comparar com o manifesto; malha so depois de validacao estrutural.

## Artefatos (todos em `geometria/cad_salome_e4/`)

| Papel | Caminho |
|---|---|
| Gerador SALOME | `gera_cad_e4_salome.py` |
| Verificador SALOME (BREP + HDF em sessao nova) | `verifica_cad_e4_salome.py` |
| Comparador (Python puro 3.6) | `compara_inventario_manifesto.py` |
| BREP | `artefatos/e4_casas_cad.brep` |
| Estudo SALOME com grupos | `artefatos/e4_casas_cad.hdf` |
| Inventario estrutural | `artefatos/inventario_estrutural.json` |
| Verificacao | `artefatos/verificacao_brep_hdf.json` |
| Comparacao com o manifesto | `artefatos/comparacao_inventario_manifesto.json` e `.md` |
| Proveniencia (sha256 de tudo e das fontes) | `artefatos/proveniencia.json` |

BREP sha256 `b7922d23bf56f9a2e8b1c2c25299c84bcc1aad1668706d8ef88a73a827b58f1a`, identico em todas as
execucoes feitas, inclusive a final. O HDF nao e comparado por hash: carrega
metadados de estudo e nao e a referencia de identidade; a referencia e o BREP.

## Comandos

```bash
S=/nethome/dados/chave/br79/OpenFOAM/SALOME-9.14.0/salome
cd geometria/cad_salome_e4
SALOME_CAD_SAIDA=$PWD/artefatos     $S start -t gera_cad_e4_salome.py      # recusa sobrescrever
SALOME_CAD_ARTEFATOS=$PWD/artefatos $S start -t verifica_cad_e4_salome.py
python3 compara_inventario_manifesto.py artefatos
```

## Como foi feito (fatos de implementacao)

- Fonte: `arquitetura_e4.json` + `parametros.json` + `janelas_piloto.json`. Nenhuma malha OpenFOAM lida.
- Um solido de ar por zona (20), um solido de laje por zona de C (4), um corpo de cobertura por casa
  (4) e o fluido exterior; total 29 solidos, 216 faces. `MakePartition` (limite SOLID) com janelas,
  portas e retangulos de solo como ferramentas torna a particao conforme.
- Identidade das faces por geometria (plano e posicao, caixa contida no retangulo da porta/janela,
  segmento local da parede interna, retangulo da escada, retangulos do solo, planos do dominio).
  Indices de sub-shape so montam os grupos GEOM, nunca definem identidade.
- Cadeia: `ID estavel -> grupo fisico SALOME`; o grupo -> patch OpenFOAM nao foi exercido (sem malha).

## Erros encontrados e como foram resolvidos

1. `KeyError 'lados'` nos grupos auxiliares: o campo so existe nas entidades; corrigido na montagem.
2. Porta/janela casada por centroide: o centroide de uma parede com vao cai dentro do vao e roubava a
   face da parede. Trocado por caixa contida no retangulo do vao.
3. ID da cumeeira saia `telhado-cumeeira`; o manifesto usa `telhado/cumeeira`. Corrigido.
4. Paredes externas de C incluiam zonas dos dois pisos (via banda de laje). Filtro por piso.
5. Verificador reportava 0 grupos no HDF: o `ImportBREP` do proprio verificador cria no estudo um
   objeto de mesmo nome (`e4_casas_cad`) e a busca por nome pegava o objeto sem grupos. A leitura do
   HDF passou a ocorrer antes do import.

## Fatos verificados (medidos)

- BREP reimportado em sessao nova: `CheckShape` ok; 29 solidos; 216 faces; soma dos volumes
  1 351 168 m3 = volume do dominio. Todas as faces tem 1 (29) ou 2 (187) solidos vizinhos.
- 216 de 216 faces em exatamente um grupo; 0 sem grupo, 0 em mais de um.
- HDF reaberto: 158 grupos (129 de face, 29 de solido) = inventario; cada grupo tem exatamente as
  faces/solido do inventario (comparacao por centroide, area e caixa). 13 itens, todos ok.
- Manifesto: 135 entidades; 111 materializadas com grupo; **0 ausentes alem das 24 `interface:*`
  legadas, 0 extras, 0 duplicados** (IDs, nomes de grupo). Papeis e tipos: 0 divergencias.
- 62 entidades com `vinculos_malha`: 62 com o mesmo grupo do manifesto; grupo = patch em todas.
- Volumes: 20 zonas de 75,6 m3, exceto `zona:c/terreo/sudoeste` com 76,4 m3 (+0,8 m3: coluna da
  escada entre as cotas 2,8 e 3,0 m, que fura a laje).
- Areas: nenhuma indisponivel ou nao positiva. Contra dimensoes nominais, 44 de 45 coerentes
  (20 paredes internas descontada a porta, 20 portas, 4 lajes, 1 escada). A laje
  `c/terreo-superior/laje/sudoeste` mede 23,0 contra 27,0 nominais; a diferenca (-4,0 m2) e
  exatamente a area da escada.
- Posicao x,y: 0 divergencias nas 45. Posicao z: divergem as 4 lajes (+0,1 m, centro da caixa 2,9 contra
  2,8 nominal) e a escada (+1,5 m, plano horizontal contra ponto medio da rampa).
- Conectividade medida contra o manifesto: 4 divergencias, todas em telhados (`a/terreo`
  telhado-leste e telhado-oeste; `c/superior` telhado-leste e telhado-oeste). Em todas, o manifesto
  lista **mais** zonas que o contato direto/projecao em planta. Contando todas as zonas que tocam o
  corpo da cobertura, o manifesto diverge ainda em A-oeste (3 contra 4), B-leste e B-oeste (2
  contra 4): as listas de zonas dos telhados do manifesto nao seguem uma regra unica entre casas.
- Zonas declaradas na arquitetura (40 paredes/portas internas) contra as medidas: 0 divergencias.

## Hipoteses (nao verificadas)

- Portas 0,8 x 2,1 m, escada 1,0 x 4,0 m e paredes internas sem espessura sao parametros iniciais
  sem fonte (`hipoteses_pendentes` da arquitetura); toda area medida herda isso.
- O corpo da cobertura e solido (sem sotao de ar); a cobertura de A, B e C tem 93,6 m3 e a de D
  (laje) 21,6 m3.
- A convencao de `posicao_referencia_m` em z (lajes na face inferior? escada no ponto medio?) nao
  esta registrada; nao foi assumida.

## Decisoes locais de modelagem (sem DNN)

- Papeis termico/ventilatorio por tipo (regra no gerador; comparados ao manifesto: 0 divergencias).
- Grupos das 62 entidades com convencao D93 reproduzem o nome do manifesto; os das 49 restantes
  (45 internas e 4 pisos) recebem o nome **proposto** `ent__<id sem prefixo, / -> __>`. Aguardam
  ratificacao.
- Grupos de volume `vol__<rotulo>` (zonas e fluido "ar"; lajes e coberturas "solido") e 18 grupos
  auxiliares (`aux__teto__zona__*`, `aux__vao_escada__*`, `aux__laje_laje__c`) para superficies que
  o manifesto nao tem e que a futura malha precisara reconhecer.
- `area_m2` das lajes = lado inferior; as areas dos dois lados ficam registradas no inventario.

## Limitacoes

- Geometria nominal (paredes sem espessura, cumeeira plana de 1 m, sem sotao); sem malha, sem CFD.
- Verificacao em lote (GUI SALOME indisponivel sem X); "abre no SALOME sem erro" significa
  `ImportBREP`, `CheckShape` e reabertura do HDF sem erro.

## Pendencias

1. **24 `interface:*` legadas sem grupo**: sao pares de zonas, nao superficies. Cada par corresponde a
   mais de uma entidade (parede e porta; laje e escada em C/SW). O comparador lista as candidatas
   e as areas; a equivalencia nao foi inventada. Decidir o destino no contrato.
2. Ratificar os 49 nomes `ent__*`.
3. Aprovar ou rejeitar as 4 divergencias de conectividade de telhado, a diferenca de 0,8 m3 de C/SW
   e a de 4,0 m2 da laje SW. **Malha tetraedrica nao iniciada** ate essa aprovacao.
4. Fonte para portas, escada e espessura de paredes.
5. Contrato `grupo SALOME -> patch OpenFOAM` ainda nao exercido (depende da malha).

## Atualizacao - conectividade e areas por zona dos telhados

Pedido subsequente: padronizar o tratamento da cumeeira plana de 1 m e das aguas,
implementar a regra e verificar. As quatro divergencias anteriores de conectividade
foram resolvidas sem alterar IDs, grupos, patches, BREP ou D93.

### Regra aplicada

- Para cada entidade telhada, uma zona pertence a `zonas_conectadas` se a projecao
  XY da face tem sobreposicao de area positiva com o retangulo arquitetural da zona;
  contato so por linha ou ponto nao conta.
- A geracao do manifesto aplica essa regra aos retangulos locais de
  `arquitetura_e4.json`: a agua leste/oeste cobre as duas zonas daquele lado; a faixa
  central de cumeeira (1 m) cobre as quatro, com meia largura sobre cada lado.
- O inventario SALOME registra, por entidade/zona, `area_projetada_m2` e
  `area_superficie_m2`. Nesta geometria, as faces de telhado sao planas e retangulares
  alinhadas aos eixos; a area real inclinada e repartida em proporcao a area projetada.
  Essa hipotese geometrica esta explicita em `metodo_area_por_zona` e no relatorio.
- `zonas_via_corpo` permanece como informacao distinta: todas as zonas tocadas pelo
  solido completo da cobertura. Nao e usada como conectividade de uma face telhada.

### Alteracoes e evidencias

- `geometria/gera_manifesto_canonico.py` agora deriva as listas de zonas a partir
  dos retangulos arquiteturais, largura da casa e cumeeira de 1 m. O manifesto
  regenerado mantem 135 entidades e 62 vinculos; os IDs e os patches nao mudaram.
- `geometria/cad_salome_e4/gera_cad_e4_salome.py` calcula as areas projetadas e
  reais por zona diretamente das faces do BREP. O JSON do inventario passou para
  `inventario-estrutural-cad-e4-0.2`.
- Para cada uma das 3 cumeeiras: 4 zonas, 3,000 m2 projetados e 3,000 m2 de
  superficie real por zona; total 12,000 m2.
- Para cada uma das 6 aguas: 2 zonas, 24,000 m2 projetados e 25,056735621 m2
  reais por zona; totais 48,000 m2 projetados e 50,113471 m2 reais. As duas zonas
  recebem a mesma area, com precisao de 9 casas decimais.
- Comparacao regenerada: 9 telhados; 0 divergencias entre manifesto e BREP;
  0 mapas zonais invalidos; soma das areas projetadas e reais conferida em todas as 9 entidades.
- BREP SHA256 permanece
  `b7922d23bf56f9a2e8b1c2c25299c84bcc1aad1668706d8ef88a73a827b58f1a`;
  29 solidos, 216 faces e 158 grupos. Verificador SALOME reabriu BREP/HDF e passou
  os 13 itens. Manifesto validado pelo próprio `valida_rede_multizona.py`, invocado
  pela geração canônica.
- Ainda pendentes: diferença de volume de C/SW (+0,8 m3), área da laje SW de C
  (-4,0 m2 por abertura da escada), referencias em z de lajes/escada, ratificacao
  de 49 nomes `ent__*` e destino das 24 interfaces legadas. **Nenhuma malha
  tetraedrica foi gerada.**

### Comandos executados nesta atualização

```bash
python3 geometria/gera_manifesto_canonico.py
SALOME_CAD_SAIDA=/tmp/cad_roof_v5 salome start -t gera_cad_e4_salome.py
SALOME_CAD_ARTEFATOS=/tmp/cad_roof_v5 salome start -t verifica_cad_e4_salome.py
python3 geometria/cad_salome_e4/compara_inventario_manifesto.py /tmp/cad_roof_v5
python3 -m py_compile geometria/gera_manifesto_canonico.py \
  geometria/cad_salome_e4/gera_cad_e4_salome.py \
  geometria/cad_salome_e4/compara_inventario_manifesto.py
```

Uma primeira execução do gerador falhou ao tentar tratar um grupo auxiliar sem ID
como telhado; a detecção agora exige ID não vazio. A pasta temporária usada nessa
tentativa ja continha um BREP da execucao parcial; a execucao final foi feita em
`/tmp/cad_roof_v5`, com saida limpa. Os arquivos finais foram copiados para
`geometria/cad_salome_e4/artefatos/`, e a verificação foi repetida lá.

## Revisao de semantica da escada e fechamento do gate estrutural

O pedido desta continuacao foi tomar a proxima decisao tecnica sem avancar a
malha. A revisao concluiu que as quatro interfaces do manifesto sao relacoes
entre pares de zonas, enquanto a arquitetura fornece para a escada somente a
caixa de abertura, a largura e o desnivel. Ela nao fornece lances, degraus,
espelhos ou a geometria do corpo. Portanto, nenhuma das 24 interfaces recebe
grupo fisico proprio e a escada nao e representada por uma face que nao seja
realmente escada.

### Alteracoes

- `gera_cad_e4_salome.py` passou a manter uma linha de inventario para cada um
  dos 135 IDs do manifesto. As 24 `interface:*` ficam como
  `relacao_logica_sem_superficie_unica`, sem grupo ou area. A escada fica como
  `pendente_geometria_fisica`, tambem sem grupo e sem area de escada.
- A face horizontal compartilhada que marcava o topo da abertura deixou de
  ser atribuida ao ID fisico da escada e passou ao grupo auxiliar
  `aux__abertura_escada__zona__c__terreo__sudoeste`. O grupo mede a abertura,
  nao degraus nem a area da escada.
- A convencao das 48 entidades fisicas sem vinculo de patch ficou explicita:
  `ent__` + ID sem prefixo `entidade:` e `/` convertido em `__`. As 62 entidades
  com vinculo continuam usando o nome do manifesto e o mesmo patch.
- O comparador agora separa medidas das linhas apenas logicas ou pendentes.
  Para lajes, compara z com a face inferior, convencao confirmada por
  `cota_inferior_m` da arquitetura, em vez do centro da caixa.

### Evidencias finais

- Inventario cobre os 135 IDs; 110 tem grupo fisico, 24 sao relacoes logicas e
  uma escada e pendente. Ausentes, extras e duplicados: zero. Os 62 vinculos do
  manifesto continuam identicos; origem dos outros 48 nomes registrada como
  `id-estavel-normalizado`. A importacao da malha completa e a criacao/verificacao
  dos patches OpenFOAM ainda nao foram exercidas.
- A area auxiliar da abertura e 4,0 m2. A laje SW mede 23,0 m2, igual a
  27,0 m2 menos o vao de 4,0 m2. O volume de ar C/SW mede 76,4 m3 contra 75,6
  m3 nominal; o adicional de 0,8 m3 confere com 4,0 m2 x espessura de laje de
  0,2 m. Nenhuma area/posicao medida das 44 entidades fisicas comparaveis
  diverge do esperado; as areas por zona dos nove telhados continuam validas.
- O BREP conserva o SHA-256
  `b7922d23bf56f9a2e8b1c2c25299c84bcc1aad1668706d8ef88a73a827b58f1a`;
  tem 29 solidos e 216 faces. O HDF tem 158 grupos; a reabertura SALOME
  confirmou correspondencia das faces/solidos e passou 14 verificacoes. Todas
  as faces aparecem exatamente uma vez em grupo semantico ou auxiliar.
- Proveniencia com hashes dos artefatos, fontes e scripts: `geometria/cad_salome_e4/artefatos/proveniencia.json`.
- A verificacao estrutural nao libera a malha: a geometria fisica da escada
  segue indefinida. Nenhuma malha tetraedrica, lei de vazao, acoplamento,
  simulacao termica, CFD ou MPI foi executado. D93 e casos CFD existentes nao
  foram alterados; `DECISOES.md` nao foi editado.

### Comandos desta revisao

```bash
SALOME_CAD_SAIDA=/tmp/cad_semantic_gate_1203 \
  /nethome/dados/chave/br79/OpenFOAM/SALOME-9.14.0/salome start -t gera_cad_e4_salome.py
SALOME_CAD_ARTEFATOS=/tmp/cad_semantic_gate_1203 \
  /nethome/dados/chave/br79/OpenFOAM/SALOME-9.14.0/salome start -t verifica_cad_e4_salome.py
python3 geometria/cad_salome_e4/compara_inventario_manifesto.py geometria/cad_salome_e4/artefatos
python3 -m py_compile geometria/cad_salome_e4/gera_cad_e4_salome.py \
  geometria/cad_salome_e4/verifica_cad_e4_salome.py \
  geometria/cad_salome_e4/compara_inventario_manifesto.py
```

## Representacao da escada aprovada pelo autor

O autor esclareceu que o vao na laje basta para os calculos e que a escada deve
permanecer visualmente como ja estava, sem detalhamento de degraus. A decisao
resolve a pendencia anterior sem acrescentar geometria: o plano horizontal do
vao passa a pertencer ao grupo semantico estavel da escada,
`ent__c__terreo-superior__escada__principal`. O inventario o declara como
`geometria_representada: abertura_horizontal`, com area medida de 4,0 m2 e
limitacao explicita de que nao representa lances, degraus ou corpo solido.

As 24 `interface:*` continuam como relacoes logicas sem superficie propria e
sem grupo, pois representam pares de zonas, nao faces. Nenhum ID fica com
geometria fisica pendente.

### Verificacao apos a aprovacao

- BREP geometricamente inalterado; SHA-256 continua
  `b7922d23bf56f9a2e8b1c2c25299c84bcc1aad1668706d8ef88a73a827b58f1a`.
  O HDF e o inventario foram atualizados para incluir o grupo semantico da
  abertura, mantendo 29 solidos, 216 faces e 158 grupos totais (111 grupos de
  entidade, 18 auxiliares e 29 de solido).
- SALOME reabriu o HDF, conferiu o grupo `ent__c__terreo-superior__escada__principal`
  com area 4,0 m2 e passou 15/15 verificacoes, incluindo cobertura de todas as
  faces e unicidade por assinatura geometrica.
- Comparacao: 135/135 IDs; 111 com grupo fisico; 24 relacoes logicas sem grupo;
  zero ausentes, extras, duplicados, divergencias de conectividade ou areas
  incoerentes. As 45 comparacoes de area incluem a abertura, nao a area de
  degraus. O volume de C/SW e a area liquida da laje continuam reconciliados.
- Os 62 vinculos existentes mantem os nomes de grupo do manifesto; os outros
  49 grupos de entidade usam normalizacao deterministica do ID. A importacao
  da malha completa e a validacao dos patches OpenFOAM seguem fora desta etapa.
- O gate estrutural CAD esta validado para a representacao aprovada. Nenhuma
  malha tetraedrica foi iniciada. Sem lei de vazao, acoplamento, simulacao
  termica, CFD ou MPI; D93 e casos existentes intocados; sem DNN, commit ou push.

Comandos de validacao adicionais: o gerador e verificador SALOME rodaram em
`/tmp/cad_stair_opening_1203`; `python3 geometria/testa_arquitetura_e4.py` e
`python3 microclimaQuarteiraoCpp/testes/testa_rede_multizona.py` retornaram
`ok`. Os artefatos finais foram instalados em `geometria/cad_salome_e4/artefatos/`
e o verificador SALOME foi repetido nesse diretorio.
