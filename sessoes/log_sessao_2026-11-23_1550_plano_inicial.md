# Sessao — definicao do plano do projeto

Data: 2026-11-23

## Pedido

Comecar um novo projeto no workspace v2606. A ideia inicial foi o piloto
`pitzDaily`; durante a conversa o escopo mudou para um estudo de microclima.

## Conversa e decisoes

- Lido o padrao global de organizacao e o estado do `br79-hpc-docs`. O workspace
  `br79-v2606` estava vazio e nao era repositorio Git.
- O autor definiu a ordem de trabalho: geometria, malha, parametros fisicos,
  modelo, condicoes de contorno, condicoes iniciais.
- O autor trocou o escopo: analisar o impacto de quatro casas construidas em
  etapas (1 terrea, +1 terrea, +1 sobrado, +1 terrea) num quarteirao vazio de
  uma cidade pequena, em vento, radiacao e temperatura.
- O autor acrescentou que quer a **temperatura interna das casas**. Foram
  comparados tres niveis de modelagem; ficou recomendado o nivel B (CFD externo
  mais balanco de zona unica por casa).
- O autor delegou as sugestoes de planta, ruas, calcadas e jardins. As casas
  ficam duas a duas em lados opostos da rua, com jardins.
- Combinado: sem formularios de perguntas; o autor conduz a conversa.
- Foi incluido o cenario E0 (vazio) como referencia, e a divisao em Fase A
  (vento isotermico) e Fase B (termica com radiacao).

## Ferramenta de malha e malha mais grosseira

- A verificacao do `snappyHexMesh` em paralelo, citada no plano, era premissa
  nao perguntada: o plano gera STL por superficie e o telhado de duas aguas nao
  sai de `blockMesh` puro. O autor aceitou comecar por essa proposta e avisou
  que vai explorar tambem SALOME e `blockMesh`. Anotado como decisao em aberto.
- O autor pediu a malha mais grosseira possivel e a contagem de celulas. A
  estimativa de mao esta em `PLANO.md`, secao 7: teste de 2 m com cerca de 13
  mil celulas, mais grosseira defensavel de 1 m com cerca de 98 mil, media de
  0,5 m com cerca de 780 mil. Calculada por um script descartavel, sem
  `checkMesh`; nao e medicao.

## Verificacao do ambiente v2606 (Fase 0, passo 1)

- Ativado o ambiente e conferidos binarios, solvers e bibliotecas de radiacao e
  atmosfera. Achado: `foamRun` e `buoyantFoam` nao existem no v2606; os solvers
  de empuxo sao `buoyantSimpleFoam` e `buoyantPimpleFoam`.
- Erro: `source ativar_v2606.sh | tail` perdeu o ambiente (subshell do pipe).
- Erro: `sbatch` rejeitado com `AssocMaxSubmitJobLimit`. Causa: conta padrao
  `none`. Corrigido com `#SBATCH -A ee`.
- Erro: `dirname $0` no script quebra no Slurm, que copia o script para o
  spool. Corrigido derivando a raiz do diretorio do caso de teste.
- Erro: `set -u` quebra o `etc/bashrc` do OpenFOAM. Removido.
- Teste de `snappyHexMesh` em paralelo (job 7708699, `cpu_short`, 6 processos,
  tutorial `windAroundBuildings`): `surfaceFeatureExtract`, `blockMesh`,
  `decomposePar`, `snappyHexMesh -parallel`, `reconstructParMesh` e
  `checkMesh` com rc=0; 185.013 celulas, `Mesh OK`, 22 s de parede.
- Fatos consolidados em `infoParaInteligencia`.
- Leitura dos tutoriais, a pedido do autor: dicionarios e scripts de
  `windAroundBuildings`, `simpleCarSolarPanel`, `externalSolarLoad`, trecho de
  `turbineSiting` e README de `atmDownstreamDevelopment`. Resumo em
  `verificacao/ambiente/tutoriais_v2606.md`. Achados principais: o
  `windAroundBuildings` usa entrada uniforme (nao atmosferica) e deixa
  `addLayers` desligado; o `simpleCarSolarPanel` e laminar e com parede
  `zeroGradient`; o `externalSolarLoad` e o analogo de uma casa sobre o solo, com
  solido e chao em CHT, mas com propriedades de metal e transiente de 18000 s.
  Nenhum solver de tutorial foi executado.
