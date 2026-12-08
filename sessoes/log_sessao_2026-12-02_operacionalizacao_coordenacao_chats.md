# Operacionalizacao do quadro de coordenacao

Data: 2026-12-02

## Escopo

Para executar a D98 sem trocar mensagens diretas entre chats, o quadro
"Coordenacao obrigatoria entre chats" de `infoParaInteligencia` passou a
registrar estado, escopo, limites, paths reservados, entrada, entrega e log de
cada frente. Nenhuma decisao, codigo ou caso CFD foi alterado.

## Regra operacional

Antes de editar, a frente muda seu estado para `em andamento`, reserva os
paths e declara a entrega. Ao concluir ou bloquear, libera os paths, atualiza
o estado e aponta o log da intervencao. O quadro aponta; `DECISOES.md` continua
a registrar decisoes e `sessoes/` continua a guardar narrativa e evidencias.

## Estado inicial das frentes

- `PENDENTE-multizona-contrato-v1`: aguarda inicio do schema, validador e
  extrator somente-leitura do inventario D93/snappy.
- `PENDENTE-salome-tetra-contrato-semantico`: levantamento concluido; aguarda
  o contrato canonico para validar a conversao SALOME--UNV--OpenFOAM.

Os dois caminhos permanecem proibidos de alterar casos CFD existentes, criar
leis de vazao ou acoplamento fluidodinamico nesta etapa.
