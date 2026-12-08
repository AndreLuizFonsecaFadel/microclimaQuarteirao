# Inicio da migracao parametrica e vista isometrica

## Escopo desta sessao

Por autorizacao do autor, foi iniciada a implementacao da arquitetura em que
geometria CAD, malha e contrato termico passam a derivar de uma fonte
parametrica comum. Esta primeira entrega nao altera a D93, nenhuma malha, caso
CFD, lei de vazao ou acoplamento fluidodinamico.

## Vista isometrica transparente

Foi criado `geometria/gera_vista_isometrica_transparente.py`. O script le os
STL existentes de `familias/quarteirao/cenarios/E4/constant/triSurface/`, sem
reproduzir coordenadas, e gera
`geometria/figuras_matplotlib/E4_quatro_casas_transparente.png`.

A vista mostra simultaneamente A, B, C e D com envoltorias transparentes. As
linhas internas mostram a divisao do contrato termico vigente: quatro zonas em
cada piso, e dois pisos para C. Elas sao intencionalmente uma sobreposicao de
inspecao, nao paredes, lajes ou superficies CFD: a geometria D93 atual nao
contem essas divisorias como STL.

O eixo vertical e ampliado tres vezes apenas na projecao para a leitura dos
pavimentos; os eixos continuam rotulados em metros. O script e compativel com
matplotlib 3.0, sem `set_box_aspect`, e passou `python3 -m py_compile`. A
imagem gerada foi conferida como PNG RGBA 1728 x 1173. `git diff --check`
passou.

## Proxima etapa delimitada

A proxima alteracao de codigo sera o manifesto canonico versionado. Ele deve
referenciar os parametros ja existentes, evitar uma segunda copia de dimensoes
e produzir os contratos geometricos/termicos. Antes de usar a Gmsh de cumeeira
plana no modelo termico, o manifesto devera incluir as tres cumeeiras como
entidades e cobrir os 62 patches, sem assumir que telhados tenham somente dois
lados.

## Correcao da legibilidade da vista

Depois da inspecao visual, a primeira variante foi corrigida: o `alpha` unico
da colecao 3D foi substituido por cores RGBA por face (0,012 nas paredes e
0,025 nas coberturas), enquanto as arestas de cada triangulo e o contorno
estrutural externo permanecem opacos. As linhas da subdivisao interna foram
reforcadas e passaram a aparecer nos extremos e no meio de cada pavimento.

A imagem regenerada foi inspecionada. Ela agora permite ver a cruz interna de
zonas, os dois pisos de C e os contornos de todas as casas simultaneamente.
Trata-se de uma projecao de inspecao: nao alterou STL, BREP, malha, D93 ou
qualquer caso CFD. `python3 -m py_compile` e `git diff --check` passaram.

## Revisao solicitada da vista

A imagem passou a ler preferencialmente os STL semanticos da variante SALOME
`snappy_salome_cumeeira1m_v3`, somente para visualizacao. As paredes e
coberturas usam opacidade de 50 %; as diagonais da triangulacao nao sao mais
desenhadas. Permanecem apenas os contornos arquitetonicos voltados ao
observador e as linhas pretas da divisao termica, que sao uma sobreposicao de
inspecao.

As janelas presentes nos STL semanticos sao desenhadas em azul. A fonte possui
cumeeira plana de 1 m em A, B e C, exibida como uma faixa horizontal no topo
da cobertura. Nao ha portas nem escada nos STL, BREP ou configuracao geometrica
atual. Embora o contrato multizona ja aceite esses tipos, sua representacao
visual exigira uma configuracao geometrica com posicao e dimensoes; esta sessao
nao inventou tais dados. A imagem foi novamente inspecionada e a sintaxe do
script e o diff foram verificados.

## Manifesto canonico E4, cumeeira plana e visualizacoes

Foi criado `geometria/gera_manifesto_canonico.py`, cuja saida versionada e
`geometria/manifestos/E4_salome_cumeeira1m.json`. Ele parte da semantica CAD
SALOME ja existente, aponta para `geometria/parametros.json` sem repetir suas
medidas e acrescenta as tres entidades estaveis de cumeeira plana:
`entidade:a/terreo/telhado/cumeeira`,
`entidade:b/terreo/telhado/cumeeira` e
`entidade:c/superior/telhado/cumeeira`.