- O autor questionou a utilidade dos tutoriais. Conclusao registrada: servem
  como referencia de sintaxe e, no caso do `atmDownstreamDevelopment`, como
  validacao da Fase 7; nao como base do projeto. O texto anterior chamava o
  `externalSolarLoad` de "analogo mais proximo" de uma casa, e foi corrigido para
  "parecido em estrutura, nao em fisica".

## Cidade: Rio de Janeiro

O autor escolheu o Rio e exigiu referencia para toda decisao. Foi criado o
`DECISOES.md`. O catalogo do INMET (`apitempo.inmet.gov.br/estacoes/T`), lido por
`web_fetch`, confirmou quatro estacoes automaticas operantes no municipio:
A652 Forte de Copacabana, A636 Jacarepagua, A621 Vila Militar e A602 Marambaia,
com coordenadas e altitudes registradas. Dados horarios nao foram obtidos: o
shell nao tem rede externa e o endpoint horario devolveu resposta vazia numa
tentativa. A Wikipedia falhou por erro de rede. O tipo climatico (Koppen) nao
foi lido no artigo de Alvares et al. (2013); so a existencia do DOI foi
confirmada. Valores de rua, lote e casa do plano continuam sem fonte e estao
marcados assim no `DECISOES.md`.

O autor definiu o bairro: Copacabana, estacao A652 (D07). Ressalvas anotadas:
estacao na ponta da orla (vento exposto) e bairro denso, diferente da tipologia
de casas terreas do estudo; ambas sem fonte.

Entorno decidido pelo autor: vazio, vento livre (D30). O estudo isola o efeito
das quatro casas; sol e ventilacao ficam maiores que num bairro real.

Terreno a montante: campo de vegetacao baixa (D31); `z0 = 0,01 m` provisorio, do
README do tutorial `atmDownstreamDevelopment` (Hargreaves e Wright, 2007). Tabela
de classes (Wieringa 1992) nao aberta. O mesmo README aponta decaimento do perfil
em dominio vazio (D32, aberto).

O autor mandou adotar minhas dimensoes (rua, calcada, lote, casa, parede) e a
disposicao como hipotese de trabalho (D10 a D13, D15) e anotar as fontes para
buscar depois: `FONTES_A_BUSCAR.md`, com titulos de memoria, **nenhum lido**.

Metricas decididas (D40): temperatura interna da casa e conforto a 1,5 m (vento e
temperatura). Etapas (D41): E0a terreno com vegetacao, E0b com rua e calcadas,
depois casa a casa. E0a serve de base de verificacao do perfil de vento e do
solo. Em aberto: se "conforto" usa so vento e temperatura do ar ou um indice.

## Artefatos

- `FONTES_A_BUSCAR.md`
- `DECISOES.md`: registro de decisoes, referencias e seu estado.

- Repositorio local `microclimaQuarteirao/`, branch `main`, sem remoto.
- `PLANO.md`, `infoParaInteligencia`, `README.md`, `CLAUDE.md`, `AGENTS.md`,
  `.gitignore`.
- `verificacao/ambiente/verifica_snappy_paralelo.slurm`; o caso de teste fica
  em `workspace/verificacao_snappy/` (ignorado pelo Git).

## Nao feito

- Nenhum commit foi criado.
- Execucao dos tutoriais de radiacao foi descartada por decisao do autor: eles
  nao tem a nossa fisica e o custo que importa e o da nossa malha.
- `projeto.json`, `schemas/`, `componentes.lock.json` e catalogo inicial.
- Questoes em aberto estao na secao 6 de `PLANO.md`.

## Geometria E0a e E0b (Fase 1)

Pedido: criar o `case.foam` para ver a geometria; o solo tera espessura? O autor
mandou planejar antes e depois "Comece". Assumidas as tres sugestoes (D42 a D44).

- Criados `geometria/parametros.json` e `geometria/gera_geometria.py`; gerados
  E0a e E0b em `familias/quarteirao/cenarios/`.
- Erro 1: `blockMesh` rc=1 por falta de `;` depois de `object` no cabecalho do
  `controlDict` gerado. Corrigido no gerador.
- Erro 2: `checkMesh` rc=1 por falta de `system/fvSchemes`. O gerador passou a
  criar `fvSchemes` e `fvSolution` minimos.
