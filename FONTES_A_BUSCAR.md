# Fontes a buscar

Lista para o autor buscar na internet. **Nenhuma destas fontes foi lida**, salvo
onde o estado diz o contrario. Titulos, autores e anos vieram de memoria ou de
citacoes dentro de tutoriais do v2606 e **podem estar errados**: confirmar no
proprio documento antes de citar. Numero de lei, decreto ou norma que eu nao
tinha certeza ficou sem numero, de proposito.

Ao encontrar uma fonte, anotar no `DECISOES.md` (valor, pagina ou tabela, data
de acesso) e trocar o estado da decisao de "sem fonte" para "verificada".

Estados: **citada em tutorial** (a citacao existe no README do v2606, o texto
nao foi aberto), **DOI confirmado** (o DOI resolveu, o conteudo nao foi aberto),
**memoria** (nao conferida em lugar nenhum).

## 1. Clima e dados de Copacabana (D06, D07)

| Fonte | Para que | Estado |
|---|---|---|
| INMET, dados historicos horarios, estacao A652 Forte de Copacabana. Portal `portal.inmet.gov.br/dadoshistoricos` (arquivos anuais `.zip`) | vento (velocidade e direcao), radiacao global, temperatura e umidade horarios | portal conferido; dados **nao baixados** |
| INMET, Normais Climatologicas do Brasil (periodo 1991-2020) | clima medio do Rio, escolha de dias tipicos | memoria |
| Arquivo climatico anual do Rio (formato EPW/TMY): buscar por INMET, LABEEE/UFSC e EnergyPlus weather data | ano tipico para a Fase B e para o balanco da casa | memoria |
| ERA5, Hersbach et al. (2020), Quarterly J. Royal Meteorological Society | vento de reanalise, alternativa se a serie do INMET falhar | memoria |
| Alvares et al. (2013), Koppen's climate classification map for Brazil, Meteorologische Zeitschrift 22(6), 711-728. DOI 10.1127/0941-2948/2013/0507 | tipo climatico do Rio | DOI confirmado |
| ABNT NBR 15220-3, zoneamento bioclimatico brasileiro | zona bioclimatica do Rio (**pela memoria, zona 8; nao conferido**) | memoria |
| Atlas eolico do estado do Rio de Janeiro (buscar se existe versao publica) | direcoes e velocidades predominantes | memoria |

## 2. Vento e camada limite (D31, D32, D20, D21, D56)

Valores de vento de D56 (180 graus, `Uref` 3 m/s, `Zref` 10 m, `rho` 1,2) sao
hipotese sem fonte. Para trocar por dado: da A652, buscar a **altura do
anemometro**, a **rosa dos ventos** (frequencia por direcao) e a velocidade a 10 m
por direcao, na serie do INMET da secao 1.

| Fonte | Para que | Estado |
|---|---|---|
| Wieringa (1992), Updating the Davenport roughness classification, J. Wind Eng. Ind. Aerodyn. 41-44, 357-368. DOI 10.1016/0167-6105(92)90434-C | tabela de `z0` por tipo de terreno (D31) | DOI confirmado |
| Eurocode EN 1991-1-4, categorias de terreno | `z0` por categoria (alternativa) | memoria |
| ABNT NBR 6123, forcas devidas ao vento em edificacoes | norma brasileira de vento, categorias de terreno e fator de rugosidade | memoria |
| Hargreaves e Wright (2007), On the use of the k-epsilon model in commercial CFD software to model the neutral atmospheric boundary layer, J. Wind Eng. Ind. Aerodyn. 95(5), 355-369. DOI 10.1016/j.jweia.2006.08.002 | origem de `z0 = 0,01 m`; perfil e manutencao da ABL em dominio vazio (D32/Fase 7) | citada no tutorial; DOI confirmado, artigo nao lido |
| Hoxey, Richards e Short (2002), A 6 m cube in an atmospheric boundary layer flow, Part 1: Full-scale and wind-tunnel results, Wind and Structures 5(2-4), 165-176. DOI 10.12989/was.2002.5.2_3_4.165 | candidato a validacao experimental do modelo em torno de obstaculo; caso separado de E0a | DOI e metadados confirmados no Crossref; artigo e dados nao lidos |
| Richards, Quinn e Parker (2002), A 6 m cube in an atmospheric boundary layer flow, Part 2: Computational solutions, Wind and Structures 5(2-4), 177-192. DOI 10.12989/was.2002.5.2_3_4.177 | solucoes computacionais para o caso do cubo; referencia complementar, nao dado experimental | citada no tutorial; DOI confirmado, artigo nao lido |
| Richards e Hoxey (1993), Appropriate boundary conditions for computational wind engineering models using the k-epsilon turbulence model, J. Wind Eng. Ind. Aerodyn. 46-47, 145-153 | base das condicoes de entrada de camada limite | memoria |
| Franke et al., COST Action 732, Best practice guideline for the CFD simulation of flows in the urban environment (2011) | tamanho de dominio e resolucao (D20, D21) | memoria |
| Tominaga et al. (2008), AIJ guidelines for practical applications of CFD to pedestrian wind environment around buildings, J. Wind Eng. Ind. Aerodyn. 96(10-11), 1749-1761 | idem | memoria |

