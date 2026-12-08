# Planejamento da rede multizona configurável

Data: 2026-12-02

## Decisões tomadas

- O planejamento da ventilação e do acoplamento progressivo com o CFD ganhou
  uma fonte única em `microclimaQuarteiraoCpp/PLANO_VENTILACAO_MULTIZONA.md`.
- A Fase 0 passou a incluir o contrato parametrizado, IDs estáveis, geração do
  grafo de nós e arestas, validação estrutural e casos mínimos.
- O número de apartamentos, pisos, quadrantes, paredes, lajes, janelas,
  portas, escadas e dimensões não será fixado no núcleo C++.
- O acoplamento será incremental: elementos isolados, rede sem CFD, transporte
  térmico, leitura do CFD, acoplamento térmico, fontes fluidodinâmicas e por fim
  acoplamento bidirecional completo.
- Cada subfase terá testes de conservação, oráculo e regressão antes da próxima.

## Alterações de documentação

- D96 em `DECISOES.md` recebeu a decisão de parametrização e o apontamento para
  o planejamento.
- `microclimaQuarteiraoCpp/README.md` aponta para a fonte única do plano.
- Os dois `infoParaInteligencia` foram atualizados para permitir retomada por
  outra IA.

Nenhum código ou caso CFD foi alterado nesta sessão.