- Resultado: `blockMesh` e `checkMesh` OK nos dois (2639 celulas, caixa
  -52 -76 0 a 52 156 56); `surfaceCheck` sem triangulos ilegais, superficie
  aberta (esperado). Areas conferem com o dominio (24.128 m2).
- `surfaceCheck` deixou `.obj` e `.vtp` em `triSurface/`; removidos.
- `.gitignore`: ignora STL e `constant/polyMesh` dos cenarios.
- Registrados em `DECISOES.md`: D33, D40b, D42 a D45.

Falta: autor ver os STL e o `case.foam` no ParaView e aprovar; casas E1 a E4;
confirmar a definicao de conforto; primeiro commit (so quando pedido).

## Vistas isometricas de E0a e E0b

Pedido: views isometricos da geometria no padrao do br79-13, com todos os
componentes. Padrao achado por `git grep` em br79-13:
`mobo/geometria/desenhoEntrada/gera_duto_pescoco_ganso_stl.py`, funcao
`figura()` (isometrica com projecoes nas paredes) e, para video,
`geraVideo/infoParaInteligencia`.

- Criado `geometria/gera_vistas.py`; gera 8 arquivos em `geometria/figuras/`
  (`E0a|E0b` x `dominio|quarteirao` x png|pdf).
- Erros resolvidos: linhas (quarteirao, lotes, vento) sumiam sob as superficies
  (zorder alto nas linhas e rotulos; `quiver` trocado por linhas); matplotlib 3.0
  desenha caixa cubica, entao a proporcao real vem de um fator em `get_proj`;
  emendas entre triangulos escondidas com borda da cor da face; figura pequena
  e com muito branco corrigida por posicao do eixo e da legenda.
- Decisao: sem projecoes nas paredes (a folha plana as degenera em linhas).
- Limite: no recorte as areas da legenda sao do dominio inteiro.
- O autor aprovou E0a e E0b e aceitou D40b (conforto).

## Casas A a D (E1 a E4) e suas vistas

Pedido: construir as casas individualmente para analise; vistas isometricas de
cada casa e do dominio em cada fase (1, 2, 3 e 4 casas).

- `parametros.json` ganhou os parametros das casas e o bloco `casas`.
  `gera_geometria.py` ganhou `CASAS_POR_CENARIO`, `casa_geometria`,
  `superficies_casa`, normais calculadas dos vertices (antes fixas em +z), solo
  com buracos na pegada e material proprio na garagem, conferencia de area e de
  volume por casa. Rodados os 6 cenarios: tudo OK (ver `DECISOES.md`, D46 e D47).
- Verificacao independente no v2606: `surfaceCheck` de A e C (3 STL
  concatenados em `/tmp`, apagados depois): fechada, 1 zona consistente.
  `checkMesh` de E4 OK.
- Erro: nas vistas, a casa isolada sumia. No matplotlib 3.0 a ordem entre
  colecoes 3D vem da profundidade minima e ignora `zorder`, entao a folha de solo
  cobria a casa. Resolvido com a subclasse `Fundo` (solo sempre primeiro).
- Ajustes visuais: recorte do quarteirao de folga 18 para 8 m (casas maiores na
  imagem; **muda tambem as figuras ja aprovadas de E0a e E0b**, so o zoom);
  casas B e D com camera espelhada (azimute 122) porque a camera padrao mostra
  o fundo e esconde a garagem; tracado do lote cortado na janela.
- Erro meu de processo: patchei `gera_vistas.py` uma vez com script Python em vez
  de `edit`; as demais mudancas foram por `edit`.
- Artefatos em `geometria/figuras/`: `E1..E4_{dominio,quarteirao}_iso` e
  `casa_{A,B,C,D}_iso` (png e pdf), mais as de E0a e E0b regeneradas.
- Registrados em `DECISOES.md`: D46, D47 e a aceitacao de D40b.

Falta: autor analisar as casas e aprovar ou ajustar os valores (todos sem fonte);
Fase 2 (malha); primeiro commit (so quando pedido).

## Vistas no ParaView (D48)

Pedido: obter as vistas das casas e dos dominios no ParaView, substituindo as de
matplotlib, com mesma distancia, angulos e zooms.

- Investigacao: `pvpython` nao esta no PATH. O ParaView 5.13.3 do modulo
  (`/netprodapps/prod_apps/ParaView/5.13.3/ParaView-5.13.3/bin`) usa EGL e
  segfalta neste no (`swrast_dri.so` ausente). O `paraview6` do br79-13 com
  `--opengl-window-backend=OSMesa` e `unset DISPLAY` renderiza limpo (6.0.0).
