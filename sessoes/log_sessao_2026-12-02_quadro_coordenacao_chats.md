# Quadro de coordenacao entre chats

Data: 2026-12-02

O autor decidiu que `infoParaInteligencia` na raiz do repositorio e o ponto
unico obrigatorio de coordenacao entre chats e agentes. Foi criada nele a
secao "Coordenacao obrigatoria entre chats", que aponta para as duas frentes
ativas: a Fase 0 da rede multizona e o levantamento SALOME--OpenFOAM.

A D98 registra a separacao de responsabilidades: `DECISOES.md` continua a
fonte de decisoes canonicas e `sessoes/` guarda a narrativa e as evidencias;
o quadro somente registra identificador, estado e caminhos de leitura. Nenhum
codigo, caso CFD ou resultado foi alterado.

## Avaliacao futura

O autor decidiu registrar a D99: D97--D98 sao um piloto local. Ao concluir o
trabalho paralelo da Fase 0 e da interface SALOME--OpenFOAM, sera avaliado se
nao houve colisao ou perda de decisao, se cada frente pode ser retomada pelos
caminhos registrados e se decisao, estado e log concordam. Somente uma nova
decisao podera transformar o metodo em padrao de outros repositorios.

## Origem da malha

O autor definiu a D100: o contrato multizona deve funcionar com os inventarios
semanticos de malhas SALOME--OpenFOAM e de malhas `snappyHexMesh`. A Fase 0
comparara IDs, patches, areas medidas e conectividade, nunca ordem de faces,
celulas ou pontos. Nenhum caso CFD existente foi alterado.