O manifesto contem 90 entidades e mapeia exatamente 62 patches por
`id_estavel -> grupo_fisico_salome -> patch_openfoam`: 50 de envoltorias das
casas (incluindo as tres cumeeiras) e 12 do contexto CFD. As entidades do
contexto usam o papel termico `dominio_externo`, sem zona conectada; paredes,
janelas, lajes, telhados e interfaces termicas continuam necessariamente
ligadas a zonas. A extensao foi validada pelo validador da Fase 0; o schema
JSON correspondente foi atualizado com as mesmas categorias. Nenhuma area nominal foi introduzida: o extrator mediu na
malha Gmsh 62 patches, e cada cumeeira tem 62 faces e 12 m2.

O teste estrutural `microclimaQuarteiraoCpp/testes/testa_rede_multizona.py`
passou e agora exige essa cobertura, as cumeeiras, a medicao na malha e a
igualdade exata entre o conjunto de patches do manifesto e o da malha, alem da
independencia da ordem da lista de entidades. A repeticao do gerador produziu
JSON identico byte a byte. `git diff --check` e as verificacoes de sintaxe
Python passaram.

Foi gerada a vista isometrica SALOME de 50 % em
`geometria/figuras_matplotlib/E4_salome_isometrica_50.png`, a partir dos STL
semanticos exportados pela variante SALOME de cumeeira plana. O roteiro
reprodutivel ParaView esta em `geometria/paraview_vista_isometrica.py`; ele le
somente esses STL, aplica opacidade 0,5, remove arestas de triangulacao e salva
uma captura isometrica sem alterar qualquer caso OpenFOAM. Nesta maquina,
`pvpython` e `paraview` nao estao no `PATH` padrao. A afirmacao inicial de que
a captura nao poderia ser feita foi incorreta: o repositorio ja documentava o
ParaView 6 em `/nethome/dados/chave/br79/OpenFOAM/paraview6/bin`. A captura foi
entao materializada com `pvpython --opengl-window-backend=OSMesa`, em
`geometria/figuras_paraview/E4_salome_paraview_isometrica_50.png` (PNG RGB,
1920 x 1200). A primeira execucao revelou que `EdgeVisibility` nao pertence a
essa representacao no ParaView 6; o roteiro foi corrigido para usar `Surface`,
que ja omite as arestas de triangulacao. A imagem final foi inspecionada.

## Roteiro de captura CAD direta no SALOME

Foi criado `geometria/visualiza_brep_salome.py`. Diferentemente da imagem
Matplotlib, ele usa diretamente o modulo GEOM do SALOME: importa o BREP
`workspace/alternativa_salome_tetra_D93/geometria_d93_janelas_v2.brep`, exibe
suas arestas CAD, aplica cor azul e transparencia `0.5`, posiciona a camera a
partir da caixa envolvente e grava a area central da vista em
`geometria/figuras_salome/E4_brep_cumeeira1m_isometrica_50.png`.

O teste somente-leitura em `salome start -t` confirmou a importacao no SALOME
9.14: o BREP possui 1 solido e 73 faces. O mesmo processo nao conseguiu
materializar a captura: `salome start -g` encerrou sem disponibilizar uma
sessao GUI/OpenGL utilizavel neste ambiente. Portanto nao foi criada nem
alegada uma imagem SALOME. Em uma sessao com desktop, a execucao batch e:

```
/nethome/dados/chave/br79/OpenFOAM/SALOME-9.14.0/salome start -g \\
  geometria/visualiza_brep_salome.py
```

O script tambem aceita `SALOME_BREP` e `SALOME_PNG` para substituir a entrada
e a saida sem editar o fonte. `SALOME_VALIDAR_APENAS=1` permite testar a
importacao no modo TUI, e retornou com sucesso. Ele nao modifica BREP, grupos
fisicos, malha, D93 ou qualquer caso CFD. `python3 -m py_compile` e `git
diff --check` passaram.

## Diagnostico do backend grafico SALOME

A causa da ausencia do PNG foi verificada, sem alterar a geometria. O
`DISPLAY` herdado era `10.228.88.99:0`; a porta X11 correspondente nao esta
acessivel e a lista de autorizacoes X11 nao contem essa tela. Existe um proxy
X11 local em `localhost:10`, mas ele responde `MoTTY X11 proxy: Unsupported
authorisation protocol`, portanto tambem nao aceita a conexao deste processo.

Como alternativa sem X, foram testados os plugins Qt `offscreen` e `minimal`,
ambos com `LIBGL_ALWAYS_SOFTWARE=1` e, no segundo teste, com
`QT_OPENGL=software`. O `QOffscreenSurface` foi criado, mas
`QOpenGLContext.create()` retornou falso nos dois casos. A instalacao contem
`libOSMesa`, mas isso nao basta para o visualizador OCC do SALOME criar o
contexto Qt/OpenGL nesses backends. Tambem nao ha `Xvfb`, `xvfb-run`, VirtualGL
ou servidor X local disponivel.