- Criados `geometria/gera_vistas_paraview.py` e `gera_vistas_paraview.sh`: STL por
  `STLReader`, solo recortado por `Clip` (box), linhas tracejadas por
  `ProgrammableSource`, rotulos e legenda em `Text` posicionado por projecao
  (`vtkCoordinate`), eixos por `DataAxesGrid`, camera calculada para o recorte
  caber no quadro (perspectiva 30 graus). 32 arquivos em `geometria/figuras/`,
  ~40 s no total.
- Erros resolvidos: `sum`/`min`/`max` do `__main__` do pvpython sao os de
  `numpy_interface.algorithms` e quebram com escalares (usei `builtins`);
  `view.Render()` nao existe, e `Render(view)`; `SaveScreenshot` nao grava PDF
  (`ExportView` gravou 4 MB por figura, entao o PDF virou PNG embrulhado por
  `convert`, ~90 KB); cores ficaram escuras com a luz padrao (ambient 0,5 e
  diffuse 0,6); garagem brigava com o solo em z = 0 (subida de 3 cm so na imagem);
  segfault no desmonte do ParaView (script sai por `os._exit`).
- `gera_vistas.py` virou legado e grava em `geometria/figuras_matplotlib/`.
- Erro meu de processo: algumas edicoes do `gera_vistas_paraview.py` foram feitas
  por script Python e `sed` em vez de `edit`.
- Conferidas visualmente: E0a quarteirao, E2 dominio, E4 dominio e quarteirao,
  casas A, B e C. As figuras de matplotlib foram sobrescritas (nao havia commit).
- Diferencas inevitaveis (iluminacao, perspectiva, eixos) em `DECISOES.md`, D48.

Falta (ao fim da Fase 1): autor aprovar as figuras e as casas; primeiro commit
(so quando pedido).

## Fase 2 — malha grosseira dos seis cenarios

Pedido: criar os casos com os dominios combinados e malha grosseira. Respostas do
autor ao plano: (1) dominios combinados = os 6 cenarios acumulados; (2) solo de
1 m (D33) fora desta malha, so o ar; (3) aceita 1 m junto as casas como
"grosseira". O "sim" a (3) foi ambiguo quanto a uma malha extra de 2 m: assumi
1 m como oficial e **nao gerei a de 2 m**.

- Criados em `malha/`: `parametros_malha.json`, `gera_malha.py`, `malha.slurm`,
  `submete_malha.sh`, `confere_malha.py`, `gera_vistas_malha_paraview.{py,sh}`.
  Em `geometria/gera_geometria.py` o patch de fundo do `blockMesh` passou de
  `solo` para `terreno_grama`.
- Resultado medido: ver tabela em `DECISOES.md` (D49 a D53). Celulas: 99.925
  (E0a, E0b), 99.493, 99.061, 98.269, 97.837 (E4). Uma falha de `checkMesh`
  (`Concave cells`, ate no E0a).
- Erros e solucoes:
  - `set -e` antes do `source ativar_v2606.sh` matou o primeiro job em silencio
    (o `source` devolve status nao nulo): `set -e` depois do `source`.
  - `setToFace` nao existe no v2606: `faceToFace`.
  - `createPatch constructFrom patches (solo)` duplicou faces e gerou 355 baffles:
    fundo ja nasce `terreno_grama` no `blockMesh`.
  - Empate rua/calcada em 3,5 m duplicou 48 faces no E0b: folga de `1e-3`.
  - Comparar coordenada exata entre cenarios acusava falsa diferenca (snap move
    pontos ate 6 cm): comparacao em grade de 0,5 m.
  - Vistas no ParaView 6: `ColorBy(rep, None)` falha (usei `ColorArrayName`);
    posicao de texto e normalizada, nao em pixel; o primeiro `Render` reenquadra
    a camera e descartava `CameraParallelScale` (corte do dominio saia pequeno):
    `Render` antes de fixar a camera.
- Vistas: 18 PNG e 18 PDF em `malha/figuras/` (`<E>_malha_corte_x_dominio`,
  `_corte_x_quarteirao`, `_planta_quarteirao`), geradas por
  `malha/gera_vistas_malha_paraview.sh`; conferidos visualmente o E4 (3 vistas).
  Os demais cenarios nao foram abertos um a um.
