# Prompt de retomada para outra IA

Copie o bloco abaixo como primeira mensagem de uma sessao nova.

```text
Repositorio: microclimaQuarteirao, branch cpp-fase1
(/nethome/dados/chave/br79/OpenFOAM/br79-v2606/microclimaQuarteirao).
Responda em portugues, de forma concisa, separando FATO (medido) de HIPOTESE.

Antes de qualquer acao, leia nesta ordem: CLAUDE.md, infoParaInteligencia
(linha PENDENTE-aberturas-cfd-acopladas e secao "Proxima acao"), DECISOES.md,
sessoes/log_sessao_2026-12-18_aberturas_cfd.md,
sessoes/log_sessao_2026-12-19_handoff_aberturas_1ach.md e
microclimaQuarteiraoCpp/infoParaInteligencia. Rode git status e git log -3.
Atualize infoParaInteligencia no inicio e no fim; narrativa vai em sessoes/.

Tarefa imediata e bloqueante: isolar o FPE do smoke 1 ACH por um ensaio de
diferenca unica. O caso estavel e
workspace/d101_cidade_e4_semantica/smoke_d101_todas_aberturas_v3 (2 s, 12
trocas, 8 processos). Os casos 1 ACH v2--v4 abortaram em t=0,12 s em
constrainPressure, antes do callback. V3 e 1 ACH possuem a mesma topologia
(40 janelas, 20 portas e uma escada), mas tambem possuem campos iniciais U, T,
k e epsilon diferentes; p, p_rgh e nut coincidem. Nao alegue causa ainda.

Crie um caso NOVO, por exemplo
workspace/d101_cidade_e4_semantica/smoke_d101_todas_aberturas_1ach_estado_v3.
Copie do v3 somente 0/, constant/, system/, caso_janelas.json e
caso_quadrantes.json. Copie somente aberturas_cfd.json do
smoke_d101_todas_aberturas_1ach_v4. Nao copie processor*, tempos posteriores,
termica_estado.json, logs nem resultados. Antes de submeter, confira MD5 de
todos os insumos: apenas aberturas_cfd.json pode diferir. Valide com
python3 execucao/roda_termico_adaptativo.py <caso> --validar e use primeiro:
bash execucao/submete_termico_adaptativo.sh -n --tempo 00:45:00 <caso>.
Depois submeta sem -n. Registre tempo fisico, numero de trocas, residuo de
massa e erro exato. Se falhar, nao mude mais de uma variavel no ensaio seguinte.

Contexto: 1 ACH foi calculado por escala analitica a partir do v3; Cd=0,20 e
fracao=0,01141881125, contra Cd=0,60/fracao=1 do v3. Isto nao e calibracao
real. A fisica absoluta de temperaturas, solo e ventilacao ainda nao e
validada; so comparacoes relativas de cenarios servem.

Regras obrigatorias:
- Source: source /nethome/dados/chave/br79/OpenFOAM/br79-v2606/ativar_v2606.sh
  (caminho absoluto, sem pipe). O source pode retornar status nao nulo:
  execute-o antes de set -e. Python 3.6, sem f-strings nem
  from __future__ import annotations.
- Descubra arquivos com git ls-files/git grep; nunca grep -r na raiz.
- Nao altere D93, casos/referencias existentes, resultados ou processor*.
  Nao versione tempos, processor*, videos, CSVs, PNGs nem resultados brutos.
- So o integrador edita DECISOES.md. Nome de modelo de IA nunca vai em arquivo.
- Ao final, rode testes proporcionais, git diff --check, commit com trailer
  Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>, push
  origin cpp-fase1 e confira git ls-remote.
- Entregue fato/hipotese, caminho do caso novo, tabela por tempo fisico e uma
  instrucao curta para a proxima IA.
```