Para materializar a captura CAD, a opcao mais curta e abrir uma conexao nova
com encaminhamento X11 confiavel (por exemplo, `ssh -Y`) e confirmar, antes de
rodar SALOME, que `xset -q` funciona e que `DISPLAY` aponta para a tela criada
por essa mesma conexao. A seguir, executar o comando batch ja registrado. A
alternativa para execucao sem desktop requer o administrador disponibilizar
Xvfb, ou outro servidor X com OpenGL/Mesa, e nao deve ser improvisada dentro
do repositorio.

## Decisao operacional de visualizacao

Por orientacao do autor, ParaView e o backend OSMesa passam a ser a unica via
de geracao de imagens e videos neste ambiente. SALOME permanece a fonte CAD
para BREP, geometria e grupos fisicos; o visualizador GEOM/OCC nao sera usado
para capturas enquanto depender de X11/GL valido. A referencia executavel para
vistas e `geometria/paraview_vista_isometrica.py`, chamada pelo `pvpython` com
`--opengl-window-backend=OSMesa`. Esta decisao nao altera os artefatos CAD,
malhas ou casos CFD.

## Configuracao interna parametrica da casa C

Foi criada a fonte `geometria/arquitetura_e4.json`. Ela conserva o envelope
externo E4 (`altera_envelope_externo: false`) e referencia, sem duplicar,
`parametros.json`, `janelas_piloto.json` e o contrato semantico SALOME. A casa
C passa a ter dois pisos, quatro zonas por piso, quatro segmentos de parede
interna por piso, duas portas internas por piso, quatro lajes entre pisos e
uma escada entre as zonas sudoeste. As zonas usam os IDs estaveis que ja
existiam no contrato E4.

`geometria/valida_arquitetura_e4.py` verifica a cobertura exata da planta de
9 x 12 m pelas quatro zonas, ausencia de sobreposicao, cotas dos pisos e laje,
conectividade de paredes/portas/escada e a proibicao de alterar envelope,
patches ou grupos fisicos nesta etapa. O validador produz 17 entidades
termicas internas sem vinculo de malha e sem papel ventilatorio. O gerador
`geometria/gera_manifesto_canonico.py` as incorpora ao manifesto: ele passou
de 90 para 107 entidades, mantendo exatamente 62 patches.

O novo teste `geometria/testa_arquitetura_e4.py`, o teste estrutural da Fase 0
e as verificacoes de sintaxe passaram. Portas de 0,8 x 2,1 m e a escada de
1,0 x 4,0 m sao hipoteses editaveis, sem fonte; paredes internas ainda sao
planos sem espessura. Nao foi criada decisao DNN, BREP, malha ou caso CFD. A
proxima frente CAD deve materializar esses elementos a partir dessa fonte,
depois de confirmar ou substituir as hipoteses dimensionais.

## Vista ParaView da configuracao interna da casa C

Foi criado `geometria/paraview_vista_arquitetura_e4.py`, uma vista de leitura
em ParaView 6/OSMesa. Ele le os STL externos da variante SALOME de cumeeira
plana e `arquitetura_e4.json`; as casas ficam com opacidade 0,5. As paredes e
lajes internas sao contornos cinza-escuros, os vaos de porta sao laranja e a
escada e vermelha. As linhas sao entidades visuais derivadas do contrato: nao
constituem BREP, STL, grupo fisico, patch OpenFOAM nem abertura de ventilacao.

A captura foi gerada por:

```
unset DISPLAY
/nethome/dados/chave/br79/OpenFOAM/paraview6/bin/pvpython \\
  --opengl-window-backend=OSMesa geometria/paraview_vista_arquitetura_e4.py
```

O resultado e `geometria/figuras_paraview/E4_arquitetura_C_isometrica_50.png`
(PNG RGB de 1920 x 1200), inspecionado visualmente: mostra as quatro casas e
o interior de C atraves do envelope translúcido. `python3 -m py_compile
geometria/paraview_vista_arquitetura_e4.py`,
`python3 geometria/testa_arquitetura_e4.py` e `git diff --check` passaram.
Nenhum BREP, malha, patch ou caso CFD foi alterado.

## Vista ParaView com entorno sem papel termico interno

A primeira versao da vista restringia a entrada a `casa_*.stl`; essa selecao
omitia rua, calcadas, garagens e terreno. O roteiro foi corrigido: preserva os
STL semanticos SALOME das casas, agora com janelas azuis, e adiciona os STL da
geometria E4 para rua, calcada, garagens e terreno. Estes ultimos aparecem em
tons de cinza porque nao possuem papel no contrato termico interno atual. A
camera usa o quarteirao (casas, rua, calcadas e garagens), nao o limite total
do terreno, para evitar uma vista inutilmente distante.