- Erro meu de processo: reescrevi `escreve_toposet` em `gera_malha.py` e
  `confere_malha.py` por heredoc Python, e uma vez usei `sed -i` e um `cat >>`
  vazio, em vez de `edit`. O `cat >>` nao alterou conteudo.
- Estimativa de `PLANO.md` secao 7 (~98 mil) contra o medido no E4 (97.837).

- Refino de aresta contra as 96 celulas reentrantes do E4 (D54): `gera_malha.py`
  ganhou `--arestas` e `--destino`; 3 variantes em `workspace/arestas/` (ignorado
  pelo Git), cada uma por `sbatch --wrap` (~1 min). Medidas e tabela em
  `DECISOES.md`, secao D54. Resultado: v1 (nivel 3) 96 -> 20 reentrantes, mas angulo
  concavo de face 79,5 graus; v2 (nivel 4) 556 fracas, 41,5 de nao ortogonalidade,
  +15 % de celulas. Nao promovido.
- Opcao escolhida pelo autor: alinhar a geometria a grade (D55). Dois parametros em
  `geometria/parametros.json`: `recuo_lateral_m` 1,5 -> 1,0 e `espessura_laje_m`
  0,3 -> 0,2. Testado antes num clone (`workspace/alinha/P1/`, job 7709019: copiei
  `geometria/` e `malha/` e editei os parametros so la), depois aplicado: `gera_geometria.py`,
  `gera_malha.py`, `submete_malha.sh` nos 6 cenarios (jobs 7709021 a 7709026),
  `confere_malha.py`, `checkMesh -writeSets` em E1 a E4 mais `analisa_concave.py`
  (0 reentrantes, 0 celulas de nivel 3 marcadas), vistas do ParaView refeitas
  (geometria e malha). Atualizadas as tabelas de D46, D47, D11, D25 e `PLANO.md`.
  Resultado e aviso novo (2 arestas curtas na cumeeira) em `DECISOES.md`, D55.
  Os sets e `postProcessing/` das verificacoes foram apagados dos cenarios.
- Erros: classificacao das variantes falhou uma vez por erro de sintaxe do meu `sed`
  com `\;` no pipe (nao do script). Meu erro de texto: citei D45 (dominio) como se
  fosse a decisao a mudar; era D46 e D47. Desvio de processo: usei `sed` para renomear
  `alla_mesh` para `texto_allmesh` e acrescentar `import shutil` em `gera_malha.py`,
  e heredocs Python para ler pontos e conferir `geometria.json`; deveria ter sido
  `edit` ou script versionado.

- Corte das vistas em x = -6 m cai num plano de faces da grade (linhas obliquas
  sao artefato); mover para x = -5,5 m foi oferecido e nao respondido.
- Fase 3 (D56): autor pediu partir de velocidade e direcao adotadas por hipotese.
  Li D31, D32 e o tutorial `atmDownstreamDevelopment` (README, `ABLConditions`,
  `transportProperties`, `0.orig/{U,nut}`). Criei `fisica/parametros_fisicos.json`
  e `fisica/perfil_vento.py` (gera `fisica/perfil_referencia.json`). Resultado:
  `u*` 0,1737 m/s, `k` 0,1006, U(1,5 m)/`Uref` 0,726. Conferencia: a formula de
  `u*` com os parametros do tutorial reproduz o `tau` dele (0,3907966 contra
  0,390796574). Valores de vento sao hipotese do autor, sem fonte. D56 registrada;
  atualizados `PLANO.md`, `FONTES_A_BUSCAR.md` e `infoParaInteligencia`.
- Erro: a primeira tentativa de criar `fisica/` falhou porque o diretorio nao
  existia (faltou `mkdir`); nada foi gravado, refeito em seguida.
- Fase 4 (D57), a pedido "implemente com suas sugestoes e documente". Li do tutorial
  `atmDownstreamDevelopment`: `fvSchemes`, `fvSolution`, `controlDict`,
  `turbulenceProperties`, `0.orig/{k,epsilon}`. Criei `modelo/system/{controlDict,
  fvSchemes,fvSolution}`, `modelo/aplica_modelo.py` (gera `constant/*` de
  `fisica/parametros_fisicos.json`, `sigmaEps` = 1,1111 calculado; `--conferir`) e
  `modelo/le_sondas.py`; apliquei aos 6 cenarios (`--conferir`: 0 defasados).
