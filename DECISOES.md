# Registro de decisoes e referencias

Regra do projeto: **toda decisao tem a sua referencia anotada aqui.** Cada linha
diz de onde veio o valor e se a fonte foi verificada. Decisao sem fonte fica
marcada `sem fonte`; nao e escondida nem promovida a fato.

Estados da referencia:

- **verificada**: a fonte foi aberta ou o resultado foi medido, e o dado conferido.
- **a verificar**: citada de memoria ou conhecida de modo geral; nao conferida.
- **sem fonte**: valor tipico proposto, sem referencia. Precisa ser referenciado
  ou trocado antes de entrar em qualquer resultado.
- **decisao do autor**: escolha de quem conduz o projeto; nao precisa de fonte
  externa, mas o motivo, se houver, fica registrado.

## Decisoes do autor

| Id | Decisao | Motivo registrado |
|---|---|---|
| D101 | **Usar IDs semanticos hierarquicos, independentes de quantidade, geometria, malha e patch, para a rede multizona** | pedido do autor consolidado em 2026-12-08. Ver secao "D101". |
| D100 | **O contrato multizona deve aceitar tanto malhas importadas do SALOME quanto malhas geradas por `snappyHexMesh`** | decisao do autor, 2026-12-02. Ver secao "D100". |
| D99 | **Avaliar D97--D98 ao fim do piloto paralelo antes de propor o metodo como padrao de outros repositorios** | decisao do autor, 2026-12-02. Ver secao "D99". |
| D98 | **O `infoParaInteligencia` da raiz e o quadro unico obrigatorio de coordenacao entre chats e agentes** | decisao do autor, 2026-12-02. Ver secao "D98". |
| D97 | **Em trabalho paralelo, somente o agente integrador atribui IDs `DNN`; os demais usam `PENDENTE-<tema>-<slug>` ate a consolidacao** | decisao do autor, 2026-12-02. Ver secao "D97". |
| D01 | Ordem do ciclo: geometria, malha, parametros fisicos, modelo, contorno, inicial | decisao do autor |
| D02 | Cenarios E0 (vazio) a E4; quatro casas em etapas (terrea, terrea, sobrado, terrea) | decisao do autor; E0 e acrescimo proposto como referencia |
| D03 | Metrica inclui a **temperatura interna** de cada casa | decisao do autor |
| D04 | Ferramenta de malha: comecar por `snappyHexMesh`; explorar tambem SALOME e `blockMesh` | decisao do autor |
| D05 | Tutoriais do v2606 sao referencia de sintaxe; nao serao executados os de radiacao | decisao do autor |
| D06 | **Localidade de referencia: Rio de Janeiro (RJ)** | decisao do autor, 2026-11-23 |
| D07 | **Bairro: Copacabana; estacao A652 Forte de Copacabana** | decisao do autor, 2026-11-23; ressalvas na secao D06 |
| D30 | **Entorno vazio: so as quatro casas, vento chegando livre** | decisao do autor, 2026-11-23 |
| D40 | **Metricas iniciais: previsao da temperatura interna da casa; conforto a 1,5 m quanto a vento e temperatura** | decisao do autor, 2026-11-23. Definicao de "conforto" (so vento e temperatura do ar, ou indice) em aberto |
| D41 | **Etapas acumulativas: E0a terreno so com vegetacao, E0b com rua e calcadas, depois casa a casa (E1 a E4)** | decisao do autor, 2026-11-23; supera o E0 unico de D02 |
| D40b | **Conforto: base = U/Uref e temperatura do ar a 1,5 m; indice (UTCI) so como opcao na Fase 9** | autor delegou ("faca a sua sugestao"), 2026-11-23; **minha sugestao, sem fonte**. **Aceita pelo autor** em 2026-11-23 ("Aceito sua sugestao") |
| D46 | **Layout das casas: A norte-oeste (terrea), B sul-oeste (terrea), C norte-leste (sobrado), D sul-leste (terrea); E1 = E0b + A, E2 = + B, E3 = + C, E4 = + D. Casa 9 x 12 m, recuo frontal 5 m, lateral 1,5 m, garagem pavimentada de 3 x 5 m na frente, lado oeste. A, B e C tem telhado de 2 aguas, 30 %, cumeeira ao longo de y; sem beiral saliente. D75 substitui o telhado de D por laje exposta** | autor aprovou construir as casas "individualmente para analise", 2026-11-23; **valores meus, sem fonte** (detalham D10 a D13 e D15). Excecao de D por pedido do autor em 2026-11-26. Ver secoes "D46 e D47" e D75 |
| D47 | **Alturas: pe-direito 2,8 m, laje 0,2 m; beiral = pavimentos x 3,0 m (A/B: beiral 3,0 m, cumeeira 4,35 m; C: beiral 6,0 m, cumeeira 7,35 m; D: laje plana em z = 3,0 m por D75)** | **valores meus, sem fonte**; laje era 0,3 m (beiral 3,1 m) ate D55. Cumeeira do sobrado fica 0,65 m abaixo de H = 8 m (H e arredondado, D20) |
| D48 | **Figuras de geometria renderizadas no ParaView, nao no matplotlib** (mesmas janelas, angulos e conteudo) | pedido do autor, 2026-11-23. Ver secao "D48" |
| D49 | **Malha grosseira: `snappyHexMesh` sobre os STL, fundo `blockMesh` de 8 m (13 x 29 x 7), nivel 3 (1 m) junto as casas, caixas de refino fixas, igual nos seis cenarios; so o ar (solo de D33 fora)** | autor aceitou 1 m como "grosseira", 2026-11-23; parametros em `malha/parametros_malha.json`. Ver secao "D49 a D53" |
| D50 | **`snappyHexMesh` roda em serie, de proposito** | o paralelo gera malha que depende da decomposicao, e o campo longe das casas tem de ser igual entre cenarios (medido: 0 diferencas em grade de 0,5 m). Nao contradiz D23 |
| D51 | **Sem camadas de parede; sem refino de pisos e garagens como superficie; ar interno das casas fora da malha (`locationInMesh` no ar externo)** | escolha minha, sem fonte; camadas e `y+` ficam para a Fase 3 a 5. A temperatura interna vem do balanco de zonas D70/D73; D73 supera a zona unica de D22 para o sobrado C |
| D52 | **Fundo separado em patches por `topoSet` + `createPatch`: `rua_asfalto`, `calcada`, `garagem_A..D`, `terreno_grama`. O fundo do `blockMesh` ja se chama `terreno_grama`** | escolha minha. `createPatch constructFrom patches` duplicava faces; resolvido assim. Empate rua/calcada (3,5 m cai no meio de celula de 1 m) vai para a rua |
| D53 | **Falha `Concave cells (using face planes)` do `checkMesh` aceita para o fim da Fase 2, com ressalva** | medida (`malha/analisa_concave.py`, codigo em `primitiveMeshCheck.C`, `checkConcaveCells`): o teste marca tambem face **coplanar**. No E0a, 3.733 marcadas, todas coplanares (faces de 1 m da mesma celula de 2 m, em z = 16 m, do refino do vizinho), **0 reentrantes**. No E4, 3.149 marcadas: 3.053 de transicao de nivel (quase todas coplanares, cos < 1e-3 em 3.013) e **96 celulas de nivel 3 junto as casas, com cos 0,05 a 0,22** (reentrancia real, no encontro parede-telhado, z ~ 3,4 m, x = +-10,5 m). **Efeito sobre a solucao nao avaliado**; nenhum solver foi rodado |
| D54 | **Refino de aresta no `snappyHexMesh` testado no E4 e NAO promovido; padrao segue `implicito`** | medido em 3 variantes na geometria anterior a D55 (`workspace/arestas/`, `gera_malha.py --arestas=modo:nivel --destino=DIR`). Nenhuma era limpa; **superado por D55**, que resolveu alinhando a geometria. A opcao `--arestas` continua no gerador. Ver secao "D54" |
| D55 | **Geometria alinhada a grade de 1 m da malha: recuo lateral 1,5 -> 1,0 m (casa 9 m encostada a oeste: 1,0 m a oeste, 2,0 m a leste) e laje 0,3 -> 0,2 m (beiral 3,1 -> 3,0 m). Padrao de malha segue `implicito`; D54 nao e usado** | autor escolheu a opcao 3 (alinhar a geometria) em 2026-11-23, sem fixar valores; **valores meus, sem fonte**, os de menor impacto (casa 9 x 12 m, pe-direito 2,8 m e 3 m entre casas vizinhas inalterados). Mede: 0 celulas reentrantes (cos > 0,01) nos quatro cenarios com casas, 0 celulas de nivel 3 marcadas, skewness maxima 0,72 (era 2,42). Ver secao "D55" |
| D61 | **Iniciais uniforme e por perfil aceitas como suficientemente equivalentes para a Fase 6, nos testes E0a e E4** | autor, 2026-11-24, apos comparar 2000 iteracoes de cada par: as quatro rodadas passaram D60; diferenca maxima nas sondas 0,00000461% no E0a e 0,100646% no E4. O autor aceitou as diferencas como suficientes para fechar a Fase 6; isso nao e validacao fisica. Ver secao "D61" |
| D62 | **Fase 7: `atmDownstreamDevelopment` serve para reproduzir/verificar a manutencao de uma camada limite atmosferica neutra em dominio vazio; nao e, sozinho, validacao experimental do escoamento urbano. O cubo de 6 m de Hoxey, Richards e Short (2002), Parte 1, fica registrado como candidato a comparacao experimental** | avaliacao tecnica e registro dos dois casos a pedido do autor, 2026-11-24. O tutorial compara perfis digitizados de estudos publicados; os metadados do DOI da Parte 1 indicam resultados em escala real e tunel de vento, mas o artigo e os dados quantitativos nao foram lidos. Nenhum caso foi escolhido ou executado. Ver secao "D62" |
| D63 | **Fase 7: pular a validacao externa do tutorial e do cubo, manter reproducao E0a e sensibilidades; dispensar esse portao antes da Fase B, que pode avancar apos a Fase 8 e a verificacao dos modelos de radiacao** | autor, 2026-11-24, apos esclarecimento de escopo. A dispensa nao valida fisicamente o modelo; as sensibilidades e a campanha de vento continuam pendentes. Os casos de D62 ficam para avaliacao futura. Ver secao "D63" |
| D64 | **Fase 7: reutilizar os baselines E0a/E4 da Fase 6 apos conferir entradas; submeter quatro sensibilidades E4 (rugosidade da rua, `kOmegaSST`, laterais `slip`)** | escopo submetido pelo autor em 2026-11-24. Execucao e comparacao registradas na secao "D64"; SST permaneceu instavel e precisa de decisao sobre repeticao/exclusao. |
| D65 | **Sem video MP4 na rotina padrao; gerar ao menos uma imagem final na mesma vista do setup de video** | pedido do autor em 2026-11-24 para as quatro variantes D64 e futuras rodadas. Uma PNG por caso, `|U|` em z = 1,5 m, camera de cima; videos ficam opt-in. Ver secao "D65" |
| D66 | **Fechar a Fase 7 operacionalmente com `kEpsilon`; excluir `kOmegaSST` da campanha como inconclusivo; usar RANS estacionario na campanha e manter o transiente de 300 s como analise complementar. A oscilacao localizada do `kEpsilon` e aceita como limitacao numerica documentada, nao como convergencia perfeita** | decisao do autor, 2026-11-25 ("1. Ok"), apos o teste controlado E4 de 4000 iteracoes: deriva maxima das sondas de 0,0206 % em `U`, 0,00848 % em `k` e 0,0131 % em `epsilon`; entre 3500 e 4000, diferenca L2 de 0,0488 % em `U`, mas 44 de 98.065 celulas mudaram mais de 0,01 m/s, com maximo localizado de 0,218 m/s. Nao e validacao fisica. |
| D67 | **Padrao de views estacionarias: quatro PNGs finais, com vistas completas de `|U|` em z = 1,5 e 4,5 m e vistas LIC ampliadas sobre casas/esteiras nas mesmas alturas** | decisao do autor, 2026-11-25 ("Estas views podem ser um padrao para este projeto"), apos inspecao das vistas da malha de 0,5 m. Imagens 1200 x 1600, camera superior e escala de `|U|` de 0 a 4 m/s; MP4 permanece opt-in. D67 amplia e substitui o conjunto minimo de uma imagem da D65. LIC mostra a direcao do campo RANS estacionario no plano, nao trajetorias nem LES. |
| D68 | **Adotar a malha de 0,5 m provisoriamente; deixar a terceira resolucao de 0,25 m para o fechamento final da Fase A** | autor, 2026-11-25 ("1 e 2 ok" e anteriormente "vamos fazer so no final"). A malha de 0,5 m corrige a representacao do solo e estabiliza o E4, mas nao e independente: diferencas entre 1,0 e 0,5 m chegam a 9,97 % no L2 de `U` e 20 % na area de recirculacao. Resultados intermediarios devem declarar essa sensibilidade. |
| D69 | **Adiar a campanha multidirecional da Fase 8 e o redimensionamento do dominio; iniciar um piloto termico permanente para 15 de janeiro, 15h BRT, ceu claro, vento sul de 0,5 m/s a 10 m e malha de 0,5 m** | autor, 2026-11-25: direcoes e dominio ficam para o futuro; pediu horario critico e implementacao do teste permanente. Data, ceu claro e estado meteorologico sao hipoteses, nao dados da A652. D69 altera a sequencia da D63: a Fase B pode ter piloto metodologico antes da Fase 8, sem virar resultado climatologico. |
| D70 | **Interior de cada casa por uma zona termica unica permanente, acoplada iterativamente ao CFD externo; envoltoria por resistencias em camadas, conveccao interna, radiacao interna conservativa, infiltracao e ganho solar por janelas** | autor, 2026-11-25 ("implemente e registre esta metodologia"). Implementado em `termica/`; areas totais conferidas contra o artefato `E4/geometria.json`. Propriedades e coeficientes iniciais sao hipoteses sem fonte. Na decisao D70, o acoplamento com `solarLoad`/OpenFOAM ainda nao estava implementado e o caso usava entrada sintetica; D71 implementou posteriormente o piloto externo. |
| D72 | **Migrar o ciclo CFD--zona para o `externalCoupled` nativo do OpenFOAM v2606, mantendo o modelo de zona em Python como programa externo** | decisao do autor, 2026-11-26 ("optei pela opcao 1 `externalCoupled` nativo + Python"). Implementada em 2026-11-26 com arquivos por face e `OpenFOAM.lock`. Testes de duas trocas em 1 e 8 processos passaram; na segunda troca paralela, as cinco temperaturas de zona foram identicas ao caminho manual D71 usando os mesmos campos (diferenca maxima 0,0 K). E verificacao de software em 1 m, nao convergencia nem validacao fisica. |
| D73 | **Dividir o sobrado C em duas zonas termicas acopladas, uma para o terreo e outra para o pavimento superior; A, B e D permanecem com uma zona cada** | decisao do autor, 2026-11-26 ("registre esta possibilidade como decisao"). D73 supera a zona unica de D70 somente para C. Implementada no nucleo permanente, no contrato manual D71 e no `externalCoupled` D72; cada zona tem ar, no radiante e envoltoria proprios. |
| D74 | **Adotar uma configuracao-base provisoria para implementar as duas zonas do sobrado C: corte entre pavimentos em z = 3,0 m; 302,4 m3 por zona; janelas divididas igualmente entre pavimentos e, em cada um, por orientacao proporcionalmente a area bruta de fachada; laje intermediaria de 0,20 m com k = 1,75 W/(m K), conservativa; troca de ar pela escada nula no caso-base; faces externas separadas pela altura do centro da face, com paredes abaixo de z = 3,0 m no terreo e as demais paredes, empenas e telhado no pavimento superior** | decisao do autor, 2026-11-26 ("registre como decisao"). Implementada e verificada em 2026-11-26: balancos por zona e conservacao da laje passaram; oito patches de parede de C foram separados e uma iteracao v2606 passou na malha oficial de 1 m. Divisao das janelas, material equivalente da laje e escada fechada continuam hipoteses sem fonte e exigem sensibilidades antes de resultado fisico. Ver secao D74. |
| D75 | **A casa terrea D nao tem telhado: sua cobertura e uma laje horizontal de 0,20 m diretamente exposta ao ambiente, sem telha, camara de ar ou forro** | pedido do autor, 2026-11-26. A escolha de D entre as casas terreas foi minha para preservar A/B e alterar somente E4. Condutividade 1,75 W/(m K), absortancia 0,60 e emissividade 0,90 sao hipoteses sem fonte reutilizadas do piloto. Implementada e verificada na geometria, malha de 1 m, `solarLoad` e contrato Python. Ver secao D75. |
| D76 | **No piloto termico, usar temperatura do ar externo de 30 C e dobrar a renovacao de ar de cada zona de 0,5 para 1,0 h-1** | pedido do autor, 2026-11-26. Interpretacao registrada: a mudanca vale para a troca de cada zona com o exterior; a troca interzonal pela escada de C permanece zero conforme D74. Implementada nas entradas Python e no campo `T` gerado para o OpenFOAM. Continua sendo hipotese de verificacao, nao dado meteorologico ou de uso. |
| D77 | **Avaliar um piloto quase estacionario em blocos solares de 5 min, com ate 1.000 ciclos no primeiro bloco e criterio de convergencia nos seguintes** | ideia do autor, 2026-11-26 ("Anote esta ideia"). A rota nao foi executada e foi superada como proximo passo metodologico pela D78. O intervalo de 300 s permanece como intervalo de atualizacao do Sol, nao como passo do solver nem como bloco estacionario. |
| D78 | **Implementar um piloto termico transiente com `buoyantPimpleFoam`, `externalCoupled` a cada passo CFD, capacidade termica provisoria no modelo Python e evolucao solar** | pedido do autor, 2026-11-27 ("Implemente e teste"). Implementado com Euler implicito; capacidade areal de paredes/lajes concentrada igualmente nas duas faces, capacidade do ar por zona e irradiancia de janelas virtuais atualizada pelo tempo. Propriedades volumetricas sao hipoteses sem fonte; janelas usam sombra media da fachada, nao sua localizacao especifica. Teste integrado v2606 de 0,2 s/2 passos, 27 patches e 1.092 faces: max Co 0,1531, estado salvo em 0,2 s e residuo maximo de zona 1,04e-7 W; falha provocada no callback tambem encerrou o solver e retornou erro. Verificacao de software, nao resposta termica fisica nem validacao. |
| D79 | **Deixar no pipeline da Fase B a avaliacao da radiacao difusa e de sua influencia na temperatura interna** | pedido do autor, 2026-11-27 ("Deixe isto para o pipeline, anote"). Comparar a aproximacao atual com uma que considere obstrucao do ceu e, se necessario, reflexao difusa entre superficies; medir efeito na temperatura antes de escolher o tratamento para resultados fisicos. Ainda nao executado. |
| D80 | **Propor e visualizar janelas em uma variante isolada da malha E4** | pedido do autor, 2026-11-27 ("Faca 1 e 2 e gere pngs"). Proposta sem fonte: duas janelas de 2 x 1 m por fachada e pavimento, peitoril de 1 m; 40 janelas em 20 patches. As imagens tiveram avaliacao favoravel do autor; ver D82 para a integracao experimental. |
| D81 | **Nas futuras rodadas com `solarLoad`, disponibilizar visualizacao das areas de incidencia solar direta e de sombra em PNG e/ou MP4** | pedido do autor, 2026-11-27. D83 implementa PNG para o piloto serial de janelas, com teste controlado; MP4 e outros modos permanecem pendentes. |
| D82 | **Integrar a proposta visual de janelas ao piloto termico transiente em uma variante E4, sem alterar os casos canonicos** | autor avaliou as imagens positivamente e pediu continuidade em 2026-11-27. O modo opcional gera patches, usa areas medidas e acopla janelas e paredes separadamente; passou teste serial de 0,2 s. Parametros ainda hipoteticos e nenhuma validacao fisica. |
| D83 | **Integrar opcionalmente as janelas aos geradores de geometria e malha e testar a visualizacao de sombras** | pedido do autor, 2026-11-27. Variantes isoladas E1/E4, testes solares sinteticos e quatro PNGs; sem validacao fisica. Ver secao D83. |
| D84 | **Investigar concavidade e testar retomada e convergencia temporal; adiar comparacao da malha de janelas 0,5 m** | pedido do autor, 2026-11-27. Investigacao e testes executados em 1 m; retomada e convergencia CFD ainda nao validadas. Evidencias em `sessoes/log_sessao_2026-11-27_0833.md`. |
| D85 | **Investigar a retomada, interrupcao real e efeito da relaxacao temporal** | pedido do autor, 2026-11-27. Historico de energia cinetica, dpdt e p_rgh foram investigados; tentativa experimental reduz a diferenca inicial, mas nao valida retomada. Naquele teste, SIGTERM encerrou os processos e a retomada foi recusada. Evidencias em `sessoes/log_sessao_2026-11-27_0909.md`. |
| D86 | **Gravar checkpoint conjunto Python--CFD nos tempos de escrita do OpenFOAM e retomar do ultimo completo** | pedido do autor, 2026-11-27. Implementado no piloto serial; teste real retomou apos SIGTERM, mas a trajetoria CFD diverge e nao ha validacao para producao ou tracking de 300 s. Evidencias em `sessoes/log_sessao_2026-11-27_1034.md`. |
| D87 | **Executar o piloto termico transiente de 10 s em paralelo** | pedido do autor, 2026-11-27. Ensaio de oito ranks e callback Python, sem checkpoint conjunto nem retomada paralela; estado e resultados em `sessoes/log_sessao_2026-11-27_1050.md`. |
| D88 | **Experimentar amanhecer em 50 passos CFD com temperaturas iniciais de 20 C** | pedido e escolha expressa do autor, 2026-11-27: 05h--09h em 50 passos de 288 s. A execucao falhou no primeiro passo; videos e graficos solicitados dependem de uma rodada concluida. Evidencia em `sessoes/log_sessao_2026-11-27_1105.md`. |
| D89 | **Testar amanhecer com vento de 0,25 m/s e passo de 0,5 s** | pedido do autor, 2026-11-27. Smoke paralelo com alvo de 10 s falhou durante o passo de 4 s; detalhes em `sessoes/log_sessao_2026-11-27_1120.md`. |
| D90 | **Testar passo adaptativo com maxCo de 0,95** | pedido do autor, 2026-11-27. Com limite de 0,5 s o smoke falhou; com limite de 0,2 s concluiu 10 s com avisos de turbulencia. Acoplamento usa tempo CFD efetivo, sem retomada paralela. Detalhes em `sessoes/log_sessao_2026-11-27_1123.md`. |
| D91 | **Submeter amanhecer paralelo com 50 gravacoes de campos** | pedido do autor, 2026-11-27. Rodada 05h--09h com parametros do smoke D90; primeira tentativa falhou por afinidade MPI, nova tentativa submetida apos smoke na fila `cpu`. Detalhes em `sessoes/log_sessao_2026-11-27_1132.md`. |
| D96 | **Portar o acoplamento termico para C++ em `microclimaQuarteiraoCpp/` (subpasta deste repositorio), em cinco fases: paridade com o Python e medida de tempo; vazao analitica por janelas; por portas entre quadrantes; por escadas entre pavimentos; decisao sobre o impacto no CFD** | pedido do autor, 2026-12-01. Medida que motiva: 99 % do relogio da rodada D93 de 24 h e espera do `externalCoupled`. Ver secao "D96" |
| D60 | **Criterio numerico de estabilidade para a comparacao de inicializacoes: deriva de cada sonda de `|U|` < 0,1 % em 500 iteracoes e residuo inicial de `p` < 1e-4** | sugestao minha, sem fonte; **aceita pelo autor** em 2026-11-24. Aplica-se ao teste da Fase 6, nao declara validacao fisica. Ver secao "D60" |
| D59 | **Inicial do vento (Fase 6): inicializar `U(z)`, `k` e `epsilon(z)` com o perfil de equilibrio da Fase 3 em todas as celulas; manter `p = 0`, `nut = 0` e os contornos de `0.orig`** | pedido do autor, 2026-11-24 ("Implemente 2", perfil atmosferico em todo o dominio). `execucao/preparar_rodada.sh` aplica `setExprFields` antes da decomposicao; `CONDICOES` explicito pula a inicializacao. O perfil e a hipotese D56; formulas usuais em `fisica/perfil_vento.py`, nao conferidas contra o artigo. Validacao de uso e comparacao A/B aceitas para a Fase 6 em D61. Ver secao "D59" |
| D58 | **Contornos (Fase 5): entrada `sul` com perfil atmosferico (`atmBoundaryLayerInletVelocity/K/Epsilon`), saida `norte` `inletOutlet` com `p` fixo, topo com `fixedShearStress`, `oeste` e `leste` `symmetry` (tipo trocado no `Allmesh`), solo `atmNutkWallFunction` com `z0` = 0,01 m, e rua, calcada, garagem, paredes e telhados LISOS (`nutkWallFunction`)** | autor, 2026-11-24: aceitou a faixa de +-5 % de D32 e mandou tratar a rugosidade das superficies urbanas como lisa agora e medir a sensibilidade (z0 = 0,001 e 0,05 m na rua) na Fase 7. **Tipos de contorno lidos no tutorial `atmDownstreamDevelopment`; rugosidade lisa das superficies urbanas e o resto dos valores sao hipotese minha, sem fonte.** Fonte unica em `contorno/gera_contorno.py`. Ver secao "D58" |
| D57 | **Modelo do vento (Fase 4): `simpleFoam` estacionario (SIMPLEC), `kEpsilon` com `sigmaEps` = 1,111 calculado de `kappa`, esquemas e solvers do tutorial `atmDownstreamDevelopment` com 3 mudancas minhas, 2000 iteracoes, convergencia pela deriva das sondas, nao por `residualControl`** | **receita do tutorial lida; mudancas e numeros de iteracao meus, sem fonte.** Fonte unica em `modelo/`. Teste de fumaca no E0a e no E4 com condicoes de contorno descartaveis. Ver secao "D57" |
| D56 | **Parametros fisicos do vento (Fase 3), todos HIPOTESE do autor para nao parar: vento do sul (180 graus, +y), `Uref` = 3 m/s a `Zref` = 10 m, `d` = 0; ar com `nu` = 1,5e-5 m2/s e `rho` = 1,2 kg/m3; `kappa` = 0,40 e `Cmu` = 0,09 do tutorial; `z0` = 0,01 m segue D31** | autor, 2026-11-23 ("partir de uma velocidade e uma direcao de referencia adotadas por hipotese, marcadas como tal"); os numeros sao **meus, sem fonte**, exceto `kappa`, `Cmu`, `nu` e a forma de `z0`, lidos no tutorial `atmDownstreamDevelopment`. Em `fisica/parametros_fisicos.json`. Ver secao "D56" |
| D33 | **Solo com espessura na Fase B: parametro `espessura_solo_m`, padrao 1,0 m; na Fase A o solo e parede sem espessura** | autor delegou, 2026-11-23. Fonte parcial: tutorial `externalSolarLoad` usa regiao `floor` de 1 m (lido). Estimativa de 0,12 m de penetracao diaria usa difusividade **assumida** de 5e-7 m2/s, sem fonte |
| D42 | **Rua e calcadas so no trecho do quarteirao (24 m), com grama em volta** | autor delegou, 2026-11-23; minha sugestao, sem fonte. Alternativa nao adotada: rua atravessando o dominio |
| D43 | **Eixos: x leste, y norte, z cima; origem no centro do quarteirao, ao nivel do solo. Direcao do vento muda no contorno, nao girando a geometria** | autor delegou, 2026-11-23 |
| D44 | **Caso em `familias/quarteirao/cenarios/<E>/`, sem criar ainda `projeto.json` e schemas do padrao** | autor delegou, 2026-11-23; segue a arvore da secao 6 de `ORGANIZACAO_PROJETOS.md` so no que precisa |
| D45 | **Dominio de contexto 104 x 232 x 56 m (vento de sul para norte, +y) e caixa `blockMesh` de 8 m so para visualizar** | derivado de D20 (COST 732 e AIJ, de memoria, **a verificar**) e de `PLANO.md`, secao 7; nao e a malha do estudo |
| D31 | **Terreno a montante: campo com vegetacao baixa (rugoso); `z0 = 0,01 m` provisorio** | tipo: decisao do autor; valor: fonte parcial, ver secao D31 |
| D10 a D13 | **Geometria tipica de `PLANO.md`, secao 3, adotada como hipotese de trabalho** (rua 7,0 m, calcada 2,5 m, lote 12 x 30 m, recuos, casa 9 x 12 m, parede de 14 cm) | decisao do autor, 2026-11-23: "usar a sua sugestao". **Valores meus, sem fonte**; fontes a buscar em `FONTES_A_BUSCAR.md`, secoes 3 e 4 |
| D15 | **Disposicao: rua leste-oeste; A (terrea) e C (sobrado) ao norte, B e D (terreas) ao sul** | mesma decisao; **hipotese de trabalho, sem fonte**; a orientacao em relacao ao mar e aos ventos de Copacabana nao foi estudada |