Ha uma lacuna de origem a fechar na materializacao CAD: o diretorio SALOME
atual contem somente os STL das casas; rua, calcadas, garagens e terreno ainda
vem de `familias/quarteirao/cenarios/E4/constant/triSurface/`. A vista deixa
isso explicito e nao deve ser tomada como uma unica exportacao SALOME. O
proximo manifesto comum deve vincular tambem essas entidades externas aos seus
grupos fisicos e patches, mesmo quando seu papel termico interno for `nenhum`.
O roteiro executou com OSMesa, a imagem foi inspecionada, o teste estrutural da
arquitetura e `git diff --check` passaram. Nenhuma malha ou caso CFD mudou.

## Portas completas e pipeline obrigatorio do contrato E4

A auditoria da configuracao revelou uma inconsistência: havia duas portas por
piso, mas quatro interfaces entre as zonas, e os pares de zonas declarados em
alguns segmentos nao correspondiam a sua posicao. Em particular, a zona
nordeste nao possuia rota por portas. A fonte passou a declarar quatro portas
por piso, uma em cada interface: sudoeste--sudeste, noroeste--nordeste,
sudoeste--noroeste e sudeste--nordeste. Sao oito portas internas no total,
todas de 0,8 x 2,1 m, ainda hipoteses parametrizaveis sem lei de vazao nesta
fase.

O validador agora exige que cada porta caiba no segmento da parede que separa
as duas zonas declaradas, impede duplicacao de interface e falha se qualquer
parede interna ficar sem porta ou se uma zona ficar sem rota interna. O teste
inclui mutacao que remove uma porta e deve falhar. Com as portas, o contrato
interno possui 21 entidades: oito paredes, oito portas, quatro lajes e uma
escada. O manifesto regenerado tem 111 entidades e continua com exatamente 62
vinculos de patch. Ele ja continha as doze entidades externas (cinco fronteiras
do dominio, terreno, quatro garagens, calcada e rua); o gerador agora tambem
declara explicitamente a fonte geometrica E4 do entorno.

Foi adicionado `geometria/atualiza_contrato_e4.py`. Este e o pipeline a usar
apos toda mudanca em `arquitetura_e4.json` ou nos validadores do contrato:
valida a fonte, regenera o manifesto, roda o teste estrutural e obriga a
regeneracao da vista isometrica com ParaView/OSMesa. Ele falha se `pvpython`
nao estiver disponivel; `PVPYTHON` permite informar outro executavel. A
execucao nesta sessao passou, atualizando
`geometria/figuras_paraview/E4_arquitetura_C_isometrica_50.png` (PNG RGB,
1920 x 1200); `git diff --check` tambem passou. Nao houve alteracao de BREP,
malha, patch ou caso CFD.

## Nucleo parametrico reutilizavel nas quatro casas

O contrato foi promovido para `arquitetura-parametrica-0.2`. O validador nao
possui mais regra especial para casa C, quatro zonas ou dois pisos: percorre a
lista declarada de edificios, apartamentos e pisos, deduz as interfaces entre
retangulos adjacentes e verifica as paredes, portas e componentes verticais.
Um piso pode ter qualquer quantidade positiva de zonas que cubra a planta; um
edificio pode ter qualquer quantidade declarada de pisos e apartamentos.

Como prova intermediaria, foi criada e validada uma instancia terrea A pela
mesma rotina antes de ela entrar na configuracao real. O teste estrutural
tambem cria em memoria uma casa terrea adicional `X`; ela e aceita sem regra
por nome. Depois dessa prova, A, B e D foram declaradas no contrato real como
casas terreas com quatro zonas, quatro paredes internas e quatro portas cada.
C conserva dois pisos, oito paredes, oito portas, quatro lajes e uma escada.
O contrato E4 completo possui agora 45 componentes internos: 20 paredes, 20
portas, quatro lajes e uma escada.

`paraview_vista_arquitetura_e4.py` tambem foi generalizado: itera todos os
edificios declarados e posiciona a arquitetura interna a partir de
`referencia_envelope`, sem escolher C. A vista isometrica atualizada mostra os
interiores das quatro casas. O manifesto regenerado tem 135 entidades e
mantem os 62 vinculos de patch externos. Passaram `py_compile`, a validacao da
arquitetura, o gerador do manifesto, o teste estrutural, o teste da Fase 0 em
`microclimaQuarteiraoCpp/testes/testa_rede_multizona.py` e `git diff --check`.
Nao foram alterados BREP, malha, grupos fisicos, patches ou casos CFD.
