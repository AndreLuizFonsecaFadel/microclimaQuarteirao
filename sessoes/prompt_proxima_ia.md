# Prompt de retomada para outra IA

Copie o bloco abaixo como primeira mensagem de uma sessao nova.

```text
Repositorio: microclimaQuarteirao, branch cpp-fase1
(/nethome/dados/chave/br79/OpenFOAM/br79-v2606/microclimaQuarteirao).
Responda em portugues, de forma concisa, separando FATO (medido) de HIPOTESE.

Antes de qualquer acao, leia nesta ordem: CLAUDE.md, infoParaInteligencia (linha
PENDENTE-d101-solo-acoplado-pipeline e a secao "Proxima acao"), DECISOES.md,
sessoes/log_sessao_2026-12-16_solo_acoplado_pipeline.md e
microclimaQuarteiraoCpp/infoParaInteligencia. Rode git status e git log -3.
Atualize o infoParaInteligencia no inicio e no fim; narrativa vai em sessoes/.

Contexto: o pipeline D101 (Snappy e Gmsh), o nucleo N-zonas Python/C++ (paridade
byte a byte), a composicao generica (sotao, porao, solo), o comando unico e a
toolchain GCC 8.5/13 estao prontos e testados. A FISICA ainda nao e razoavel:
nao ha validacao contra medicao e os valores absolutos de superficie nao
valem; so a comparacao relativa entre cenarios serve.

Tarefa: executar a secao "Proxima acao" do infoParaInteligencia, itens 1 a 3
nesta ordem:
1. Irradiancia. solarLoad fairWeather com A = 2229,78 excede a constante solar
   (solarCalculator.C:313: A/exp(B/sin(beta)) = 1934 W/m2 no zenite). Confirme o
   valor correto em fonte (A = 1230 para janeiro e hipotese de memoria), propague
   a termica/prepara_caso_externo.py:248, termica/condicoes_teste_15h.json e
   verificacao/ambiente/tutoriais_v2606.md:91, e refaca em CASOS NOVOS as rodadas
   de referencia (sotao, solo; Gmsh se couber) com o mesmo A.
2. Modelo de solo e superficies externas: grama a 66-99 C e telhado > 85 C sao
   irreais. Proponha e implemente (opt-in, com testes) evapotranspiracao ou
   fluxo latente, conducao em profundidade e albedo do telhado; todo valor de
   conhecimento geral e HIPOTESE registrada.
3. Validacao: busque ao menos uma serie real (FONTES_A_BUSCAR.md), fixe um
   criterio de aceitacao em K e compare por ID D101 e tempo fisico.
Itens 4-6 so se sobrar tempo.

Ferramentas prontas:
- execucao/pipeline_um_comando.py (use --simular antes; --sem-solo, --solar-a)
- verificacao/termica/valida_plausibilidade_fisica.py <rodada> --referencia <r> --saida <json>
- termica/grafico_temperaturas_zonas.py e termica/grafico_temperaturas_solo.py
- microclimaQuarteiraoCpp/execucao/verifica_toolchains.sh
- Rodadas de referencia em workspace/d101_cad_e4/ (NAO alterar):
  snappy_construcao_sotao_vento_congelado, snappy_construcao_solo_vento_congelado
  (A 2229,78), snappy_construcao_solo_A1230_vento_congelado (A 1230).
  Bibliotecas: workspace/bibliotecas_microclima_solo. 24 h simuladas = ~1 h, 8
  processos.

Regras obrigatorias:
- Source de ambiente: source /nethome/dados/chave/br79/OpenFOAM/br79-v2606/ativar_v2606.sh
  (caminho absoluto, sem pipe). python3 do sistema e 3.6 (sem
  "from __future__ import annotations"). Descubra arquivos com git ls-files/git
  grep, nunca grep -r na raiz.
- Crie casos novos; nao altere D93, casos, resultados ou processor* existentes.
- Nao versionar tempos, processor*, videos, CSVs, PNGs nem resultados brutos.
- Decisao nova: identificador PENDENTE-<tema>-<slug>; so o integrador edita
  DECISOES.md.
- Nunca escreva o nome do modelo de IA em arquivo; so no chat.
- Ao final: testes proporcionais (verificacao/termica/testa_*.py e
  geometria/testa_*.py sem argumentos; ctest 8/8 se tocar o C++), git diff
  --check, commit com o trailer Co-authored-by: Copilot
  <223556219+Copilot@users.noreply.github.com>, push em origin cpp-fase1 e
  conferir com git ls-remote.
- Entregue: tabela comparativa (por ID D101 e tempo fisico, com diferenca em K e
  %), localizacao dos graficos, limitacoes verificadas, hash remoto e instrucao
  curta para a proxima IA.
```