## D40 e D41 — metricas e etapas

**D40.** A previsao da temperatura interna vem primeiro, e o conforto a 1,5 m
considera vento e temperatura. Duas observacoes minhas, **sem fonte**:

- Temperatura interna so existe a partir de E1 (so ha interior com casa). Em
  E0a e E0b so ha conforto a 1,5 m.
- A temperatura do ar sozinha nao descreve conforto ao ar livre: a radiacao
  (temperatura radiante media) e a umidade pesam muito, especialmente ao sol.
  Indices como UTCI e PET as incluem. Se o autor quiser so vento e temperatura
  do ar, o estudo fica mais simples, mas nao e "conforto termico" no sentido
  desses indices. Fontes a buscar: `FONTES_A_BUSCAR.md`, secao 6.

**D41.** Cada etapa acrescenta uma coisa a anterior: vegetacao (E0a), rua e
calcadas (E0b), casa A (E1), casa B (E2), casa C sobrado (E3), casa D (E4). A
mudanca de uma etapa para a seguinte isola o efeito do que foi acrescentado.
Consequencias (raciocinio meu, sem fonte):

- E0a e a **base de verificacao**: sem obstaculos, mede-se o decaimento do perfil
  em dominio vazio (D32) e testa-se o balanco termico do solo e a radiacao sem
  a complicacao de edificios.
- E0b muda a rugosidade e as propriedades termicas do chao (asfalto e concreto
  no lugar de grama): e a primeira diferenca termica, ainda sem edificio.
- O dominio e a malha de fundo sao os mesmos em todas as etapas.
- O portao da Fase 7 passa a usar E0a como base.



O autor tinha descrito uma "pequena cidade" e escolheu o Rio de Janeiro como
localidade de referencia. Interpretacao adotada: Rio fornece **latitude, sol e
clima**; o quarteirao continua **hipotetico**, sem endereco. Isso so se confirma
com o autor.

Estacoes automaticas do INMET no municipio, lidas do catalogo oficial
(`https://apitempo.inmet.gov.br/estacoes/T`), todas `Operante`:

| Codigo | Nome | Latitude | Longitude | Altitude (m) | Inicio de operacao | Referencia |
|---|---|---|---|---|---|---|
| A652 | Rio de Janeiro - Forte de Copacabana | -22,98833 | -43,19056 | 25,59 | 2007-05-17 | verificada |
| A636 | Rio de Janeiro - Jacarepagua | -22,94000 | -43,40278 | 20 | 2017-08-09 | verificada |
| A621 | Rio de Janeiro - Vila Militar | -22,86139 | -43,41139 | 30,43 | 2007-04-12 | verificada |
| A602 | Rio de Janeiro - Marambaia | -23,05028 | -43,59556 | 12 | 2002-11-07 | verificada |

Consequencias que ja valem:

- Latitude de referencia de cerca de **-22,9 graus** (hemisferio sul). Entre as
  quatro estacoes ela varia de -22,86 a -23,05, o que e desprezivel para a
  trajetoria solar. Referencia: coordenadas da tabela acima; verificada.