- Teste de fumaca em `workspace/smoke_modelo/` (ignorado; contorno descartavel
  escrito por mim, `roda.sh`, jobs 7709045 e 7709046 para os dicionarios finais; antes
  7709028 a 7709036 e 7709043/44 cancelado). Erros e acertos, em ordem:
  1. `symmetry` falhou: `oeste` e `leste` sao `type patch`.
  2. `createPatch` com nome existente nao troca o tipo (so move faces).
  3. `changeDictionary -constant` com `dictionaryReplacement` nao achou nada; a chave de
     topo tem de ser `boundary`. Funcionou.
  4. Sonda a y = -60 m caia em celulas de 2 m e deu 0,79 do esperado a 1,5 m (artefato
     de interpolacao ate a parede); movida para y = -40 m e rodei de novo.
  5. Meu `residualControl` (U 1e-5) nunca dispararia: residuos estacionam num piso
     enquanto as sondas ja estao estaveis em ~200 iteracoes. Removido; `endTime` 3000
     para 2000; criterio = deriva das sondas. Cancelei dois jobs para repetir com os
     dicionarios finais.
  Resultado: E0a e E4 rodam 2000 iteracoes sem `bounding`; D32 no E0a: razao
  centro/montante 1,002 (10,5 m) e 1,004 (1,5 m). Detalhe em `DECISOES.md`, D57.
- Desvio de processo: o `roda.sh` descartavel usa `sed -i` na copia do `controlDict`
  dentro de `workspace/`; nenhum arquivo versionado foi editado por `sed`.

## Fase 5: contornos (2026-11-24)

Perguntas do autor e respostas: por que `symmetry` nas laterais (paralelas ao vento,
sem atrito; `slip` nao testado); como estava definido (`type patch` no `boundary`);
tipos de celula do E4 (93.927 hexaedros, 80 prismas, 4.058 poliedros; fluxo por face, nao
exige conformidade; `blockMesh` puro nao faz transicao 1:2); notacao D53/D54; rugosidade
(z0 controla o atrito do solo; grama tem z0 0,01 m, D31); criterio D32 e meu.
Decisoes do autor: faixa de +-5 % de D32 aceita; rugosidade lisa para rua, calcada,
garagem, paredes e telhados agora; sensibilidade (z0 0,001 e 0,05 m na rua) na Fase 7.

Feito:
- `malha/gera_malha.py` passou a gerar `system/changeDictionaryDict` (`oeste` e `leste`
  `symmetry`) e `changeDictionary -constant` no `Allmesh`; malha dos 6 refeita por
  `malha/submete_malha.sh` (jobs 7709176 a 7709181). Contagens de celulas iguais; pontos
  do E4 diferem em ate 0,46 mm e o `Concave cells` foi de 3621 para 3556 (ruido).
- `contorno/gera_contorno.py` (novo): `0.orig/{U,p,k,epsilon,nut,include/ABLConditions}`
  nos 6 cenarios, de `fisica/*.json`. `--conferir` sai 0.
- `execucao/preparar_rodada.sh` usa o `0.orig`; `rodar_rodada.slurm` sem `changeDictionary`;
  `execucao/yplus_rodada.slurm` (novo).
- Validacao em `workspace/teste_fase5/<E>/` (300 it, 8 nucleos, jobs 7709182 a 7709193):
  22 a 26 s cada, sem `bounding`; D32 1,0017 e 1,0042; y+ por patch (D58).
- Documentado: D58 em `DECISOES.md`, D32 como aceito, `PLANO.md`, `infoParaInteligencia`.

Erros e correcao:
1. `srun` direto falhou com `AssocMaxSubmitJobLimit`: faltava `-A ee`; passei a `sbatch`
   com o `yplus_rodada.slurm`.
2. `sbatch -D` e `-o` relativos falharam em 0 s sem mensagem (jobs 7709194 a 7709199):
   usar caminho absoluto.
3. Logs recem-escritos por job apareceram com atraso no login (NFS): reler antes de
   concluir que faltam.

Falta: Fase 6 (condicoes iniciais); Fase 7 (sensibilidade de rugosidade e `kOmegaSST`,
`symmetry` x `slip`, y+); refino do solo a 0,5 m (D52); investigar o piso dos residuos;
apagar `workspace/teste_pipeline` (540 MB); commit so quando pedido.