## 3. Geometria urbana (D10, D11, D12)

Buscar o que **vale hoje**, pois lei e decreto mudam. Sem numero, de proposito.

| Fonte | Para que | Estado |
|---|---|---|
| Plano Diretor do Municipio do Rio de Janeiro | parametros urbanisticos | memoria |
| Codigo de Obras e Edificacoes do Municipio do Rio de Janeiro | recuos, pe-direito minimo, area de ventilacao e iluminacao | memoria |
| Legislacao municipal de parcelamento do solo e de logradouros | largura de rua e de calcada, tamanho minimo de lote | memoria |
| ABNT NBR 9050, acessibilidade | largura minima livre de calcada (**pela memoria, 1,20 m**; nao conferido) | memoria |
| Prefeitura do Rio, manuais de calcada e de projeto viario (buscar o vigente) | calcada, arborizacao, pavimento | memoria |

## 4. Propriedades termicas e superficies (D13, D14)

| Fonte | Para que | Estado |
|---|---|---|
| ABNT NBR 15220-2, calculo de transmitancia, capacidade e atraso termicos | parede de tijolo furado, laje, telhado, vidro | memoria |
| ABNT NBR 15575 (partes 1 e 4 a 5) | desempenho termico de edificacao habitacional; criterios para a temperatura interna no Rio | memoria |
| ASHRAE Handbook of Fundamentals, capitulo de propriedades dos materiais e de carga solar | condutividade, calor especifico, emissividade, modelo de ceu claro | memoria |
| Oke, Mills, Christen e Voogt (2017), Urban Climates, Cambridge University Press | refletancia e emissividade de asfalto, concreto e grama; balanco de energia urbano | memoria |
| Akbari et al., artigos de refletancia solar de pavimentos | refletancia do asfalto | memoria |
| Allen et al. (1998), FAO Irrigation and Drainage Paper 56, evapotranspiracao | tratamento da grama (item 5 das decisoes em aberto) | memoria |

### 4.1 Valores lidos para solo, calcada e rua (acesso em 2026-12-14)

Leitura de paginas na internet, para a proposta `PENDENTE-d101-modelo-termico-solo`.
**Nenhum valor foi aplicado a caso**: hoje os tres patches usam o mesmo
`emissividade 0,90` e `absortividade 0,60`. A tabela e candidata; adotar e
decisao do autor (D14).

| Material | Grandeza | Valor lido | Fonte e o que ela e | Estado |
|---|---|---|---|---|
| Asfalto (pavimento escuro) | absortividade solar | 0,80 a 0,95 | LBNL Heat Island Group, "Cool Pavements" (heatisland.lbl.gov/coolscience/cool-pavements): "dark pavements ... absorb 80-95% of sunlight" | lido; pagina institucional |
| Asfalto | emissividade | 0,93 | Engineering ToolBox, "Emissivity Coefficients" (valor a 300 K) | lido; fonte secundaria, sem referencia primaria na pagina |
| Concreto | absortividade solar | 0,60 | Engineering ToolBox, "Absorbed Solar Radiation" | lido; fonte secundaria |
| Concreto | emissividade | 0,85 (liso) a 0,94 (rugoso) | Engineering ToolBox, "Emissivity Coefficients" | lido; fonte secundaria |
| Grama | absortividade solar e emissividade | **nao encontrado** | as duas paginas acima nao trazem grama | sem fonte; ver Oke et al. (2017) e FAO-56 (secao 4) |
| Grama | absortividade solar e emissividade | **proposta, hipotese**: alfa 0,78 (albedo ~0,22) e epsilon 0,95 | conhecimento geral de climatologia urbana, de memoria; nao conferido em fonte | sem fonte; conferir em Oke et al. (2017) antes de citar |