- Hemisferio sul: as fachadas voltadas para **norte** recebem o sol de inverno
  quase o dia todo; no verao o sol passa ao sul do zenite pela manha e a tarde.
  Referencia: geometria solar geral; a verificar contra o `solarLoad`.

**D07 — bairro: Copacabana; estacao de referencia A652 (Forte de Copacabana).**
Decisao do autor, 2026-11-23 (resposta "copacabana" a pergunta sobre o tipo de
bairro). A estacao A652 esta no catalogo do INMET (tabela acima, verificada).

Ressalvas, todas **ainda sem fonte** (conhecimento geral, nao conferido):

- O Forte fica na ponta da orla, entre mar e morro. O vento ali provavelmente
  descreve o escoamento **exposto**, nao o dentro de uma rua. Serve como
  condicao de referencia acima das construcoes; a conversao para o nivel da
  rua e o que o modelo de camada limite deve fazer. A verificar.
- Copacabana e um bairro **denso e verticalizado**. O estudo descreve um
  quarteirao com casas terreas e um sobrado. Isso nao e a tipologia dominante
  do bairro: o quarteirao continua **hipotetico** e o entorno precisa ser
  decidido (D30, aberto).
- A orientacao das ruas e a direcao do mar em relacao ao quarteirao nao foram
  definidas nem lidas de mapa. Aberto.

**Aberto.** Dados horarios de A652 nao obtidos (ver abaixo).

**Dados horarios: nao obtidos.** O portal de dados historicos do INMET
(`https://portal.inmet.gov.br/dadoshistoricos`) lista arquivos anuais em `.zip`
(a pagina mostrava o de 2026, "ate 31/10/2026"). O shell do cluster nao tem acesso
externo e o endpoint horario da API devolveu resposta vazia na unica tentativa
(estacao A621, 2025-01-15), causa nao investigada. Os dados terao de ser
baixados fora do cluster e copiados, ou obtidos por outro caminho.

## D33 e D42 a D45 — geometria de E0a e E0b

Gerada por `geometria/gera_geometria.py` a partir de `geometria/parametros.json`,
onde cada valor traz o id da decisao e a fonte (ou a falta dela).

- **Solo (D33).** Nao entra nos STL: os STL sao so a superficie de cima, uma por
  material (`terreno_grama`, `rua_asfalto`, `calcada`). O bloco solido nasce na
  Fase 2. O material da calcada nao esta decidido (D14); o nome e `calcada`.
- **Cobertura conforme.** O solo e coberto por uma grade retilinea que contem
  todas as quebras de material; as superficies se encaixam sem sobreposicao nem
  vao. Medido: soma das areas igual a do dominio (24.128 m2) nos dois cenarios.
- **E0b:** rua 24 x 7 m (168 m2), calcadas 2 x 24 x 2,5 m (120 m2), grama
  23.840 m2. Dimensoes de D10 e D11, sem fonte.
- **Validacao v2606:** `blockMesh` e `checkMesh` OK (2639 celulas, 13x29x7,
  caixa x -52..52, y -76..156, z 0..56); `surfaceCheck` sem triangulos ilegais.
  "Superficie nao fechada" e esperado: e uma folha, nao um solido.

## D46 e D47 — casas A a D (E1 a E4)

Geradas por `geometria/gera_geometria.py` a partir de `geometria/parametros.json`
(blocos `parametros` e `casas`). Tudo abaixo e **hipotese sem fonte**.

- **Posicao.** Lotes de 12 m ao longo da rua. A: x -12..0, y 6..36 (norte);
  B: x -12..0, y -36..-6; C: x 0..12 (norte); D: x 0..12 (sul). Casa em
  x lote+1..lote+10; y 11..23 (norte) ou -23..-11 (sul). Garagem em
  x lote+1..lote+4, entre a calcada e a fachada (15 m2). (Ate D55 era lote+1,5..
  lote+10,5 e garagem lote+1,5..lote+4,5.)
- **Superficies por casa (STL separados, normais para fora do volume):**
  `casa_<X>_paredes`, a cobertura, `casa_<X>_piso` (fecha o volume, normal -z) e
  `garagem_<X>`. A cobertura e `casa_<X>_telhado` em A/B/C e
  `casa_D_laje_cobertura` em D (D75). O solo exclui a pegada da casa e a
  garagem; `terreno_grama` e o resto.
- **Medido dos STL** (confere com o calculo analitico, tolerancia 1e-4):

  | | terreas A/B | terrea D (D75) | sobrado C |
  |---|---|---|---|
  | pegada | 108 m2 | 108 m2 | 108 m2 |
  | paredes | 138,15 m2, com frontoes | 126,00 m2, sem frontoes | 264,15 m2, com frontoes |
  | cobertura | telhado 112,76 m2 | laje exposta 108,00 m2 | telhado 112,76 m2 |
  | beiral / cumeeira | 3,00 / 4,35 m | laje em 3,00 m | 6,00 / 7,35 m |
  | volume geometrico fechado | 396,9 m3 | 324,0 m3 | 720,9 m3 |

- **Conferencias gravadas em `geometria.json`:** area por material; solo +
  pisos = area do dominio (24.128 m2) nos seis cenarios; volume por soma de
  tetraedros assinados, positivo (normais para fora).
- **Validacao v2606:** `surfaceCheck` das casas A e C (paredes + telhado + piso
  concatenados): sem triangulos ilegais, **superficie fechada**, 1 zona de normal
  consistente. `blockMesh` e `checkMesh` de E4 OK (2639 celulas).
- **Nao ha janelas, portas nem beiral saliente.** Abertura e inercia termica
  (paredes de 14 cm, D13) entram na Fase 2 em diante; o STL e so a casca externa.
- **Vistas:** `geometria/figuras/casa_<X>_iso`, `E1..E4_dominio_iso` e
  `E1..E4_quarteirao_iso`. As casas do lado sul (B, D) usam camera espelhada
  (azimute 122) para a garagem nao ficar escondida; o padrao e azimute -58.

## D48 — figuras de geometria no ParaView

O autor pediu as vistas das casas e dos dominios obtidas no ParaView, no lugar
das de matplotlib, "mesma distancia, angulos e zooms". Feito por
`geometria/gera_vistas_paraview.sh` (chama `gera_vistas_paraview.py`).

- **Mantido:** os mesmos 16 quadros (`E0a..E4` x dominio|quarteirao e `casa_A..D`),
  nomes de arquivo, janelas de recorte (quarteirao com folga 8 m e z 0..12; casas
  com a janela de `vista_casa`, z 0..8), elevacao 24 e azimute -58 (122 em B e D),
  cores por material, legenda com areas medidas dos STL, rotulos vermelhos,
  tracado do quarteirao (tracejado vermelho) e dos lotes (pontilhado preto), seta
  do vento, eixos em metros.
- **Diferente, inevitavel:** iluminacao por kit de luzes do ParaView (nao a luz
  fixa do matplotlib); perspectiva de 30 graus com a distancia calculada para o
  recorte caber no quadro (o `ax.dist` do matplotlib nao tem equivalente), logo o
  "zoom" e o enquadramento coincidem, nao a distancia numerica; eixos pelo
  `DataAxesGrid` (piso e paredes do fundo); garagem elevada 3 cm so na imagem
  para nao brigar com o solo em z = 0.
- **Ambiente:** ParaView 6 em `/nethome/dados/chave/br79/OpenFOAM/paraview6/bin`
  com `--opengl-window-backend=OSMesa` (CPU) e sem `DISPLAY`. O ParaView 5.13.3 do
  modulo usa EGL e segfalta neste no (falta `swrast_dri.so`).
- **PDF:** o `ExportView` do ParaView gerava 4 MB por figura; o PDF agora e a
  mesma imagem embrulhada por `convert` (~90 KB). Nao e vetorial.
- `gera_vistas.py` (matplotlib) fica como legado e grava em
  `geometria/figuras_matplotlib/`.

## D49 a D53 — malha grosseira dos seis cenarios (Fase 2)

Gerada por `malha/gera_malha.py` (dicionarios) e `malha/submete_malha.sh`
(SLURM, 1 tarefa, ~1 min por cenario), conferida por `malha/confere_malha.py`
(grava `malha.json`). Vistas: `malha/gera_vistas_malha_paraview.sh`, em
`malha/figuras/`.

- **Malha (D49).** Fundo `blockMesh` de 8 m: 13 x 29 x 7 celulas, x -52..52,
  y -76..156, z 0..56 (D45). `snappyHexMesh` refina em nivel 3 (1 m) as paredes e
  telhados das casas e, por caixas fixas, nivel 3 (margem 10 m, z -1..16), nivel 2
  (25 m, z ate 30) e nivel 1 (40 m, z ate 44). `nCellsBetweenLevels 3`,
  `implicitFeatureSnap`, sem `surfaceFeatureExtract`. Qualidade por
  `caseDicts/mesh/generation/meshQualityDict.cfg`. Os 6 cenarios tem o mesmo
  `blockMeshDict` (um MD5 so).
- **Controle entre cenarios (medido).** Pontos fora da caixa de nivel 3, em grade
  de 0,5 m, identicos aos do E0a: 0 diferencas nos 6 cenarios. Em coordenada
  exata ha deslocamento de ate 6 cm do snap a mais de 12 m da caixa; por isso a
  comparacao e em grade.
- **Volume (medido).** Volume da malha = dominio menos o volume das casas, com
  variacao de 0,000 % nos 6.
- **D51.** Pisos e garagens nao sao superficie de refino porque coincidem com o
  fundo; o ar interno sai da malha pelo `locationInMesh` (-41,3; -63,7; 29,1).
  Sem camadas de parede: `y+` e funcoes de parede ficam para depois do modelo.
- **D52.** `topoSet`: `patchToFace` em `terreno_grama`, depois `boxToFace` com
  z +-0,1 m por retangulo e `faceToFace` para juntar as duas calcadas;
  `createPatch constructFrom set`. `setToFace` nao existe no v2606. Folga de
  `1e-3` na fronteira calcada/rua para o empate cair na rua.
- **Limitacao medida: areas dos patches de solo** (celula de 1 m contra limites
  de 3,5 m): rua 192,0 m2 (E0b) e 187,7 m2 (E4) contra 168 (+14 % e +11,7 %);
  calcada 96,0 e 95,3 m2 contra 120 (-20 %); garagens +2,9, +9,8, -2,9 e +25 %
  (A a D). Paredes -0,56 a -0,70 %, telhados -0,22 %. Naquele momento o refino
  a 0,5 m nao havia sido feito; D68 registra a execucao posterior em E0a/E4 e
  sua adocao provisoria.
- **D53.** (Medido ANTES de D55; hoje nao ha reentrantes, ver D55.)
  `checkMesh -allGeometry -allTopology`: uma falha por cenario,
  `Concave cells`: 3.733 (E0a), 3.314 (E1), 3.149 (E4). No E4, nao ortogonalidade
  maxima 28,7 e skewness maxima 2,42. `Face pyramids OK`. Ha ainda um **aviso** (nao
  conta como falha) de 88 faces com angulo concavo entre arestas, maximo 25,1
  graus, no E4. Classificacao das marcadas no E4: 2.881 com cos > 0, das quais so
  136 acima de 1e-3 e 96 acima de 0,05; essas 96 sao celulas de nivel 3 no
  encontro parede-telhado das casas externas. Reproduzir:
  `checkMesh -allGeometry -allTopology -writeSets vtk` e
  `python3 malha/analisa_concave.py familias/quarteirao/cenarios/<E>`.
- **Nao feito:** a malha de teste de 2 m (PLANO secao 7) nao foi gerada.

### D54 — refino de aresta contra as 96 celulas reentrantes do E4

Causa medida: a parede em x = +-10,5 m e o beiral em z = 3,1 m ficam fora da grade
de 1 m; o *snap* puxa os vertices para os dois planos e a celula (x 10 a 11,
z 3 a 4) abraca a quina convexa. `maxConcave` e `nSmoothScale` nao atuam: controlam
o angulo entre arestas de uma face, nao o teste de celula concava (nao ha controle
de concavidade de celula no `snappyHexMesh`). Testado `features` explicito
(`surfaceFeatureExtract`, `includedAngle 150`) so no E4:

| Variante | Celulas | Nao ortog. max | Skewness max | Faces com angulo concavo (aviso) | `Concave cells` | cos > 0,01 | cos > 0,05 |
|---|---|---|---|---|---|---|---|
| v0 implicito (= E4 atual) | 97.837 | 28,7 | 2,42 | 88, max 25,1 graus | 3.149 | 96 | 96 |
| v1 explicito, nivel 3 | 97.837 | 26,6 | 2,23 | **26, max 79,5 graus** | 3.092 | **20** | 20 |
| v2 explicito, nivel 4 | 112.452 | 41,5 | **0,55** | 13, max 24,2 graus | 4.348 | 556 | 61 |

- v1 reduz as reentrantes de 96 para 20 (cos max 0,207 em z = 6,5 m, x = 10,5 e 1,4:
  outra regiao, nao a de z ~ 3,4 m), mas leva o angulo concavo de face a 79,5 graus,
  colado ao `maxConcave 80`. Nao verificado onde estao essas 26 faces.
- v2 alinha x = 10,5 m a grade (0,5 m), melhora a skewness, mas cria 556 reentrantes
  fracas, sobe a nao ortogonalidade a 41,5 e custa +15 % de celulas.
- Nenhum cenario oficial foi alterado; `parametros_malha.json` segue `implicito`.
- Opcoes abertas: aceitar as 96 e medir numa rodada curta de solver (Fase 4); v1 mais
  inspecao das 26 faces; alinhar a geometria a grade (muda D46/D47, decisao do autor).
  **A ultima foi a escolhida: ver D55.** As 3 variantes ficam em `workspace/arestas/`
  so como registro; as medidas acima valem para a geometria anterior a D55.

### D55 — geometria alinhada a grade (supera D53 e D54 para o E4)

O autor escolheu alinhar a geometria. As paredes laterais estavam em x = -10,5,
-1,5, 1,5 e 10,5 m e o beiral em z = 3,1 m (sobrado 6,2 m), todos fora da grade de
1 m (x = -52 + k, y = -76 + k, z = k). Alterados so dois parametros de
`geometria/parametros.json`, os de menor impacto; **valores meus, sem fonte**:

| Parametro | Antes | Agora | Efeito |
|---|---|---|---|
| `recuo_lateral_m` | 1,5 | 1,0 | casa de 9 m encostada a oeste: 1,0 m a oeste e 2,0 m a leste do lote; paredes em x = -11, -2, 1, 10; garagem 3 m em x lote+1..lote+4 |
| `espessura_laje_m` | 0,3 | 0,2 | beiral 3,0 m (sobrado 6,0 m); cumeeira 4,35 m (sobrado 7,35 m) |

Inalterados: casa 9 x 12 m, pe-direito 2,8 m (volume interno), 3 m entre casas
vizinhas, recuo frontal 5 m, telhado 30 %. Fora da grade restam so a cumeeira
(x = lote + 5,5, z = 4,35 m) e o telhado inclinado. Perdeu-se a simetria lateral do
lote (1,0 m de um lado, 2,0 m do outro); nao afeta o vento de sul, mas e escolha a
saber ao ler os resultados. Area de parede, telhado e volume por casa estao na
tabela de D46 e D47 (atualizada).

Medido (teste em clone, `workspace/alinha/P1/`, depois nos 6 cenarios oficiais,
padrao `implicito` de D54):

| Cenario | Celulas | `Concave cells` | cos > 0,01 | de nivel 3 | Nao ortog. max | Skewness max |
|---|---|---|---|---|---|---|
| E0a, E0b | 99.925 | 3.733 | 0 | 0 | 25,2 | 0,33 |
| E1 | 99.541 | 3.570 | 0 | 0 | 25,8 | 0,51 |
| E2 | 99.157 | 3.572 | 0 | 0 | 25,8 | 0,51 |
| E3 | 98.449 | 3.556 | 0 | 0 | 25,9 | 0,72 |
| E4 | 98.065 | 3.621 | 0 | 0 | 25,9 | 0,72 |

