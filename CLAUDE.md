# CLAUDE.md — microclimaQuarteirao

Regras gerais: `br79-hpc-docs/CLAUDE.md` e
`br79-hpc-docs/padroes/ORGANIZACAO_PROJETOS.md`. Este arquivo so acrescenta o
que e especifico deste projeto e nao duplica aquelas regras.

## Antes de qualquer acao

1. Ler as regras globais acima.
2. Ler `infoParaInteligencia` e `PLANO.md`.
3. Verificar o estado do Git.

## Regras do projeto

- Ativar o ambiente com `source ../ativar_v2606.sh`. Scripts de fila nunca
  dependem do menu do `~/.bashrc`.
- Atualizar `infoParaInteligencia` na mesma sessao em que o estado mudar;
  narrativa vai em `sessoes/`, nunca em `logs/`.
- Nome ou identificador de modelo de IA nunca entra em arquivo; so no chat.
- Caminhos versionados sao relativos ou parametrizados, nunca absolutos da area
  pessoal.
- Nao criar pastas vazias por antecipacao.
- Nao versionar tempos, `processor*/`, frames ou resultados brutos.
- Compatibilidade nao se infere da presenca de uma instalacao: so de evidencia
  registrada.
- Medidas de geometria vem do artefato gerado, nunca copiadas de outro lugar.

## Decisoes com agentes paralelos

- Durante trabalho paralelo, somente o agente integrador atribui identificadores
  definitivos `DNN` e edita `DECISOES.md` para consolidar decisoes.
- Antes da consolidacao, cada agente usa um identificador temporario unico no
  formato `PENDENTE-<tema>-<slug>`; ele nao e uma decisao canonica.
- O integrador relê `DECISOES.md` e o estado do Git, atribui os proximos numeros
  livres na ordem de integracao, substitui todas as referencias temporarias e
  atualiza `infoParaInteligencia` e o log em `sessoes/` na mesma sessao.
- Nenhuma referencia permanente, documento de retomada ou entrega pode manter
  um identificador `PENDENTE-*` depois da consolidacao.