**Valores provisorios em `termica/materiais.json` (2026-12-15), todos hipotese de
memoria, nenhum lido em fonte:** grama alfa 0,78, epsilon 0,95, k 1,0 W/mK,
rho*c 2,0e6 J/m3K; asfalto alfa 0,85, epsilon 0,93, k 1,0, rho*c 2,0e6; concreto
alfa 0,60, epsilon 0,90, k 1,4, rho*c 2,0e6. A espessura efetiva sai de
`termica/materiais.py` (casa a admitancia diaria do semi-infinito): 0,116 m
(grama, asfalto) e 0,137 m (concreto). Trocar o valor e editar o JSON; o teste
`verificacao/termica/testa_materiais.py` mede o erro de amplitude e fase.

Condutividade, calor especifico, densidade e espessura efetiva por material
(entrada do balanco 1D do solo) **nao foram lidos em fonte**. Faltam tambem a absortividade
medida do asfalto envelhecido e do concreto da calcada do Rio. Os valores acima
sao faixas de catalogo, nao medicao do local; usa-los como valor unico seria
escolher um ponto da faixa sem criterio, e essa escolha e hipotese.

## 5. Radiacao solar no OpenFOAM v2606

A autoridade aqui e o **codigo do v2606**, nao a internet. Ler, em
`OpenFOAM-v2606/src/thermophysicalModels/radiation/`, a implementacao do
`solarLoad` e do `viewFactor`, para saber qual modelo de ceu claro (`fairWeather`,
parametros A, B e C) e de onde vem. O tutorial `externalSolarLoad` so mostra um
uso, com Toquio. Se a documentacao on-line do OpenFOAM v2606 (openfoam.com)
descrever o modelo, buscar la tambem. Estado: **lido (2026-12-16)**.

Fato verificado no codigo: `solarCalculator.C:313` calcula
`directSolarRad = A / exp(B / sin(beta))`. Com `B = 0,142` e sol no zenite,
`A = 2229,78` (valor copiado do tutorial `simpleCarSolarPanel`, que e o que o
projeto usava) da 1934 W/m2, acima da constante solar (1361 W/m2). Os tutoriais
`externalSolarLoad` e `solarBeamWithTrees` usam `A = 500`.

**Fonte lida em 2026-12-15:** tabela 7.6 de *Renewable and Efficient Electric
Power Systems* (2a ed., fonte declarada: ASHRAE 1993) reproduz para janeiro
`A = 1230 W/m2`, `B = 0,142`, `C = 0,058`; a mesma tripla aparece em tabela de
ASHRAE clear-sky de material didatico. Portanto os tres coeficientes do caso
de janeiro foram corrigidos para esses valores. **Limite:** a tabela e de ceu
claro generico, nao uma calibracao por radiometro em Copacabana; a irradiancia
absoluta local continua sem validacao. Registrado como
`PENDENTE-d101-irradiancia-fairweather-A`.

## 6. Conforto a 1,5 m (D40)

| Fonte | Para que | Estado |
|---|---|---|
| Brode et al. (2012), Deriving the operational procedure for the Universal Thermal Climate Index (UTCI), Int. J. Biometeorology 56, 481-494 | definicao do UTCI: entradas (temperatura do ar, radiante media, vento, umidade) e faixas de estresse | memoria |
| Hoppe (1999), The physiological equivalent temperature (PET), Int. J. Biometeorology 43, 71-75 | alternativa ao UTCI | memoria |
| Blocken e Carmeliet (2004), Pedestrian wind environment around buildings: literature review and practical examples, J. Thermal Envelope and Building Science 28 | criterios de conforto de vento de pedestre (Lawson, Davenport, NEN 8100) | memoria |
| Normas ou ferramentas brasileiras de conforto termico ao ar livre no Rio (buscar se existem) | adaptacao a clima tropical | memoria |

## 7. Quando a fonte for encontrada

1. Anotar no `DECISOES.md`: fonte completa, pagina ou tabela, valor e data de
   acesso.
2. Se o valor diferir do adotado, **mudar a decisao e dizer isso no log**, em
   vez de ajustar a fonte ao valor.
3. Rodar `git grep` pelo id da decisao e atualizar `PLANO.md` e
   `infoParaInteligencia` se o valor mudar.