- Todas as celulas marcadas sao de transicao de nivel (coplanares, cos < 0,01), as
  mesmas que ja havia no E0a sem casas: benignas, nao ha mais as 96 reentrantes.
  `checkMesh` ainda acusa `***Concave cells` (falha do teste, que conta coplanar);
  o nome da falha nao mudou, o conteudo sim.
- Aviso novo, nao e falha: `*Edges too small`, 2 pontos a 0,00014 m, na cumeeira
  (x = -6,5, y = 15, z = 4,35 no E4). Efeito nao avaliado.
- Sumiu o aviso de faces com angulo concavo (88, max 25,1 graus antes).
- `confere_malha.py`: volume = esperado, area dos patches = STL, 6 patches ok,
  pontos longe das casas iguais aos do E0a.
- Vistas do ParaView refeitas (geometria 16 e malha 18 figuras).
- Efeito sobre a solucao continua nao avaliado: nenhum solver foi rodado.

Celulas e volume da malha dos seis cenarios (atuais, apos D55; antes de D55 o E4
tinha 97.837 celulas, de D49 a D54):

| Cenario | Celulas | Volume da malha (m3) |
|---|---|---|
| E0a | 99.925 | 1.351.168,0 |
| E0b | 99.925 | 1.351.168,0 |
| E1 | 99.541 | 1.350.771,1 |
| E2 | 99.157 | 1.350.374,2 |
| E3 | 98.449 | 1.349.653,3 |
| E4 | 98.065 | 1.349.256,4 |

A estimativa de mao de D25 era cerca de 98 mil; o E4 deu 98.065. D25 passa de
"nao medida" para "medida".

## D63 — dispensa da validacao externa da Fase 7

Em 2026-11-24, o autor decidiu pular a comparacao de validacao externa com
`atmDownstreamDevelopment` e com o cubo de 6 m de Hoxey, Richards e Short
(D62), mantendo esses casos apenas para possivel avaliacao futura. A
reproducao da base E0a e as sensibilidades da Fase 7 continuam no escopo:

- rugosidade da rua: `z0 = 0,001 m` e `0,05 m`, contra a condicao-base lisa;
- modelo `kOmegaSST` no E4;
- contorno lateral `symmetry` versus `slip`.

O autor tambem dispensou o portao de validacao externa para a Fase B: D63
permitia avancar depois da Fase 8; D69 autorizou posteriormente um piloto
metodologico antes da campanha. A verificacao dos modelos de radiacao continua
obrigatoria. Isso e uma decisao de escopo, nao evidencia de que o modelo
foi validado. Os resultados de vento permanecem condicionais as hipoteses
D56-D58; nao devem ser descritos como validados contra experimento.
A Fase 8 continua exigindo estimativa de numero de rodadas e custo antes de
qualquer submissao. Nenhuma rodada foi autorizada ou submetida nesta decisao.

## D64 — matriz e execucao das sensibilidades da Fase 7

A matriz concretiza o escopo D63; as quatro sensibilidades foram submetidas e
executadas em 2026-11-24. A comparacao e de um fator por vez, sempre no E4.
Os resultados de perfil da Fase 6 serviram de controle sem nova simulacao, apos
a conferencia de identidade de malha, modelo, contornos, campos iniciais e
configuracao numerica:

| Papel | Caso/alteracao | Tratamento executado |
|---|---|---|
| Base E0a | `workspace/teste_fase6_comparacao/E0a_perfil` | Reutilizada; sondas e D32 conferidos |
| Referencia E4 | `workspace/teste_fase6_comparacao/E4_perfil` | Reutilizada como controle das quatro variacoes |
| Rugosidade baixa | E4, apenas `rua_asfalto` com `z0 = 0,001 m` | `atmNutkWallFunction` e rugosidade especifica na rua; outros patches iguais |
| Rugosidade alta | E4, apenas `rua_asfalto` com `z0 = 0,05 m` | Mesmo tratamento da variante anterior |
| Turbulencia | E4, apenas `kOmegaSST` | `omega` inicial e por patch, switch do modelo, `fvSchemes`/`fvSolution` e sondagem de `omega` |
| Laterais | E4, apenas `slip` em lugar de `symmetry` | Tipo dos patches da malha e condicoes compativeis para todos os campos; mesma geometria e topologia |

Todas as quatro novas rodadas: `endTime = 2000`, escrita a cada 500
iteracoes, 8 tarefas, mesma inicializacao por perfil e sem video. A matriz
preserva o baseline liso, `kEpsilon` e laterais `symmetry`; muda somente o
fator indicado em cada linha.

**Metricas comparadas.** No E0a, as seis sondas deram razoes de velocidade
centro/montante de 1,0042 a 1,5 m e 1,0017 a 10,5 m, dentro da faixa de +-5 %
aceita para D32. No E4, `|U|`, `k` e `p` foram comparados nas seis sondas contra
o E4 de referencia; para as variantes de rugosidade, `y+` foi calculado por
patch. O baseline nao sonda `omega`; a variante SST inclui esse campo, sem
controle correspondente para comparacao. As sondas de `p` sao pontuais e nao
medem pressao integrada nas fachadas.

Foram registrados residuos finais, avisos de `bounding` e deriva das sondas.
D60 e um criterio aceito para a comparacao de inicializacoes da Fase 6, nao um
criterio de convergencia automaticamente aprovado para estas sensibilidades.
O limite de 2000 iteracoes foi atingido; um criterio adicional de
aceitacao/convergencia ainda precisa ser decidido. Nao atribuir validade fisica
a uma diferenca pequena.

**Custo estimado.** `sacct` dos controles da Fase 6 mediu no E0a cerca de
89-91 s de solver mais 9 s de reconstrucao; no E4, 110-112 s mais 9 s. Quatro
variantes E4 teriam, por extrapolacao, cerca de 8 min de parede em sequencia.
Reservar 3 min por variante (margem de aproximadamente 50%) resulta em cerca de
12 min de execucao sequencial e 1,5-1,6 horas-nucleo para os quatro jobs de 8
tarefas. E estimativa de computacao, sem tempo de fila nem preparacao; `kOmegaSST`
pode ultrapassar essa margem. O limite atual de uma hora por job e suficiente
para esse envelope. Reutilizar os controles evita duas novas rodadas; se a
conferencia falhar, acrescentar o custo de refazer a base correspondente.

A submissao foi feita por `execucao/submete_rodada.sh`, sem `sbatch` direto e
sem videos. Os quatro casos foram montados por `execucao/preparar_fase7.py` em
`workspace/teste_fase7/`, reutilizando os campos iniciais do E4 de perfil da
Fase 6. Para `omega`, o campo inicial e uniforme no valor de equilibrio
calculado em `Zref`; a entrada e as paredes usam as condicoes ABL/SST do
tutorial.

| Variante | Simulacao | Reconstrucao | y+ |
|---|---:|---:|---:|
| `E4_rua_z0p001` | 7709289 | 7709290 | 7709291 |
| `E4_rua_z0p05` | 7709292 | 7709293 | 7709294 |
| `E4_kOmegaSST` | 7709295 | 7709296 | n/a |
| `E4_lateral_slip` | 7709297 | 7709298 | n/a |

As quatro simulacoes iniciaram em paralelo, com 8 tarefas cada; as
reconstrucoes e os dois jobs de y+ ficaram dependentes de `afterok`. Em
2026-11-24, todos os dez jobs terminaram `COMPLETED`, `ExitCode 0`; os logs dos
quatro solvers e dos dois calculos de `y+` terminam em `End`. A comparacao final
das seis sondas `U`, `k` e `p` contra E4_perfil e:

| Variante | max. delta relativo de `|U|` (sonda) | max. delta relativo de `k` (sonda) | max. `|delta p|` (sonda; m2/s2) |
|---|---:|---:|---:|
| `z0 = 0,001 m` | 1,56 % (`rua_oeste_1p5`) | 1,05 % (`rua_centro_1p5`) | 0,00161 (`centro_10p5`) |
| `z0 = 0,05 m` | 5,36 % (`rua_oeste_1p5`) | 6,45 % (`rua_centro_1p5`) | 0,00806 (`rua_centro_1p5`) |
| `kOmegaSST` | 350,16 % (`rua_centro_1p5`) | 70,27 % (`rua_leste_1p5`) | 0,41490 (`rua_oeste_1p5`) |
| Laterais `slip` | 0,014 % (`rua_leste_1p5`) | 0,013 % (`rua_centro_1p5`) | 0,000028 (`montante_1p5`) |

`p` tem dimensoes de pressao cinematica `[0 2 -2 0 0 0 0]`; por isso a tabela
usa diferenca absoluta, evitando percentuais enganosos perto de zero. Para
`z0=0,05 m`, `|U|` em `rua_oeste_1p5` cai de 0,2887 para 0,2732 m/s, enquanto
`k` em `rua_centro_1p5` cai 6,45 %. O campo `p` varia no maximo 0,00806 m2/s2.
O efeito e localizado nas sondas urbanas; a entrada e `centro_10p5` pouco mudam.
`z0=0,001 m` altera pouco as sondas. `slip` e praticamente indistinguivel de
`symmetry` nas seis sondas.

O caso E0a reutilizado preserva D32: razoes centro/montante de 1,0042 a 1,5 m
e 1,0017 a 10,5 m, ambas dentro da faixa aceita de 0,95 a 1,05. Nas variantes
de rugosidade, a media de `y+` em `rua_asfalto` sobe de 5329 (`z0=0,001`) para
5848 (`z0=0,05`), +9,75 %; as medias dos outros patches mudam no maximo 3,22 %.
As medias em todos os patches ficam entre 3182 e 9678, caracterizando a malha
grosseira, nao uma resolucao de parede.

As variantes `kEpsilon` mantem deriva de `|U|` menor ou igual a 0,03 % nas
sondas na ultima janela de 500 iteracoes. A rodada SST nao estabilizou: na
mesma janela, `rua_centro_1p5` deriva +61,24 %, `rua_oeste_1p5` -31,49 % e
`rua_leste_1p5` -23,08 %. O residuo inicial final de `p` e 1,6e-4, e o log
registra dois eventos `bounding omega` no inicio. Os valores SST nao devem ser
interpretados como uma sensibilidade estacionaria conclusiva.

**Conclusao da Fase 7:** no E4 e nas sondas avaliadas, a rugosidade baixa tem
efeito pequeno, a rugosidade alta altera localmente o escoamento junto a rua e
`slip` nao produz diferenca mensuravel frente a `symmetry`. A sensibilidade
`kOmegaSST` permanece inconclusiva por deriva e eventos de `bounding omega`.
Logo, a fase ainda nao esta fechada: falta decidir se corrigir/repetir ou
excluir SST e definir um criterio de convergencia proprio. D60 nao foi aplicado
como criterio da Fase 7. A dispensa da validacao externa permanece; nada disso
constitui validacao fisica. A matriz mede `p` apenas nas sondas, nao pressao
integrada nas fachadas.

As quatro rodadas pararam no limite fixo de 2000 iteracoes; nenhum solver
declarou `solution converged`. As variantes `kEpsilon` ficaram estaveis nas
sondas, mas a Fase 7 ainda nao tem um criterio de convergencia formal.

## D65 — vistas finais sem video

O autor dispensou os videos e pediu ao menos uma vista na mesma posicao para as
quatro variantes da D64 e para futuras rodadas. A implementacao original
agendava `view_rodada.slurm` com `afterok`. D67 substituiu esse minimo pelo
conjunto de quatro vistas em `view_padrao_rodada.slurm`; `--video` continua
disponivel como opcao explicita.

A imagem usa `setup_video_U_z1p5.py`: magnitude de `U` no plano z = 1,5 m,
camera `posZ` com `posY` para cima e escala manual de 0 a 4 m/s. E capturado o
ultimo tempo reconstruido, com nome
`<rodada>/view/view_U_z1p5_final.png`. A largura de 1200 px (altura 1600 px)
mantem essa vista e evita o corte dos rotulos no quadro de video 720 x 1600.

As quatro imagens D64 foram submetidas em 2026-11-24 pelos jobs 7709311-7709314,
todos concluidos com `ExitCode 0`; uma imagem por caso foi conferida. O primeiro
teste em 720 px revelou corte do timestamp/barra; o enquadramento foi corrigido
para 1200 px antes de renderizar as quatro imagens finais.

## D66 — fechamento operacional da Fase 7

O autor aprovou em 2026-11-25 o fechamento operacional com `kEpsilon` e a
exclusao de `kOmegaSST` da campanha como inconclusivo. A campanha usara RANS
estacionario; o transiente `kEpsilon` de 300 s permanece uma analise
complementar. A mudanca localizada de 44 entre 98.065 celulas no E4 de 1 m e
registrada como limitacao numerica aceita para fechar esta escolha de modelo,
nao como convergencia perfeita nem validacao fisica.

Base factual da decisao: no E4 de 4000 iteracoes, `kEpsilon` teve deriva maxima
de 0,0206 % em `U` nas sondas e L2 de 0,0488 % no campo `U` entre 3500 e 4000,
contra derivas de dezenas por cento nas variantes SST. A independencia de
malha posterior nao muda a escolha do modelo: em 0,5 m, o `kEpsilon` teve L2
de 0,000220 % em `U`, sem celulas acima de delta U = 0,01 m/s. A adequacao da
resolucao para a campanha continua uma decisao separada.

## D67 — conjunto padrao de views estacionarias

O autor promoveu em 2026-11-25 as vistas completas e ampliadas usadas na malha
de 0,5 m a padrao do projeto. Depois da reconstrucao, cada rodada estacionaria
passa a gerar quatro PNGs finais em `<rodada>/view/`:

- `view_U_z1p5_final.png`: contexto completo de `|U|` em z = 1,5 m;
- `view_U_z4p5_final.png`: contexto completo de `|U|` em z = 4,5 m;
- `view_U_z1p5_lic_esteiras_final.png`: LIC ampliado nas casas e esteiras;
- `view_U_z4p5_lic_esteiras_final.png`: LIC ampliado nas casas e esteiras.

O wrapper `view_padrao_rodada.slurm` gera o conjunto sequencialmente, em
1200 x 1600, usando o ultimo instante reconstruido. `submete_rodada.sh` o agenda
por padrao depois da reconstrucao e `--so-view` o agenda para uma rodada pronta.
Os videos MP4 continuam opcionais. A escala de 0 a 4 m/s e uma convencao de
comparabilidade, nao um intervalo validado para todo caso. LIC representa a
direcao do campo RANS estacionario no plano: nao e trajetoria de particula e
nao demonstra que a simulacao seja LES.

## D68 — malha provisoria da campanha

O autor aprovou usar 0,5 m como resolucao provisoria e deixar 0,25 m para o
fechamento final. Isto permite continuar o desenvolvimento, mas nao transforma
a comparacao de duas resolucoes em independencia de malha. Todo resultado
anterior ao terceiro nivel deve informar as sensibilidades medidas entre 1,0 e
0,5 m. A serie final de 1,0, 0,5 e 0,25 m permanece necessaria para estimar
ordem observada e GCI.

## D69 e D70 — piloto termico permanente e zona unica

O primeiro teste da Fase B representa 15 de janeiro, 15h BRT, em Copacabana,
com ceu claro e vento do sul de 0,5 m/s a 10 m. E uma condicao critica
hipotetica para desenvolvimento do metodo. Nao incorpora historico termico do
dia e nao representa frequencia climatologica. A campanha multidirecional e a
revisao do dominio ficaram para o futuro por decisao do autor.

Cada casa e uma zona de ar perfeitamente misturado. O modelo resolve a
temperatura do ar e as temperaturas externa e interna de paredes, telhado,
piso e janelas. A envoltoria usa resistencias de camadas; a face externa recebe
temperatura do ar, coeficiente convectivo, irradiancia solar e fluxo
infravermelho do futuro caso OpenFOAM. A face interna troca calor por conveccao
com a zona e por radiacao com um no de temperatura radiante media. Esse no e
definido impondo soma radiativa interna exatamente nula. A zona inclui
infiltracao, ganho convectivo e solar transmitido pelas janelas.

