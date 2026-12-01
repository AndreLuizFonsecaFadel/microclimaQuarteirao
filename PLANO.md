# Plano do projeto — microclima e temperatura interna de 4 casas

Este e o plano acordado em 2026-11-23. Ele orienta; o estado atual esta em
[`infoParaInteligencia`](infoParaInteligencia). Quando o plano mudar, editar
este arquivo e registrar o motivo em `sessoes/`.

## 1. Objetivo

Medir o impacto de construir, em etapas, quatro casas numa rua antes vazia de
uma cidade pequena:

- regime de ventos no entorno e na altura do pedestre;
- radiacao solar, sombreamento e temperatura das superficies;
- **temperatura interna de cada casa**.

**Metricas iniciais (D40):** previsao da temperatura dentro da casa e conforto a
1,5 m de altura quanto ao vento e a temperatura.

O resultado mais confiavel e a **diferenca entre cenarios**, nao o valor
absoluto da temperatura interna, que depende de hipoteses de ventilacao, uso e
ganhos internos que o CFD nao fornece.

## 2. Cenarios (uma unica familia; so a geometria muda)

| Cenario | Conteudo |
|---|---|
| E0a | terreno vazio, so vegetacao (referencia 1; D41) |
| E0b | E0a mais rua e calcadas (referencia 2; D41) |
| E1 | E0b mais casa A, terrea |
| E2 | E1 mais casa B, terrea |
| E3 | E2 mais casa C (sobrado) |
| E4 | E3 mais casa D, terrea, com laje de cobertura exposta (D75) |

As etapas acumulam: cada uma acrescenta **uma** coisa a anterior, de modo que a
diferenca entre duas etapas seguidas e efeito so daquela coisa. Pavimento de
garagem e jardim de cada lote entram junto com a casa.

Disposicao adotada como hipotese de trabalho (D15): rua no eixo leste-oeste, 2
lotes de cada lado, de frente uns para os outros. Lado norte: A (terrea) e C
(sobrado). Lado sul: B (terrea) e D (terrea). A orientacao em relacao ao mar e
aos ventos de Copacabana nao foi estudada.

## 3. Geometria tipica (hipotese de trabalho adotada pelo autor; sem fonte)

Valores meus, adotados em 2026-11-23 sem referencia verificada (D10 a D13 e D15
em `DECISOES.md`). Fontes a buscar: `FONTES_A_BUSCAR.md`, secoes 3 e 4.

| Elemento | Valor |
|---|---|
| Rua (pista) | 7,0 m |
| Calcada | 2,5 m por lado: 1,2 m livre, 0,7 m de servico, 0,6 m junto ao muro |
| Largura entre alinhamentos | 12,0 m |
| Lote | 12 x 30 m |
| Recuo frontal (jardim) | 5 m; garagem pavimentada de 3 m, resto em grama |
| Recuos laterais | 1,0 m a oeste e 2,0 m a leste da casa (3 m entre casas vizinhas); era 1,5 m de cada lado ate D55 |
| Fundos | quintal gramado de cerca de 13 m |
| Casas terreas A/B | 9 x 12 m, pe-direito 2,8 m, forro/camara equivalente e telhado ceramico de duas aguas (30 %), cumeeira a cerca de 4,4 m |
| Casa terrea D | 9 x 12 m, pe-direito 2,8 m; laje horizontal de 0,20 m diretamente exposta, sem telhado, camara de ar ou forro (D75) |
| Sobrado | mesma pegada, 2 pavimentos, cumeeira a cerca de 8 m |
| Parede | tijolo ceramico furado de 14 cm, rebocado, pintura clara |
| Janelas | vidro simples de 3 mm; proposta D80 de 16 m2 por pavimento, com posicoes e dimensoes hipoteticas; ventilacao a definir |
| Piso | laje sobre solo |

## 4. Estrategia fisica

**Duas fases.** Misturar vento e radiacao desde o inicio impede saber de onde
vem um erro.

- **Fase A — vento isotermico.** Barata e validavel contra literatura.
- **Fase B — termica com radiacao solar.** So comeca com a Fase A fechada.

**Temperatura interna: nivel B de modelagem.** O piloto anterior usa uma zona
por casa terrea e duas no sobrado C (D73). O piloto atual divide cada
pavimento em quatro aposentos acoplados termicamente, totalizando 20 zonas.
O CFD fornece conveccao e radiacao por face; o balanco resolve envoltoria e interior.
Acoplamento unidirecional no inicio; o bidirecional so entra se uma diferenca
medida o justificar. Alternativas descartadas por ora: CFD completo acoplado
(custo muito alto) e simulador de edificacoes externo (outra ferramenta).