O acoplamento previsto e iterativo: o CFD fornece condicoes externas; a zona
devolve temperaturas das faces; o CFD atualiza os fluxos ate ambos convergirem.
O nucleo de zona foi implementado em `termica/modelo_zona.py`; o contrato das
quatro casas e gerado por `termica/gera_caso_permanente.py`. As areas totais
sao conferidas contra `familias/quarteirao/cenarios/E4/geometria.json`.

O arquivo `termica/condicoes_teste_15h.json` contem irradiancias sinteticas
apenas para verificar software. Os valores nao vieram do `solarLoad` nem de
estacao meteorologica. As propriedades de `termica/parametros_zona.json`
tambem sao hipoteses sem fonte. Portanto, `resultado_permanente_15h.json` nao
e resultado fisico do quarteirao. Antes disso faltam implementar e verificar o
caso `buoyantSimpleFoam`/radiacao, extrair medias de patch e fechar a iteracao.

## D71 — piloto externo e contrato iterativo CFD--zona

O lado externo do piloto permanente usa `buoyantSimpleFoam`, ar compressivel
ideal, `kEpsilon`, empuxo e `solarLoad` com `wallCoupled true`. Cada casa foi
separada em quatro patches de fachada e duas aguas de telhado. O
`wallHeatFlux` e o `qr` sao reduzidos por area em cada patch e entregues ao
modelo interno; a onda longa externa e tratada no modelo de zona por troca
com uma temperatura de ceu. Isso evita somar duas vezes o `solarLoad`.

A convencao lida no codigo e confirmada no teste de execucao do v2606 e
`q_conv,ar->parede = -(wallHeatFlux + qr)`; a parcela solar absorvida e
`-qr`. As janelas ainda sao virtuais: a irradiancia da fachada e inferida do
patch opaco e reaplicada com absortancia/transmitancia do vidro. Nao existe
recorte de janela no STL, portanto essa aproximacao e metodologica.

O acoplamento e explicito e sub-relaxado em 20 % nas temperaturas devolvidas
ao CFD. A atualizacao integral oscilou fortemente no teste e foi rejeitada. O
piloto integrado de software foi executado na malha E4 de 1 m para reduzir o
custo de depuracao; chegou a 280 iteracoes SIMPLE em 14 trocas. Nao atingiu o
criterio exploratorio de 0,1 grau C entre trocas e, por isso, **nao e resultado
fisico nem caso convergido**. A malha provisoria de 0,5 m da D68 continua
obrigatoria para a rodada de resultado, depois de fechar fontes e criterio de
convergencia.

## D72 — `externalCoupled` nativo com modelo de zona em Python

O autor escolheu migrar o acoplamento explicito D71 para a `functionObject`
`externalCoupled` presente no OpenFOAM v2606. O modelo de zona permanece em
Python; o OpenFOAM deve reunir e escrever os dados dos patches, aguardar o
programa externo por protocolo de arquivos e lock, ler as temperaturas
devolvidas e continuar a execucao sem reinicios manuais do solver.

A migracao foi implementada em 2026-11-26. O preparador agrupa os 27 patches
termicos em `casasCoupled` e aplica `externalCoupledTemperature`. A
`functionObject` escreve `T.out` com area, temperatura e `qDot` por face e
`qr.out`; `termica/external_coupled_python.py` agrega por area, resolve as
cinco zonas e devolve `T.in` como condicao mista equivalente a `fixedValue`,
com relaxacao 0,20. O lock do proprio OpenFOAM sincroniza cada troca.

O teste de 1 m fez duas trocas em serial e duas em 8 processos, sempre com 27
patches e 1.092 faces. Ambos encerraram com `status=done`. Na segunda troca
paralela, a comparacao contra D71 alimentado pelos mesmos campos deu diferenca
maxima de 0,0 K nas cinco temperaturas de zona. Isso verifica o contrato e a
coleta paralela, nao a convergencia fisica: foram apenas duas iteracoes, com
`bounding` de partida. Timeout/retomada apos interrupcao e uma rodada longa ate
criterio de convergencia continuam pendentes. A rodada de 0,5 m tambem
continua bloqueada pelas pendencias fisicas ja declaradas.

## D73 — duas zonas termicas acopladas no sobrado C

O sobrado C deve ser representado por uma zona no terreo e outra no pavimento
superior, cada uma com temperatura do ar e no radiante proprios. A zona inferior
recebe o piso em contato com o solo; a superior recebe o telhado. As duas zonas
compartilham uma laje intermediaria conservativa e poderao trocar ar pela
escada, conforme modelo ainda a definir. As casas terreas A, B e D continuam
com uma zona cada.

A decisao foi implementada no nucleo permanente e no contrato manual D71 em
2026-11-26. Cada pavimento tem temperatura do ar, no radiante, infiltracao,
janelas e superficies proprias. A laje e resolvida simultaneamente e conserva o
fluxo entre as zonas. O caso externo separa cada parede de C em patches de
terreo e superior pelo centro das faces. A migracao desse contrato para o
`externalCoupled` foi concluida pela D72, preservando os oito patches de
parede por pavimento e as duas zonas.

## D74 — configuracao-base provisoria das duas zonas do sobrado C

Para destravar a implementacao da D73, o autor aceitou usar valores usuais e
conhecidos como **hipoteses metodologicas explicitas**, sem promove-los a dados
fisicos do sobrado. A configuracao-base fica assim:

- **Derivado da geometria, verificado no modelo:** o plano entre pavimentos e
  `z = 3,0 m`, pois cada pavimento tem 2,8 m de pe-direito e 0,2 m de laje
  (D47/D55). A pegada de 9 x 12 m da 108 m2 por pavimento e o volume de ar de
  cada zona e 9 x 12 x 2,8 = **302,4 m3**.
- **Hipotese sem fonte:** a area virtual total de janelas do sobrado e dividida
  igualmente entre terreo e pavimento superior. Dentro de cada pavimento, ela
  e distribuida entre orientacoes proporcionalmente a area bruta das fachadas,
  como aproximacao anterior a patches reais de janela.
- **Hipotese sem fonte:** a laje intermediaria e representada por uma camada
  equivalente de concreto com espessura de **0,20 m** e condutividade de
  **1,75 W/(m K)**. A condutividade reaproveita o valor ja usado no piso do
  piloto D70; esse reaproveitamento nao constitui verificacao da propriedade.
  O fluxo pela laje deve ser conservativo: o calor que sai de uma zona entra
  na outra com igual modulo e sinal oposto.
- **Hipotese sem fonte para o caso-base:** a troca de ar pela escada e zero,
  equivalente a uma comunicacao fechada. Nao existe um valor usual universal
  defensavel para uma escada aberta sem geometria, diferenca de pressao e
  modelo de escoamento. Antes de resultado fisico, devem ser comparados casos
  com troca interzonal parametrizada e documentada.
- **Regra numerica derivada da geometria:** no contrato com o CFD, faces de
  parede da casa C cujo centro esteja abaixo de `z = 3,0 m` pertencem ao
  terreo; faces de parede com centro em ou acima de `z = 3,0 m`, as empenas e
  as duas aguas do telhado pertencem ao pavimento superior. O piso em contato
  com o solo pertence apenas ao terreo.

D74 e uma base de verificacao de software e de sensibilidade. Foi implementada
em 2026-11-26 e passou os testes isotermico, de balanco por zona, conservacao da
laje e contrato CFD, alem de uma iteracao real do v2606 na malha oficial de
1 m. Isso nao basta para previsao fisica ate que as propriedades da laje, a
distribuicao real das janelas e a comunicacao pela escada tenham fonte ou
sensibilidade demonstrada.

## D75 — laje de cobertura exposta na casa D

Por pedido do autor, uma das casas terreas deve ficar sem telhado. Foi escolhida
a casa D, que entra somente no E4, para manter A e B como casas terreas com
telhado de duas aguas. A cobertura de D passou a ser o patch horizontal
`casa_D_laje_cobertura`, em `z = 3,0 m`, com area medida de **108,0 m2**. Nao
existem telha, frontoes, camara de ar, forro nem zona de sotao nessa casa.

No modelo termico, a laje exposta e uma camada equivalente de concreto de
**0,20 m** com `k = 1,75 W/(m K)`, absortancia solar **0,60** e emissividade
**0,90**. Esses valores sao hipoteses sem fonte reutilizadas do piloto; nao
incluem impermeabilizacao nem isolamento e exigem sensibilidade antes de
resultado fisico.

Verificacao executada em 2026-11-26: STL e volume fecharam analiticamente
(paredes 126,0 m2, laje 108,0 m2, volume 324,0 m3); a malha E4 de 1 m ficou com
98.125 celulas e reproduziu exatamente os 108,0 m2 da laje em 108 faces. Um
teste de uma iteracao do `buoyantSimpleFoam` v2606 reconheceu os 23 patches das
casas existentes antes da separacao D73-D74 (o contrato atual possui 27),
calculou `qr` e `wallHeatFlux` na laje e o contrato Python leu e devolveu
`casa_D_laje_cobertura`. E verificacao funcional, nao previsao fisica.

Consequencia: todos os resultados E4 anteriores a D75, inclusive a comparacao
de malha de 1,0/0,5 m, as sensibilidades de vento e o piloto integrado D71,
pertencem a geometria historica em que D tinha telhado. Eles nao podem ser
apresentados como resultados da geometria atual. E0a--E3 nao mudaram. A malha
oficial E4 de 1 m foi regenerada; a variante de 0,5 m e as rodadas E4 ainda
precisam ser repetidas.

## D76 — ar externo a 30 C e uma renovacao por hora

Por pedido do autor, a condicao sintetica do piloto passou de 35 C para
**30 C** no ar externo e a renovacao de cada zona com o exterior passou de
0,5 para **1,0 h-1**. A troca de ar entre terreo e superior de C pela escada
continua nula no caso-base D74; portanto, "dobrar a troca de ar interno" foi
interpretado como dobrar a renovacao de cada zona com o ambiente externo.

`termica/condicoes_teste_15h.json` e `termica/parametros_zona.json` sao as
fontes operacionais. O preparador do caso OpenFOAM passou a ler a temperatura
externa desse JSON, eliminando o valor literal anterior no campo `T`. Os
resultados regenerados continuam sinteticos e nao isolam o efeito de cada uma
das duas mudancas, pois ambas foram aplicadas juntas.

## D77 — ideia original de blocos solares quase estacionarios

Fica registrada a ideia de iniciar com o Sol fixo, executar ate 1.000 ciclos
para procurar convergencia e, em seguida, avancar o horario em blocos de cinco
minutos, reposicionando o Sol e continuando a partir do ultimo campo. Uma hora
fisica contem 12 blocos; se fossem impostos 1.000 ciclos em todos eles, o custo
corresponderia a 12.000 iteracoes CFD. Essa rota quase estacionaria nao foi
implementada: a pedido do autor, a D78 implementou diretamente um piloto
transiente. O intervalo de 300 s sobrevive como intervalo de atualizacao solar,
nao como duracao de cada passo CFD.

O piloto D78 acrescenta armazenamento termico e evolucao temporal, mas ainda
nao e validado fisicamente. A secao D78 registra o metodo e suas limitacoes.

## D78 — piloto termico transiente metodologico

O pedido foi substituir a etapa quase estacionaria da D77 por um teste
transiente ja acoplado ao OpenFOAM. O preparador gera `buoyantPimpleFoam`,
Euler, `sunDirectionModel tracking` e `externalCoupled` com
`calcFrequency 1`; o solver avanca por passos `deltaT` limitados por Courant e
o callback Python atualiza as cinco zonas em cada troca. O intervalo solar e
configuravel e, por padrao, 300 s; nao e o `deltaT` CFD.

O modelo Python inclui memoria de Euler implicito no ar de cada zona, nas duas
faces da envoltoria e na laje interzonal. A capacidade areal de cada elemento
vem da soma das capacidades volumetricas hipoteticas vezes as espessuras e e
dividida igualmente entre as duas faces. Isso concentra massa termica, mas nao
resolve conducoes transientes distribuidas pelas camadas. A capacidade do ar
usa `rho*cp*volume`. Os valores volumetricos estao em
`termica/parametros_zona.json` e nao tem fonte verificada.

O sol incidente nas superficies CFD usa o tracking nativo. As janelas do modelo
termico ainda sao virtuais: seu ganho parte da media da fachada, que pode
incorporar sombra media, e e atualizado pela posicao solar em Python. Nao
representa a sombra na posicao especifica de cada janela.
O supervisor `execucao/roda_transiente_termico.py` inicia callback e solver e
encerra o processo par se um deles falhar; o caminho de falha foi exercitado
com uma entrada inexistente, e o solver terminou junto com o callback.

Verificacao integrada no v2606: duas trocas em `t=0,1` e `0,2 s`, `deltaT =
0,1 s`, intervalo solar de teste `0,1 s`, 27 patches/1.092 faces, maximo de
Courant 0,1531, estado persistido em `t=0,2 s` e residuo maximo de balanco de
zona de `1,04e-7 W`. O piloto mostrou A/B = 50,911 C, C terreo = 48,338 C,
C superior = 53,702 C e D = 64,659 C nas duas trocas, sem diferenca
significativa a essa duracao. Sao temperaturas herdadas do equilibrio
sintetico, sob propriedades e forcantes hipoteticas; nao sao previsao, nao
demonstram aquecimento/resfriamento diario e nao validam a fisica.

Faltam fontes para propriedades, meteorologia e parametros solares; janelas
com geometria/sombreamento, estudo de sensibilidade, convergencia temporal,
validacao da retomada e simulacao de duracao suficiente para
medir atraso termico. Nao extrapolar o teste de 0,2 s para custo ou desempenho
de uma hora fisica.

## D79 — avaliacao da radiacao difusa no pipeline

O `solarLoad` atual inclui estimativa de radiacao difusa do ceu e do solo, mas
essa parcela nao calcula a obstrucao do ceu pela geometria como o faz para a
visibilidade do sol direto. O tratamento das trocas difusas entre superficies
tambem precisa ser avaliado. A pedido do autor, a avaliacao fica como pendencia
da Fase B, nao como implementacao nesta sessao.

Medir a contribuicao difusa no ganho das janelas; comparar a aproximacao atual
com uma que considere a obstrucao do ceu e, se necessario, reflexao difusa
entre superficies; medir a diferenca na temperatura interna. Antes de conclusoes
fisicas, decidir se a aproximacao atual e suficiente com limitacao declarada ou
se precisa de tratamento mais completo. O efeito ainda nao foi quantificado.

## D80 — janelas propostas em variante da malha E4

Para inspecao visual foram propostas duas janelas retangulares de 2,0 x 1,0 m
por fachada e pavimento, com peitoril 1,0 m acima do piso do pavimento.
Cada pavimento tem 8 janelas e area ideal de 16 m2, ou 14,81% dos 108 m2
de piso (proximo da hipotese anterior de 15%, mas nao identico). As posicoes
na fachada seguem `geometria/janelas_piloto.json`; sao hipoteses sem fonte,
nao plantas reais nem decisao final.

`geometria/gera_janelas_piloto.py` copia a malha E4 existente e seleciona suas
faces por coordenadas, criando 20 patches na copia: um por fachada/casa e, em C,
por pavimento, cada um com duas janelas. Os STL para visualizacao sao extraidos
das faces desses patches. Retangulos ideais tambem sao exportados para
`janelas_geometria_ideal/`, mas nao recortam os STL canonicos e nao devem ser
sobrepostos a eles como entrada de malha. A geometria e a malha oficiais
permanecem intactas. Na D80 era uma variante de visualizacao; a D82 integrou
uma variante ao piloto termico, sem alterar os geradores canonicos.

A malha de 1 m produziu 80 faces, area somada de 81,099 m2 contra 80 m2
ideais e desvio de area de ate 7,96% em uma janela individual. A tolerancia
de 8% e apenas uma verificacao para este prototipo, nao criterio de qualidade
fisica. A variante e a base possuem 98.125 celulas e a mesma falha reportada
pelo `checkMesh -allGeometry`: 3.622 celulas marcadas como concavas; maxima
nao ortogonalidade 25,935557 e skewness maxima 0,72110783 em ambas.
Nao interpretar o codigo 0 do `checkMesh` como `Mesh OK`: o log declara
`Failed 1 mesh checks`.

Oito PNGs de duas vistas por casa, renderizados no ParaView a partir das
superficies da malha, estao em `geometria/figuras/janelas_piloto/`. A
variante abre no ParaView por `workspace/E4_janelas_D80_20261127/case.foam`,
onde os patches foram reconhecidos. O autor avaliou as imagens positivamente;
a D82 integra os patches ao piloto. A D83 acrescenta a variante opcional aos
geradores e teste controlado de sombra; outras resolucoes e a avaliacao da
radiacao difusa continuam pendentes.

## D81 — visualizacao de incidencia solar e sombra

O autor pediu PNGs ou MP4 mostrando areas com incidencia solar e areas
sombreadas nas futuras rodadas com `solarLoad`. A D83 implementa PNGs para
o piloto serial com janelas; a generalizacao e o MP4 permanecem no pipeline.
As imagens distinguem radiacao direta de difusa; o MP4, quando produzido, deve
mostrar a evolucao temporal.

Fonte candidata a investigar: no v2606, `solarLoad` cria `qprimaryRad_0`
com escrita automatica, relativo a parcela direta absorvida na banda 0.
Sua disponibilidade foi verificada na rodada serial da D82, inclusive nos
patches de janela; em paralelo continua pendente. Valor zero nao identifica sozinho sombra: tambem pode
corresponder a uma face voltada para longe do Sol, ausencia de Sol ou
absortividade nula. Validar classificacao e legenda em geometria/horarios
controlados, sem confundir o campo total `qr` com incidencia direta. Definir
criterios de classificacao e salvar os dados necessarios antes de gerar vistas.
Os criterios e a verificacao limitada estao na D83.

## D82 — janelas acopladas no piloto transiente

O preparador aceita `--janelas-reais` somente no modo transiente e cria uma
copia E4 com os 20 patches de janela da D80, alem dos patches de parede por
orientacao. `caso_janelas.json` usa areas medidas dos patches da propria
malha; o supervisor seleciona esse contrato automaticamente. Cada patch
troca temperatura, conveccao e radiacao separadamente com o Python. Os dois
retangulos de cada patch continuam representados por uma media termica.
As janelas sao fronteiras fechadas, sem malha de ar interno, e as propriedades
opticas e termicas continuam hipoteses sem fonte.

No v2606, `qr` soma a parcela direta negativa a parcelas difusa e refletida
positivas. O modo novo troca tambem `qprimaryRad_0` e calcula o fluxo solar
absorvido como `qr - 2*qprimaryRad_0`; divide pela absortancia do patch para
estimar a irradiancia incidente. Isso preserva a aproximacao difusa atual,
nao resolve a avaliacao D79. A irradiancia vinda do CFD nao recebe novamente
a escala solar das janelas virtuais. O modo legado continua usando `-qr`;
seu tratamento radiativo com parcelas de sinais opostos precisa ser revisto
antes de uso fisico.

Teste serial de software em `workspace/teste_janelas_integradas_20261127_final3/`:
dois passos de 0,1 s, 47 patches/1.092 faces, incluindo 20 patches de janela;
Co maximo 0,1531, residuo maximo 5,12e-7 W/m2. O `checkMesh` da variante
equivalente continuou reportando 3.622 celulas marcadas e `Failed 1 mesh
checks`, como a base. A duracao nao verifica ciclo diario, transiente termico,
mascara de sombras nem validade fisica. A aproximacao da malha em 1 m, as
fontes, retomada, paralelismo, convergencia temporal e tratamento de reflexao
com contribuicao nao nula permanecem a verificar.

## D83 — geometria, malha e sombras das janelas

`geometria/gera_geometria.py --janelas --destino=DIR` gera STL recortados,
sem sobreposicao entre paredes e janelas, e uma casca auxiliar sem recortes.
`malha/gera_malha.py --geometria=DIR --destino=OUTRO_DIR` usa essa casca no
`snappyHexMesh` e cria patches de janela por `topoSet`/`createPatch` depois.
A tentativa de malhar diretamente os recortes introduziu arestas degeneradas;
o metodo adotado nao as introduziu. As posicoes na malha continuam aproximadas
por faces e dependem da resolucao. Os casos canonicos nao sao alterados.

E1 em 1 m tem 4 patches/16 faces de janela e area de 16,464 m2; E4 tem
20 patches/80 faces e 81,099 m2. `checkMesh -allGeometry -allTopology`
continua reportando `Failed 1 mesh checks`: 2.986 celulas marcadas como
concavas no E1 e 3.545 no E4. A base ja apresentava falha de concavidade,
mas as contagens nao sao identicas. A geometria foi conferida para A--D quanto
a areas, volumes e fechamento. O piloto E4 com a nova malha executou duas
trocas de 0,1 s.

`geometria/gera_vistas_sol_sombra.py` le `qprimaryRad_0` e distingue sol
direto, sombra em face voltada ao sol e face nao voltada. Exige configuracao
e absortividades compativeis; apos a primeira atualizacao solar exige o
instante efetivo da ultima atualizacao, confirmado no log do solver. Nao
representa radiacao total nem difusa. O script e limitado ao piloto serial
com janelas e nao e uma solucao generica de visualizacao.

Em 15 de janeiro, 08h e 17h BRT, dois testes sinteticos de 0,2 s produziram
as quatro imagens em `geometria/figuras/sol_sombra_D83/`. Em 08h as quatro
faces da janela leste de A estao em sombra de C e as de B recebem sol; em
17h as quatro faces da janela oeste do terreo de C estao em sombra de A,
as do pavimento superior recebem sol e as de D estao em sombra de B.
`verificacao/geometria/testa_sol_sombra.py` conferiu cada face com raios
independentes contra os triangulos das outras casas. Isso testa a mascara
nesses controles, nao valida o clima, as propriedades, outras horas ou a
resposta termica. D79, reflexao nao nula, retomada, paralelismo, convergencia
temporal e simulacao longa continuam pendentes.

## D62 — referencia da Fase 7: verificacao ABL e validacao experimental

Em 2026-11-24 foram lidos o README e o `Allrun`; o script `plot` e os
cabecalhos/trechos iniciais dos arquivos de dados foram inspecionados no
tutorial v2606
`verificationAndValidation/atmosphericModels/atmDownstreamDevelopment`.
O tutorial declara como objetivo verificar se as condicoes de contorno mantem
os perfis de velocidade e turbulencia ao longo de um fetch vazio, em RANS
estacionario de camada limite atmosferica neutra. Usa `z0 = 0,01 m`,
`Zref = 6 m`, `Uref = 10 m/s`, `d = 0`, dominio de 5000 x 100 x 500 m e
malha de 500 x 5 x 50 celulas. Compara `U`, `k`, `epsilon` e viscosidade
turbulenta, incluindo amostras em x = 2500 m e 4000 m. O README informa que
os perfis de Hargreaves e Wright (2007), Fig. 6, foram digitalizados com
WebPlotDigitizer; ha tambem curvas de Richards-Hoxey e uma referencia de
Richards, Quinn e Parker (2002), Parte 2, cujo titulo identifica solucoes
computacionais.

**Avaliacao:** e uma referencia adequada para reproduzir o benchmark e verificar
a manutencao das condicoes ABL. Nao e, por si so, validacao experimental
independente: os dados do tutorial sao perfis publicados/digitalizados, nao
dados brutos de um ensaio. Tambem nao valida esteiras de casas, porque o dominio
do benchmark nao tem obstaculos. O tutorial nao foi executado nesta sessao.

O caso E0a nao deve ser comparado diretamente com os pontos de x e z do
tutorial: o E0a usa `Zref = 10 m`, `Uref = 3 m/s` e dominio 232 x 104 x 56 m.
Para uma reproducao comparavel, primeiro executar o caso do tutorial com os
parametros e a geometria originais; comparar perfis nas alturas
adimensionais e nos planos de amostragem correspondentes. Depois, no E0a,
verificar separadamente a manutencao do perfil e o criterio D32 ja aceito.

Para validacao fisica do escoamento em torno de um obstaculo, foi identificado
como candidato o artigo de Hoxey, Richards e Short (2002), Parte 1,
“A 6 m cube in an atmospheric boundary layer flow — Full-scale and wind-tunnel
results”, DOI `10.12989/was.2002.5.2_3_4.165`. O Crossref confirma o titulo e
os metadados; o artigo e os dados quantitativos ainda nao foram consultados.
Esse benchmark exigiria um caso separado de cubo isolado e nao substitui a
validacao de E0a nem representa a geometria de quatro casas.

**Estado:** os dois casos ficam registrados para avaliacao futura, mas a
validacao externa foi retirada do escopo atual pela D63. `atmDownstreamDevelopment`
continua sendo uma referencia de verificacao da ABL; o cubo e um candidato a
validacao experimental. Nenhum caso foi executado e nenhum job foi submetido.

## D61 — comparacao das condicoes iniciais

Em 2026-11-24, o autor aceitou como suficientemente equivalentes as partidas
uniforme e por perfil nos testes E0a e E4. Cada rodada teve 2000 iteracoes
maximas, 8 tarefas, escrita a cada 500 e os mesmos modelo, malha e contornos.
Jobs: E0a uniforme/perfil 7709253/7709255; E4 uniforme/perfil
7709257/7709259. Todas terminaram sem erro ou `bounding` e passaram o criterio
D60.

| Cenario | `p` final: uniforme / perfil | Maior deriva nas sondas, 500 it: uniforme / perfil | Maior diferenca entre sondas finais |
|---|---:|---:|---:|
| E0a | 8,990e-8 / 1,067e-7 | 0,000000 % / 0,000000 % | 0,00000461 % |
| E4 | 5,073e-6 / 5,483e-6 | 0,023418 % / 0,022891 % | 0,100646 % (`rua_centro_1p5`) |

No E4, a diferenca absoluta na sonda `rua_centro_1p5` foi 0,000257 m/s. A
diferenca relativa L2 entre campos reconstruidos foi 0,0347% em `U`, 0,0199%
em `p`, 0,1243% em `k` e 0,4650% em `epsilon`. O autor aceitou essas
diferencas para fechar a Fase 6. A decisao e sobre equivalencia operacional
destas duas inicializacoes nestes casos, nao sobre a validade fisica do modelo.

## D60 — criterio de estabilidade numerica

Para comparar a inicializacao uniforme com o perfil D59, o autor aceitou em
2026-11-24 a sugestao de criterio numerico, sem fonte:

- variacao de `|U|` em cada uma das seis sondas inferior a 0,1 % ao longo das
  ultimas 500 iteracoes;
- residuo inicial de `p` inferior a `1e-4`.

O criterio indica estabilidade operacional para esta comparacao; nao e uma
declaracao de convergencia rigorosa nem de validacao fisica. O solver nao declara
convergencia via `residualControl`.

## D59 — inicial do vento (Fase 6)

Pedido do autor em 2026-11-24: implementar a opcao 2, perfil atmosferico de
equilibrio em todo o dominio. Fonte dos parametros e unica em
`fisica/parametros_fisicos.json` e `fisica/perfil_referencia.json`; as formulas
sao as de `fisica/perfil_vento.py`:

| Campo | Inicial no interior |
|---|---|
| `U` | `flowDir * (u*/kappa) * log((z-d+z0)/z0)` |
| `k` | `u*^2/sqrt(Cmu)` |
| `epsilon` | `u*^3/(kappa*(z-d+z0))` |
| `p`, `nut` | permanecem nos valores-base de `0.orig` (zero) |

`fisica/gera_campo_inicial.py` escreve `system/setExprFieldsDict` na rodada e
aborta se `perfil_referencia.json` nao corresponde aos parametros atuais, com
instrucao para regera-lo. Usa `keepPatches true` para aplicar a expressao so no
interior. Os tipos e
parametros dos contornos permanecem; o OpenFOAM recalcula os valores `value`
das condicoes de contorno ao corrigir os campos. `execucao/preparar_rodada.sh`
executa `setExprFields` em `0/`, depois da copia de `0.orig` e antes de criar a
decomposicao. Se `CONDICOES` aponta para um diretorio de teste, a inicializacao
e pulada para nao sobrescrever os campos fornecidos pelo teste.

Esta escolha usa o perfil de equilibrio adotado em D56; a forma de `U`, `k` e
`epsilon` continua sem verificacao contra o artigo citado no tutorial.
`setExprFields` escreveu os tres campos nos seis cenarios. `simpleFoam`
completou duas iteracoes seriais no E0a e E4 sem `bounding`. Depois, foram
comparadas partidas uniforme e por perfil por 2000 iteracoes, 8 tarefas, no E0a
e no E4. Ambas passaram D60; as diferencas medidas e a aceitacao do autor estao
registradas em D61. O portao da Fase 6 esta fechado para a inicializacao do
vento, sem implicar validacao fisica.

## D58 — condicoes de contorno (Fase 5)

Fonte unica em `contorno/gera_contorno.py` (`--conferir` sai 1 se defasou): le
`fisica/perfil_referencia.json` e `fisica/parametros_fisicos.json` e escreve
`0.orig/{U,p,k,epsilon,nut,include/ABLConditions}` nos 6 cenarios. Nomes de patch
sao regex, o mesmo texto serve a todos. `oeste` e `leste` viram `type symmetry` no
`Allmesh` (`changeDictionary -constant`, `system/changeDictionaryDict`, gerado por
`malha/gera_malha.py`); a malha foi refeita nos 6 cenarios.

| Patch | U | p | k, epsilon | nut | Origem |
|---|---|---|---|---|---|
| `sul` (entrada, +y) | `atmBoundaryLayerInletVelocity` | `zeroGradient` | `atmBoundaryLayerInletK`, `...Epsilon` | `calculated` | tutorial; valores de D56 (hipotese) |
| `norte` (saida) | `inletOutlet` 0 | `uniformFixedValue` 0 | `inletOutlet` | `calculated` | tutorial |
| `topo` | `fixedShearStress` (tau = u*^2 na direcao do vento) | `zeroGradient` | `zeroGradient` | `calculated` | tutorial |
| `oeste`, `leste` | `symmetry` | `symmetry` | `symmetry` | `symmetry` | tutorial; **alternativa `slip` nao testada** |
| `terreno_grama` | `noSlip` | `zeroGradient` | `kqRWallFunction`, `epsilonWallFunction` | `atmNutkWallFunction`, z0 0,01 m | tutorial; z0 de D31 |
| rua, calcada, garagens, paredes e telhados | `noSlip` | `zeroGradient` | idem | `nutkWallFunction` (liso) | **hipotese do autor: lisos; sem fonte de z0 ou Ks** |

**Rugosidade das superficies urbanas.** Decisao do autor: lisas agora. Efeito
esperado, **hipotese nao medida**: a funcao de parede lisa subestima o atrito em asfalto
e telhado reais, e a tensao na parede das casas influi pouco na pressao (arrasto de
forma domina). Sensibilidade (z0 = 0,001 e 0,05 m na rua) fica para a Fase 7, junto com
o `kOmegaSST`.

**`internalField` provisorio** (U 0, p 0, k 0,1, epsilon 0,001): so para os testes;
valores iniciais sao a Fase 6.

**Verificacao** (300 iteracoes de cada cenario, 8 nucleos, sem `--exclusive`,
`workspace/teste_fase5/<E>/`; `le_sondas.py --janela=100`):
- Malha refeita: contagens de celulas iguais as anteriores (99925, 99925, 99541, 99157,
  98449, 98065); `boundary` com `oeste` e `leste` `symmetry` (545 faces cada).
  Pontos do E4 diferem da malha anterior em ate 0,46 mm e a topologia e identica
  (md5 de `faces`, `owner`, `neighbour`); o `checkMesh` conta 3556 celulas "concave
  using face planes" no E4 (eram 3621): ruido de arredondamento dessas celulas
  coplanares (D53), nao mudanca de malha. `checkMesh` segue com 1 falha, a de D53.
- Sem `bounding` e sem erro nos 6 logs. Residuo inicial final: E0a Ux 6,6e-05, p 8,9e-08;
  E4 Ux 2,2e-04, p 5,9e-06. Deriva das sondas na ultima janela de 100 it: 0,00 %
  a 0,02 %. O solver nao declara convergencia (nao ha `residualControl`).