Fase B e transiente, com ciclo diurno em dias representativos (solsticios e
equinocios), e nao instantaneos isolados, porque a temperatura interna responde
com horas de atraso. Condicao critica a incluir: tarde ensolarada com vento
fraco, avaliada pelo numero de Richardson.

## 5. Fases e portoes

A ordem de cada ciclo e: geometria, malha, parametros fisicos, modelo,
contorno, inicial. A decisao de modelagem e antecipada antes de fechar a malha,
porque dimensiona o refino de parede e a separacao de superficies por material.

| Fase | Entrega | Portao |
|---|---|---|
| 0 | repositorio, ambiente v2606 verificado, estudo fechado | documento curto com perguntas, metricas, hipoteses e ambiente verificado |
| 1 | geometria parametrica E0a a E4 em STL por tipo de superficie | superficies fechadas, medidas conferidas por script, nomes de contorno fixados |
| 2 | malha: dominio, malha de fundo comum, camadas de parede, refino a 1,5 m | 0,5 m adotada provisoriamente (D68); a comparacao E4 de 1,0/0,5 m anterior a D75 nao vale para a geometria atual e deve ser repetida; por pedido do autor, gerar a variante com janelas em 0,5 m e comparar areas e sombras com 1 m ficou no pipeline, sem execucao nesta sessao; 0,25 m e ordem/GCI ficam para o fechamento final da Fase A |
| 3 | parametros fisicos do vento: ar, rugosidade, perfil de entrada, direcoes e velocidade de referencia | **feita por hipotese (D56)**: valores adotados sem fonte, em `fisica/`; troca por dado da A652 quando houver serie |
| 4 | modelo do vento: RANS estacionario, turbulencia, esquemas, convergencia | **implementada (D57)**: `simpleFoam` + `kEpsilon` (receita do tutorial, 3 mudancas minhas), em `modelo/`; teste de fumaca no E0a e no E4 com contorno descartavel; D32 aceito pelo autor |
| 5 | contorno do vento | **implementada (D58)**: `contorno/gera_contorno.py` escreve `0.orig` nos 6 cenarios; `oeste` e `leste` `symmetry`; superficies urbanas lisas por hipotese; 300 iteracoes nos 6 sem `bounding`; D32 aceito (1,002 e 1,004) |
| 6 | inicial do vento | **fechada (D59-D61)**: perfil de equilibrio em `U`, `k` e `epsilon`, aplicado nos seis cenarios; comparacao A/B uniforme x perfil passou D60 em E0a e E4 e foi aceita pelo autor |
| 7 | reproducao da base e sensibilidades do vento | fechada operacionalmente por D66 para a geometria com quatro telhados; D75 mudou a casa D e reabre a reproducao E4 atual. `kEpsilon` estacionario segue padrao; SST continua excluido como inconclusivo |
| 8 | campanha de vento: direcoes x E0a a E4 | adiada por D69; orientacao, dominio multidirecional, matriz e custo ficam para o futuro |
| 9 | Fase B: propriedades, solo, sol, radiacao e empuxo | D71 verifica o acoplamento externo permanente em 1 m; D78 acrescenta piloto transiente com `buoyantPimpleFoam`, `solarLoad`, tracking e Python a cada passo. O teste integrado de 0,2 s verifica software, nao fontes, resposta fisica ou convergencia. D79 deixa no pipeline a avaliacao da radiacao difusa e de seu efeito sobre a temperatura interna, antes de conclusoes fisicas |
| 10 | temperatura interna: 20 aposentos nas quatro casas | Piloto com paredes internas e laje integrado por face ao CFD e exercitado em smoke MPI; ainda faltam estabilidade de 24 h, convergencia acoplada, retomada paralela e validacao fisica. D77 permanece alternativa nao implementada |
| 11 | relatorio LaTeX, com origem da geometria registrada por script, e videos | A rodada anterior de 05h--09h e o smoke de 20 zonas produziram videos e grafico. Estado, limites e caminhos em `infoParaInteligencia`; relatorio e validacao permanecem pendentes |

Metricas: razao de velocidade a 1,5 m, esteiras e pressao nas fachadas;
temperatura de superficie e do ar a 1,5 m; horas de sombra; temperatura interna
por casa; opcionalmente temperatura radiante media e UTCI no pos-processamento.

## 6. Decisoes em aberto

1. ~~Cidade e estacao~~ **decidido: Rio de Janeiro, Copacabana, estacao A652**
   (D06, D07; latitude de referencia cerca de -22,9 graus). **Em aberto:** a
   serie de vento (dados nao obtidos). Toda decisao deste plano tem a
   referencia, ou a falta dela, em `DECISOES.md`; as fontes a buscar estao em
   `FONTES_A_BUSCAR.md`.