- **D32 com contorno oficial, E0a:** centro/montante = 1,0017 a 10,5 m e 1,0042 a
  1,5 m, dentro de 0,95 a 1,05. **Aceito pelo autor.** Vale para este dominio vazio,
  contorno de hipotese e malha grosseira.
- `|U|` a 1,5 m na rua (razao ao perfil nao perturbado): E0b 1,003; E1 0,939;
  E2 0,848; E3 0,709; E4 0,117. A sonda `rua_oeste_1p5` cai a 0,062 no E2 e a 0,174 no
  E3: esteira de casa. Isso e comportamento da malha grosseira com contorno de
  hipotese, **nao resultado**.
- **y+** (`yPlus`, ultimo tempo; `execucao/yplus_rodada.slurm`): media 9.200 a 9.700
  no solo, 3.200 a 6.800 em rua, calcada e garagens, 5.500 a 7.600 em paredes e telhados
  do E4; minimo 1.617 (parede da casa D). Coerente com o primeiro centro de celula
  a cerca de 0,5 m (u* = 0,174 m/s, nu = 1,5e-5: y+ = 0,5 u*/nu = 5.800). **Fato:** esta
  muito acima da faixa usual da lei logaritmica de parede lisa (30 a 300). **Hipotese:**
  em CFD atmosferico isso e a pratica e o que conta e y/z0; para as superficies lisas
  nao ha z0 que defina isso. Entra na sensibilidade da Fase 7.

**Limites.** Perfil de entrada amostrado em celulas de 4 m (caixa de refino de nivel 1
chega a entrada; so registrado). Direcao fixa em 180 graus; outras direcoes
(Fase 8) exigem trocar quais patches sao entrada, via contorno (D43). 300 iteracoes
nao sao estado estacionario: os residuos ainda caem. `symmetry` lateral nunca foi
comparada com `slip`.

## D57 — modelo do vento (Fase 4)

Fonte unica em `modelo/`: `system/{controlDict,fvSchemes,fvSolution}` a mao;
`aplica_modelo.py` gera `constant/{transportProperties,turbulenceProperties}` de
`fisica/parametros_fisicos.json` e copia tudo para os 6 cenarios
(`--conferir` nao escreve e sai 1 se algum cenario defasou). `le_sondas.py` le
convergencia e sondas de uma rodada. Ordem do fluxo: `gera_geometria.py`, **depois**
`aplica_modelo.py` (o primeiro reescreve os dicionarios minimos), `gera_malha.py`.

| Escolha | Valor | Origem |
|---|---|---|
| Solver | `simpleFoam`, estacionario, incompressivel, `consistent true` (SIMPLEC) | tutorial `atmDownstreamDevelopment`, lido |
| Turbulencia | `kEpsilon`, `Cmu` 0,09, `C1` 1,44, `C2` 1,92 | tutorial, lido |
| `sigmaEps` | **1,1111**, calculado por `kappa^2/((C2-C1)*sqrt(Cmu))` | o tutorial usa 1,11 e cita HW:p. 358; a igualdade e a unica conferencia, a equacao **nao foi conferida contra o artigo** |
| Convecao | `bounded Gauss linearUpwind grad(U)` para U; `limitedLinear 1` para k e epsilon | U: **meu** (tutorial usa `linear` em dominio vazio); k, epsilon: tutorial |
| Gradiente de U | `cellLimited Gauss linear 1` | **meu**, por causa de skewness ate 0,72 |
| Laplaciano, snGrad | `corrected`; `nNonOrthogonalCorrectors 1` | **meu** (tutorial: `uncorrected`, 0, malha ortogonal; a nossa chega a 26 graus) |
| Solvers lineares, relaxacao | GAMG em p, `smoothSolver` em U, k, epsilon; `relTol 0,01`; U 0,9, k e epsilon 0,7 | tutorial |
| Iteracoes | `endTime` 2000 | **meu**; sondas estaveis em ~200 iteracoes nos dois testes |
| Sondas | 6 pontos, `interpolationScheme cellPoint` (nomes e pontos em `controlDict`) | **meus** |

**Por que `kEpsilon` e nao `kOmegaSST`.** O tutorial traz os dois. Escolhi
`kEpsilon` porque a entrada atmosferica e o `sigmaEps` ajustado formam a solucao
de equilibrio **desse** modelo (HW), o que da uma base para D32. **Fraqueza
conhecida, de memoria e nao verificada aqui:** o `kEpsilon` costuma superestimar
a energia cinetica turbulenta na face de barlavento de obstaculos. A Fase 7
mantem `kOmegaSST` no E4 como sensibilidade, mas a inspecao dos arquivos atuais
mostrou que nao e uma troca apenas de `turbulenceProperties` e `omega`: os
geradores fixam `kEpsilon`, `fvSchemes` e `fvSolution` so configuram `epsilon`,
e o inicializador/gerador de contorno nao cria `omega`. A variante requer
`omega` inicial e por patch, condicao de entrada atmosferica e funcoes de parede,
switch do modelo, esquemas/solvers para `omega` e sondagem adequada. Isso e
pre-requisito de preparacao, nao implementacao existente.

### Teste de fumaca (E0a e E4, `simpleFoam`, 2000 iteracoes, 1 tarefa, ~10 min cada)

**Condicoes de contorno descartaveis**, copiadas da receita do tutorial e
adaptadas aos nomes de patch, em `workspace/smoke_modelo/` (ignorado pelo Git):
nao sao a Fase 5. Servem so para provar que o modelo roda. Resultado:

- Roda ate o fim, **sem aviso de `bounding`** e sem erro, com
  `libs (atmosphericModels)`: `atmBoundaryLayerInlet{Velocity,K,Epsilon}`,
  `atmNutkWallFunction` e `fixedShearStress` carregam no v2606.
- O solver **nao declara convergencia** (sem `residualControl`, de proposito).
  Residuos estacionam num piso desde ~250 iteracoes: E0a Ux 8,3e-5, Uz 1,1e-4,
  p 1e-7; E4 Ux 2,1e-4, Uz 2,4e-4, k 1,9e-4, epsilon 1,6e-4, p 5e-6. As sondas, ao
  mesmo tempo, derivam menos de 0,05 % nas ultimas 500 iteracoes. **Causa do piso
  nao investigada** (hipoteses sem teste: normalizacao de componente quase nula
  no E0a; limitador do gradiente). Por isso nao ha `residualControl`: o primeiro
  teste, com U 1e-5 e k, epsilon 1e-4, nunca teria disparado, e um limite frouxo
  pararia em ~100 iteracoes com 1,6 % de deriva nas sondas.
- Custo: E4 614 s de relogio para 2000 iteracoes (98.065 celulas).

### D32 — resultado no E0a (dominio vazio, 76 m da entrada ao quarteirao)

| Sonda (E0a) | |U| medido | perfil nao perturbado | razao |
|---|---|---|---|
| montante, y = -40 m, z = 1,5 m | 2,160 m/s | 2,179 | 0,991 |
| montante, z = 10,5 m | 3,030 | 3,021 | 1,003 |
| centro, z = 1,5 m | 2,169 | 2,179 | 0,995 |
| centro, z = 10,5 m | 3,035 | 3,021 | 1,004 |

Razao centro/montante: 1,002 a 10,5 m e 1,004 a 1,5 m. `k` nas sondas: 0,094 a 0,101
contra 0,1006 do perfil (ate -6 % no montante a 1,5 m). **O perfil se mantem a
0,5 % no vao do quarteirao com a receita do tutorial.** Limites desta conclusao:
- Distancia de 76 m, contra decaimento que o tutorial mostra em 5 km: so vale
  para este dominio, que e o que importa.
- Condicoes de contorno de hipotese (D56) e malha grosseira (D52): o primeiro
  centro de celula no solo fica a 0,5 m aqui, 1 m ou mais fora da caixa de nivel 3.
- O criterio de aceitacao e **meu**, sem fonte: razao centro/montante entre 0,95 e
  1,05. Passa com folga de uma ordem de grandeza. **Aceito pelo autor em 2026-11-24.**
- A primeira posicao de montante (y = -60 m) caia em celulas de 2 m, e a
  interpolacao ate a parede deu 0,79 do esperado a 1,5 m: artefato da sonda, nao do
  escoamento. Movida para y = -40 m (celulas de 1 m, como o centro).

No E4 as mesmas sondas dao 0,992 (centro a 10,5 m) e 0,985 (montante a 10,5 m), e
a 1,5 m na rua 0,117 a 0,212 do perfil nao perturbado: a rua fica na esteira das
casas. **Valores de um teste com contorno descartavel; nao usar como resultado.**

### O que o teste revelou para a Fase 5

- `oeste` e `leste` sao `type patch` na malha, e `symmetry` na `U` exige patch do
  tipo `symmetry`: erro de leitura `patch type 'patch' not constraint type 'symmetry'`.
  `createPatch` **nao** resolve (com o nome de um patch existente so move faces). No
  teste usei `changeDictionary -constant` com `boundary { oeste { type symmetry; } }`
  (chave de topo `boundary`, nao `dictionaryReplacement`).
- Caixa de refino de nivel 1 (4 m) chega a entrada (y = -76 m): ali o primeiro centro
  de celula esta a 2 m de altura, e o perfil de entrada e amostrado em celulas de 4 m.
- Todos os patches de parede foram tratados no teste como lisos, exceto o solo, com
  `atmNutkWallFunction` (`z0` 0,01 m). Rugosidade da rua e das calcadas e da
  parede das casas e decisao da Fase 5.

**D60 aceito:** deriva menor que 0,1 % em 500 iteracoes e residuo de p abaixo
de 1e-4. Ainda em aberto: `endTime` para direcoes diferentes de 180 graus;
`kOmegaSST`.

## D56 — parametros fisicos do vento (Fase 3), por hipotese

O autor preferiu partir de uma velocidade e uma direcao de referencia
**adotadas por hipotese** em vez de esperar a serie da A652. Valores em
`fisica/parametros_fisicos.json`; perfil derivado por `fisica/perfil_vento.py`
(grava `fisica/perfil_referencia.json`).

| Grandeza | Valor | Estado |
|---|---|---|
| Direcao (de onde vem) | 180 graus: do sul, sopra para +y | **hipotese**, sem fonte; perpendicular a rua e coerente com o dominio de D45 |
| `Uref` a `Zref` | 3,0 m/s a 10 m | **hipotese**, sem fonte; nao e medida da A652 |
| `z0`, `d` | 0,01 m, 0 | `z0` provisorio (D31); `d = 0` por D30 |
| `kappa`, `Cmu` | 0,40, 0,09 | lidos no tutorial `atmDownstreamDevelopment` |
| `nu` | 1,5e-5 m2/s | lido no tutorial; ar a cerca de 20 C |
| `rho` | 1,2 kg/m3 | **hipotese**; so tensao do topo e Fase B |

Derivados (script, `Uref` = 3 m/s): `u*` = 0,1737 m/s; `k` = 0,1006 m2/s2;
`tau/rho` no topo = 0,03017 m2/s2. Perfil nao perturbado: U(1,5 m) = 2,18 m/s
(0,726 `Uref`); U(8 m) = 2,90 m/s (0,968); U(10 m) = 3,00 m/s. Conferencia: com
os parametros do tutorial (`Uref` 10, `Zref` 6, `z0` 0,01, `kappa` 0,40) a mesma
formula de `u*` da `tau` = 0,3907966, e o tutorial declara 0,390796574. As
formulas de U(z), `k` e `epsilon` sao as usuais do perfil de equilibrio e **nao
foram conferidas contra o artigo**.

Por que a hipotese nao trava a Fase A: no RANS neutro e isotermico com
funcoes de parede de rugosidade, a razao U/`Uref` quase nao depende de `Uref`
(**hipotese de raciocinio, nao medida aqui**; testar com duas `Uref` na Fase 7).
A metrica de conforto e U/`Uref` (D40b), logo o valor de 3 m/s so importa de
verdade na Fase B (flutuabilidade, sol). A **direcao** importa ja: ela decide a
esteira das casas.

**Nao decidido:**
- Outras direcoes para a campanha (Fase 8). O dominio de D45 e retangular para
  vento de +y; direcao diferente exige rever quais patches sao entrada (D43 manda
  mudar a direcao no contorno, nao girar a geometria), a ser visto na Fase 8 (D58 fixou 180 graus).
- **D32 (decaimento do perfil em dominio vazio): medido no E0a em D57 e de novo
  com os contornos oficiais em D58; faixa de +-5 % aceita pelo autor em 2026-11-24.**
  Plano que foi executado: receita do tutorial
  (`atmBoundaryLayerInletVelocity`, `...K`, `...Epsilon` na entrada,
  `atmNutkWallFunction` com o mesmo `z0` no solo, `fixedShearStress` no topo com
  `tau` = `u*`^2, `symmetry` nas laterais; lida em `setups.orig/common/0.orig/{U,nut}`).
  Resultado: razao centro/montante 1,002 (10,5 m) e 1,004 (1,5 m), perfil mantido a
  0,5 % em 76 m, com contorno de hipotese e malha grosseira. O criterio de
  aceitacao (0,95 a 1,05) e meu, sem fonte; a aceitacao e decisao do autor. A Fase 7
  ainda deve repetir com os contornos da Fase 5 e comparar com o tutorial.
- Adequacao do solo sem camadas de parede: o centro da primeira celula fica a
  0,5 m (celulas de 1 m) ou mais, bem acima de `z0` = 0,01 m; se a funcao de parede
  rugosa aceita isso **nao foi verificado**.
- Estacao A652: altura do anemometro, rosa dos ventos e velocidade tipica. Em
  `FONTES_A_BUSCAR.md`.

## D30 — entorno vazio

Decisao do autor: sem vizinhanca construida; so as quatro casas, a rua, as
calcadas e os jardins, com o vento chegando livre. Resolve a ressalva de
tipologia da D07: o estudo isola o efeito das quatro casas e **nao representa
o tecido denso de Copacabana**. Os resultados valem para esse quarteirao
isolado, nao para o bairro.

Consequencias (todas de raciocinio proprio, sem fonte):

- A leitura fica limpa: a diferenca entre E0 e E1 a E4 e so efeito das casas.
- O dominio e menor e a malha mais barata que com entorno construido.
- A estacao A652, de vento exposto, combina com vento livre; fica menos
  incoerente do que com entorno denso.
- Deixa de valer a sombra e o abrigo de predios vizinhos: os ganhos de sol e a
  ventilacao ficam **maiores** que num bairro real. Declarar isso em todo
  resultado.

**Aberto:** a rugosidade do terreno a montante, tratada na D31, abaixo.

## D31 — rugosidade a montante: campo com vegetacao baixa

Decisao do autor, 2026-11-23: terreno a montante e **campo com vegetacao
baixa (rugoso)**.

**Valor numerico: provisorio, `z0 = 0,01 m`.** Unica fonte verificada ate
agora:

- Hargreaves, D. M. e Wright, N. G. (2007). *On the use of the k-epsilon model
  in commercial CFD software to model the neutral atmospheric boundary layer.*
  J. Wind Eng. Ind. Aerodyn. 95(5), 355-369. DOI 10.1016/j.jweia.2006.08.002.
- **O que foi lido:** o `README.md` do tutorial
  `verificationAndValidation/atmosphericModels/atmDownstreamDevelopment` do
  v2606, que cita esse artigo (tag HW) e declara a entrada da Tabela 1 do
  artigo: `z0 = 0,01 m`, `Zref = 6 m`, `Uref = 10 m/s`, deslocamento `d = 0`.
  **O artigo em si nao foi aberto.**
- **Limite da fonte:** `0,01 m` e a entrada de um caso de verificacao com
  terreno plano, nao uma classificacao de tipo de terreno. Nao diz que
  "vegetacao baixa" vale `0,01 m`.

**A verificar, antes de fechar:** uma tabela de classes de rugosidade
(Davenport-Wieringa, Wieringa 1992, J. Wind Eng. Ind. Aerodyn. 41-44, 357-368,
DOI 10.1016/0167-6105(92)90434-C; ou EN 1991-1-4). Pela memoria, campo aberto
com grama baixa fica entre 0,01 e 0,05 m, **sem fonte lida**. A existencia do
DOI de Wieringa foi confirmada; o conteudo nao foi aberto (a pagina da editora
so redirecionou). Wikipedia e outros sites de tabelas falharam por erro de
rede ou 404. Os tutoriais `atmFlatTerrain` usam `0,3 m` (precursor) e `0,05 m`
(successor), mas sem justificativa de terreno no que li; nao sustentam nada.

**Consequencia importante do entorno vazio (D30).** O mesmo README cita
Hargreaves e Wright dizendo que, mesmo sem obstaculos, os perfis de velocidade
e turbulencia **decaem ao longo do dominio** vazio, e que sao necessarias
modificacoes para manter a camada limite neutra. Isso afeta diretamente o
estudo: a camada limite que entra pode nao ser a que chega as casas. Sera
tratado na Fase 3 e verificado na Fase 7 com o tutorial `atmDownstreamDevelopment`
(**D32, medida no E0a em D57 e D58; criterio aceito pelo autor**). Citado do README do tutorial; o artigo nao foi lido.

## D96 — acoplamento termico nativo em C++ e ventilacao por fases

**Motivo medido** (rodada `workspace/D93_quadrantes_24h_preparado/`, job
7738668): 147.393 trocas, 162.724 s de relogio contra 12.744 s de CPU do rank 0;
intervalo entre trocas de 1,09 a 1,11 s do inicio ao fim. `waitInterval` do
`externalCoupled` e inteiro em segundos (`externalCoupled.H`, linha 147), entao
o piso de 1 s por troca nao se configura. O modelo de zonas custa cerca de 1 ms
por resolucao em Python. Saida de auditoria: 6,8 GB de JSON.

**Decisao do autor (2026-12-01):** subpasta `microclimaQuarteiraoCpp/` deste
repositorio, nao repositorio independente. Nota: `ORGANIZACAO_PROJETOS.md`,
secao 9.1, so pede repositorio proprio com dois ou mais consumidores; ha um.

**Estrutura:** nucleo em C++ puro, sem OpenFOAM, testavel sozinho; adaptador
fino que e o `functionObject` (leitura dos patches, `reduce`, escrita de `T`).
Contrato de entrada: dicionario `constant/zonasTermicas`, gerado pelo Python a
partir de `caso_quadrantes.json`. As fases 2 a 4 acrescentam secoes; secao
ausente significa fechado e deixa o resultado da fase 1 inalterado.

**Decisao adicional (2026-12-02):** a rede sera generica e configuravel. O
numero de casas/apartamentos, pisos, quadrantes, paredes, lajes, janelas,
portas, escadas e suas dimensoes nao sera fixado no nucleo C++. A Fase 0 passa
a incluir o esquema de configuracao, IDs estaveis, geracao do grafo de nos e
arestas, validacao estrutural e uma familia de casos minimos. O planejamento
completo e os portoes estao em
[`microclimaQuarteiraoCpp/PLANO_VENTILACAO_MULTIZONA.md`](microclimaQuarteiraoCpp/PLANO_VENTILACAO_MULTIZONA.md).

| Fase | Entrega | Portao |
|---|---|---|
| 0 | contrato parametrico e geracao de uma rede generica | casos de uma zona, duas zonas, quatro quadrantes, multiplos pisos e validacao estrutural |
| 1 | modelo de quadrantes em C++, no lugar do callback Python | paridade e medida de tempo (passo a passo em `microclimaQuarteiraoCpp/`) |
| 2 | vazao analitica por janelas; so troca de massa e entalpia na zona, sem fonte nem sumidouro no CFD | analiticos; `Sum(m) = 0`; com `Cd*A = 0` igual a fase 1 |
| 3 | vazao analitica por portas entre quadrantes (escoamento bidirecional) | idem; duas zonas com porta |
| 4 | vazao analitica por escadas entre pavimentos (abertura horizontal) | idem |
| 5 | discutir se as vazoes viram fonte e sumidouro no CFD | decisao do autor, depois das fases 1 a 4 |

As fases 2 a 4 usam uma unica rede de nos de pressao (zonas e exterior), com
conservacao de massa em cada no; so a lei de vazao de cada aresta muda.
Na fase 2 a pressao e a temperatura externas podem ser lidas do CFD sem
perturba-lo, ou vir de Cp analitico; escolha pendente. Mesmo sem fonte no CFD,
o ar que entra altera a entalpia da zona e, por ela, as temperaturas de face
devolvidas ao CFD.

### Referencias tecnicas para a ventilacao por rede multizona

Estas referencias fundamentam as fases 2--4; nao sao ainda parametros adotados
para o caso. A arquitetura comum e representar zonas como nos de pressao e
janelas, portas, frestas e escadas como arestas, resolvendo a conservacao de
massa em cada no:

- **ASHRAE Handbook, Fundamentals, cap. 13 — Multizone Network Airflow and
  Contaminant Transport Modeling:** introduz redes multizona, pressao
  hidrostatica, vento, empuxo e caminhos de fluxo entre zonas.
  <https://handbook.ashrae.org/handbooks/F21/IP/f21_ch13/f21_ch13_ip.aspx>
- **ASHRAE Handbook, Fundamentals, cap. 16 — Ventilation and Infiltration:**
  descreve a lei de potencia `Q = c (Delta p)^n` para frestas e infiltracao,
  limites teoricos do expoente e ensaio de pressurizacao para obter `c` e `n`.
  <https://handbook.ashrae.org/Handbooks/F25/IP/F25_Ch16/F25_Ch16_ip.aspx>
- **EnergyPlus AirflowNetwork, Engineering Reference:** documenta aberturas
  simples e detalhadas, aberturas horizontais, fluxo bidirecional e o criterio
  de convergencia baseado na conservacao de massa.
  <https://bigladdersoftware.com/epx/docs/26-2/engineering-reference/airflownetwork-model.html>
- **NIST CONTAM — Multizone Modeling e User Guide:** referencia pratica para
  infiltracao, portas, janelas, escadas, ventilacao natural e transporte de
  contaminantes em redes de zonas.
  <https://www.nist.gov/el/beed/nist-multizone-modeling>
  <https://nvlpubs.nist.gov/nistpubs/TechnicalNotes/NIST.TN.1887r1.pdf>
- **Wetter, M. (2006), Multizone Airflow Model in Modelica:** apresenta
  orificio, lei de potencia, abertura vertical grande discretizada em altura,
  altura neutra, fluxo reverso e abertura horizontal; compara resultados com
  CONTAM. <https://simulationresearch.lbl.gov/modelica/releases/latest/Resources/Images/Airflow/Multizone/Wetter-airflow-2006.pdf>
- **IEA EBC Annex 23, COMIS — Multizone Air Flow Modelling:** descreve
  algoritmos para frestas, grandes aberturas, portas, escadas e ventilacao
  passiva, incluindo fluxo simultaneo em sentidos opostos.
  <https://annex71.iea-ebc.org/Data/publications/EBC_Annex_23_tsr.pdf>

Aplicacao ao projeto: a fase 2 usara uma ligacao casa--exterior; a fase 3,
ligacoes por portas entre quadrantes; e a fase 4, ligacoes verticais por
escadas. As referencias recomendam tratar grandes aberturas verticais por
segmentos em altura quando o empuxo puder produzir fluxo bidirecional. Elas
tambem deixam claro que `Cd`, area efetiva, expoente de vazamento e pressao
externa precisam de fonte, medicao ou estudo de sensibilidade; nao devem ser
apresentados como propriedades fisicas ja validadas do quarteirao.

**Correcao de uma afirmacao anterior:** as `troca_*.json` guardam so saidas;
as entradas por face (`T.out`, `qr.out`, `qprimaryRad_0.out`) sao sobrescritas.
O oraculo de paridade exige gravar entradas ou rodar o modo sombra.

**Em aberto:** (a) a infiltracao de 1,0 renovacao/h (D76) vira aresta de frestas
ou continua parametro; (b) posicao, dimensoes, `Cd` e fracao de abertura de
janelas, portas e escadas sao hipoteses do autor, **sem fonte** (candidatas em
`FONTES_A_BUSCAR.md`: ASHRAE Fundamentals cap. 16, CONTAM, NBR 15575, NBR
16401, nenhuma lida); (c) quais casas tem escada; (d) nome padrao de
maiusculas entre `microclimaQuarteirao` e o nome do autor.

## D101 — IDs semanticos multizona independentes de malha

**Decisao do autor (consolidada em 2026-12-08):** toda entidade nova da rede
multizona usa IDs hierarquicos em minusculas, com `:` entre a categoria e a
raiz e `/` entre componentes: edificio, apartamento, nivel, zona, superficie
e ligacao. O ID nao codifica ordem de lista, coordenada, face, celula, malha,
patch ou rotulo humano. O contrato aceita qualquer quantidade de edificios,
niveis e zonas, incluindo poroes, sotoes e corredores.

`geometria/identificadores_e4.py` e a fonte executavel unica; o E4 continua
compativel com `zona:a/terreo/sudoeste` e converte `terreo_qN` apenas como
alias legado. A associacao entre ID, grupo SALOME e patch OpenFOAM fica
declarada no manifesto. A regra e verificada por
`geometria/testa_identificadores_e4.py` e documentada em
`sessoes/log_sessao_2026-12-04_padrao_identificadores_semanticos.md`.

## D97 — atribuicao de decisoes com agentes paralelos

**Decisao do autor (2026-12-02):** quando agentes trabalharem em paralelo,
somente o agente integrador atribui o identificador definitivo `DNN` e
consolida a edicao em `DECISOES.md`. Ate essa consolidacao, cada proposta usa
um identificador temporario unico no formato `PENDENTE-<tema>-<slug>`.

**Procedimento:** antes de consolidar, o integrador relê `DECISOES.md` e o
estado do Git, atribui os proximos numeros livres na ordem de integracao,
substitui todas as referencias temporarias e atualiza `infoParaInteligencia` e
o log em `sessoes/` na mesma sessao. Nenhuma referencia permanente pode manter
`PENDENTE-*` depois da consolidacao. A regra operacional unica esta em
[`CLAUDE.md`](CLAUDE.md), na secao "Decisoes com agentes paralelos".

## D98 — quadro unico de coordenacao entre chats

**Decisao do autor (2026-12-02):** o `infoParaInteligencia` da raiz do
repositorio e o local unico e obrigatorio para coordenar chats e agentes. Ele
e lido depois de `CLAUDE.md` e antes de qualquer atividade; o estado de cada
subprojeto continua complementar.

O quadro lista para cada frente o identificador temporario, o estado e os
caminhos canonicos a ler. Decisoes permanecem em `DECISOES.md` e narrativas
com evidencia permanecem em `sessoes/`; o quadro apenas aponta para elas, sem
duplicar seus conteudos. A manutencao e feita no inicio e no encerramento de
cada intervencao, respeitando a consolidacao de IDs da D97.

## D99 — avaliacao do metodo de coordenacao para outros repositorios

**Decisao do autor (2026-12-02):** D97 e D98 sao inicialmente um piloto neste
repositorio. Ao fim do trabalho paralelo da Fase 0 e da interface
SALOME--OpenFOAM, avaliar se o metodo foi eficiente antes de propo-lo como
padrao em cada repositorio.

**Criterios minimos da avaliacao:** nao haver colisao ou perda de decisao;
cada frente poder ser retomada a partir do quadro, dos caminhos apontados e
dos logs; e `DECISOES.md`, os estados de retomada e os logs concordarem. A
eventual padronizacao inter-repositorios exige nova decisao do autor e nao e
estabelecida por esta D99.

## D100 — contrato multizona independente da origem da malha

**Decisao do autor (2026-12-02):** a Fase 0 deve funcionar tanto com a malha
tetraedrica criada no SALOME e importada pelo OpenFOAM quanto com a malha
gerada por `snappyHexMesh`. A origem da malha nao integra a identidade de
zonas, entidades ou arestas.

O adaptador de cada origem produz o mesmo inventario semantico: IDs estaveis,
grupos ou patches, areas medidas e conectividade. O contrato nao pode inferir
topologia pela ordem de faces, celulas ou pontos, nem pelos nomes atuais de
patches. O portao da Fase 0 deve comparar os inventarios de casos equivalentes
e validar cada caminho de malha separadamente, sem alterar os casos CFD
existentes.

## Valores propostos ate agora, sem fonte

**Adotados pelo autor como hipotese de trabalho em 2026-11-23** (D10 a D13 e
D15), mas **nenhum tem referencia verificada.** Uso permitido: construir e testar
a geometria e a malha. Nao citar como "tipico do Rio" em relatorio ate haver
fonte. Onde buscar: `FONTES_A_BUSCAR.md`. Os valores estao em `PLANO.md`,
secao 3. Vieram de conhecimento geral de construcao brasileira e precisam ser
conferidos ou trocados. **D14 ainda nao tem valor nenhum**: refletancia e
emissividade serao definidas na Fase 3, ja com fonte.

| Id | Valor | Estado | O que falta |
|---|---|---|---|
| D10 | Rua de 7,0 m e calcadas de 2,5 m | sem fonte | norma ou lei de parcelamento do solo do municipio |
| D11 | Lote de 12 x 30 m, recuos de 5 m (frente) e 1,0 m (lado oeste; 2,0 m a leste, pela casa de 9 m) | sem fonte; recuo lateral era 1,5 m ate D55 | codigo de obras e parametros urbanisticos do Rio |
| D12 | Casa de 9 x 12 m, 2,8 m de pe-direito, telhado de duas aguas a 30 % | sem fonte | tipologia de referencia |
| D13 | Parede de tijolo furado de 14 cm; vidro simples de 3 mm | sem fonte | propriedades termicas de norma |
| D14 | Refletancia e emissividade de asfalto, concreto, grama, telhado e parede | sem fonte | tabela de normas ou literatura |

## Escolhas de modelagem e verificacao

| Id | Escolha | Referencia | Estado |
|---|---|---|---|
| D20 | Dominio de 5H a montante, 15H a jusante, 5H lateral, 6H acima | COST 732 e AIJ, citados de memoria | **a verificar**; nao abri nenhum dos guias |
| D21 | Ao menos 10 celulas por dimensao da construcao | idem | **a verificar** |
| D22 | Nivel B: CFD externo e balanco de zona unica por casa | argumento proprio, sem fonte externa | sem fonte; superado por D73 somente no sobrado C, que passa a ter duas zonas acopladas |
| D23 | `snappyHexMesh` roda em paralelo neste v2606 | teste proprio: job 7708699, 6 processos, 185.013 celulas, `Mesh OK` (`verificacao/ambiente/`) | verificada |
| D24 | Solvers e modelos de radiacao existem no v2606 | listagem de `$WM_PROJECT_DIR/platforms/.../bin` e `src/`, mais a leitura dos tutoriais | verificada (so existencia; ver `verificacao/ambiente/tutoriais_v2606.md`) |
| D25 | Contagem de celulas da malha mais grosseira | conta propria em `PLANO.md`, secao 7; medida em D49 e D55 | **medida**: 98.065 (E4) contra ~98 mil estimadas (97.837 antes de D55) |
| D26 | Submissao exige `-A ee` | erro `AssocMaxSubmitJobLimit` sem a conta; sucesso com ela | verificada |

## Referencias candidatas, ainda nao lidas

Listadas para nao se perderem; **nao sustentam nada ate serem lidas.**

- Alvares, Stape, Sentelhas, Goncalves, Sparovek (2013). *Koppen's climate
  classification map for Brazil.* Meteorologische Zeitschrift 22(6), 711-728.
  DOI 10.1127/0941-2948/2013/0507. A existencia do artigo foi confirmada pelo
  DOI; **o tipo climatico do Rio nao foi lido nele.**
- ABNT NBR 15220 (desempenho termico de edificacoes) e NBR 15575. Citadas por
  serem as normas brasileiras do tema; conteudo nao consultado.
- COST Action 732 e guia do AIJ para CFD de vento urbano. Conteudo nao consultado.