2. ~~Entorno~~ **decidido: vazio, vento livre** (D30). Terreno a montante:
   campo com vegetacao baixa, `z0 = 0,01 m` **provisorio** (D31). Decaimento
   do perfil no dominio vazio (D32): faixa de +-5 % aceita pelo autor; medido 1,002 e 1,004 no E0a (D57, D58).
3. ~~Disposicao e dimensoes~~ **adotadas como hipotese de trabalho, sem fonte**
   (D10 a D13, D15). Em aberto: orientacao em relacao ao mar e aos ventos.
4. ~~Metrica principal~~ **decidida (D40):** temperatura interna da casa e
   conforto a 1,5 m (vento e temperatura). Em aberto: se o conforto sera so
   velocidade e temperatura do ar, ou um indice (UTCI, PET), que exige
   temperatura radiante media e umidade.
5. Tratamento da grama (evapotranspiracao) e do solo (conducao ou temperatura
   fixa).
6. Janelas: proposta visual D80 avaliada favoravelmente; piloto D82 usa
   fronteiras fechadas. Posicoes e dimensoes continuam hipoteses sem fonte;
   ventilacao por janelas abertas permanece em aberto; D96 planeja, em fases e
   primeiro sem efeito no CFD, vazao por janelas, portas e escadas.
7. Modelos de turbulencia, de radiacao solar e solvers disponiveis no v2606.
8. Ferramenta de malha. Ponto de partida adotado: `snappyHexMesh` sobre STL,
   com a verificacao de execucao em paralelo na Fase 0. O autor decidiu
   explorar tambem SALOME (`salomeToOpenFOAM`) e `blockMesh`; a escolha final
   fica para a Fase 2.

## 7. Malha mais grosseira (Fase 2): estimativa e medida

**Medido** (Fase 2, `DECISOES.md` D49 a D55): `snappyHexMesh`, fundo de 8 m,
1 m junto as casas, sem camadas de parede.

| Cenario | Celulas |
|---|---|
| E0a, E0b | 99.925 |
| E1 | 99.541 |
| E2 | 99.157 |
| E3 | 98.449 |
| E4 | 98.065 |

A estimativa de mao abaixo (cerca de 98 mil) ficou dentro de 0,1 % do E4 (valores
apos D55). Foi
feita antes da medida; um unico acerto nao valida a conta para outras malhas.
Mantida como registro das premissas. A malha de teste de 2 m nao foi gerada.

### Estimativa original (conta de mao, nao medicao)

**E uma conta de mao, nao uma medicao.** Vale como ordem de grandeza.

Premissas:

- H = 8 m (cumeeira do sobrado). Dominio pelas distancias de COST 732 e AIJ,
  a confirmar: 5H a montante, 15H a jusante, 5H lateral, 6H acima das casas.
- Vento perpendicular a rua: dominio de 232 x 104 x 56 m (1,35 milhao de m3).
- Bloco de lotes de 72 x 24 m; refino em camadas aninhadas, cada uma com o dobro
  do tamanho da anterior: 10 m de margem e 16 m de altura na camada fina,
  depois 25 m e 30 m, depois 40 m.
- Sem camadas de parede e sem refino extra de superficie, que o
  `snappyHexMesh` acrescenta. Entre 1,2 e 1,5 vez o valor, como palpite.

| Malha | Celula junto as casas | Celulas (estimativa) | Serve para |
|---|---|---|---|
| Teste | 2 m | cerca de 13 mil | so exercitar o fluxo de geracao, decomposicao e execucao; **nao resolve** o vao de 3 m entre casas (1,5 celula) |
| **Mais grosseira defensavel** | **1 m** | **cerca de 98 mil** | primeiras rodadas de vento; resolve o vao com 3 celulas e a casa de 9 m com 9, abaixo dos 10 por dimensao das boas praticas |
| Media | 0,5 m | **medida: 792.211 no E0a; 776.947 no E4** | resultado para analise; executada em 2026-11-25, ainda sem independencia demonstrada |

Uma serie de independencia de malha precisa de ao menos tres niveis. A comparacao
executada de 1,0 contra 0,5 m mostrou diferencas de campo de ate 10 % no E4 e,
sozinha, nao fecha independencia. Dobrar o
tamanho multiplica as celulas por 8: algo como 0,1, 0,8 e 6 milhoes. A mais
grosseira da serie e a de 1 m. O numero muda com a direcao do vento, porque a
extensao do dominio muda.

## 8. Regras que valem aqui

- Padrao global: `br79-hpc-docs/padroes/ORGANIZACAO_PROJETOS.md`.
- Casas simplificadas so ate onde as metricas permitirem; janelas existem
  porque a temperatura interna e metrica.
- Uma malha de fundo comum a todos os cenarios; o controle e verificado por MD5
  e `diff`, nunca declarado.
- Valores de propriedades de materiais entram com fonte; os de partida acima
  sao tipicos e nao validados.
