# Plano da rede multizona e do acoplamento CFD

Estado: planejamento aprovado para discussão; implementação da ventilação
ainda não iniciada.

Fonte das decisões: [`../DECISOES.md`](../DECISOES.md), decisão D96. Este
arquivo é a fonte única do planejamento operacional. O estado executado fica
em [`infoParaInteligencia`](infoParaInteligencia) e a narrativa das sessões em
[`../sessoes/`](../sessoes/).

## 1. Resumo executivo

O modelo evoluirá de uma rede térmica independente para um acoplamento
bidirecional com o CFD. A complexidade será introduzida em degraus:

1. contrato configurável e grafo genérico;
2. elementos isolados de ventilação;
3. redes de pressão sem CFD;
4. transporte de massa e entalpia;
5. leitura de pressão e temperatura do CFD;
6. acoplamento térmico CFD--zonas;
7. portas, janelas, escadas e múltiplos pisos;
8. fontes de massa e momentum no CFD;
9. acoplamento fluidodinâmico bidirecional;
10. produção, sensibilidade e verificação de longa duração.

Nenhuma fase posterior será aceita apenas porque o solver terminou sem erro.
Cada portão exige testes de conservação, comparação com um oráculo e
regressão do caso anterior.

## 2. Decisões vigentes

- A rede é genérica: casas/apartamentos, pisos, quadrantes, paredes, lajes,
  janelas, portas, escadas e dimensões são configuráveis.
- O contrato é independente da origem da malha: deve aceitar o inventário
  semântico de malhas SALOME--OpenFOAM e de malhas `snappyHexMesh` (D100).
- O núcleo C++ não pode assumir quatro quadrantes, cinco pisos ou vinte zonas.
- Zonas são nós; aberturas e caminhos de ar são arestas.
- A Fase 1 existente continua sendo o núcleo térmico C++ em paridade com o
  Python.
- As primeiras fases de ventilação não criam fonte nem sumidouro no CFD.
- O CFD fornecerá inicialmente pressão, temperatura e propriedades externas;
  a rede calculará as vazões e a entalpia.
- Fontes de massa, momentum e entalpia no CFD só entram depois de a rede e o
  acoplamento térmico estarem verificados.
- Portas verticais grandes podem exigir discretização em altura para capturar
  fluxo bidirecional e altura neutra.
- Cada decisão nova deve ser registrada em `../DECISOES.md` e refletida aqui,
  no estado do subprojeto e no log da sessão.

## 3. Fases e portões

### Fase 0 — contrato parametrizado e grafo

#### 0.1 Esquema de configuração

Configurar número de edifícios, apartamentos, pisos, quadrantes, zonas,
paredes, lajes, pisos, coberturas, janelas, portas e escadas. Cada entidade
deve possuir ID estável, dimensões, posição e referências aos nós conectados.

Separar no contrato entrada fornecida pelo usuário, grandeza derivada da
geometria, estado calculado pela rede, campo fornecido pelo CFD e resultado
produzido pelo modelo.

#### 0.2 Grafo genérico

Gerar nós para zonas e ambiente e arestas para frestas, janelas, portas,
escadas e outros caminhos. O núcleo recebe o grafo; ele não recebe conceitos
fixos como `casa C` ou `quadrante q2`.

#### 0.3 Validação estrutural

Rejeitar IDs duplicados, referências inexistentes, volumes ou dimensões
negativas, aberturas sem origem/destino, escadas sem níveis conectados e
elementos desconectados quando a configuração exigir conectividade.

#### 0.4 Casos mínimos

Gerar automaticamente casos de uma zona, duas zonas, quatro quadrantes, dois
pisos, dois apartamentos e a configuração atual de 20 zonas.

**Portão:** mudar quantidade e dimensões apenas no contrato, sem mudar o núcleo
C++; todos os casos mínimos passam a validação e são serializáveis. Casos
equivalentes das duas origens de malha produzem o mesmo inventário semântico;
cada origem passa sua própria validação de malha.

### Fase 1 — elementos isolados

Implementar e testar, sem rede e sem CFD: fresta por lei de potência, orifício,
regularização em pressão próxima de zero, abertura vertical discretizada e
abertura horizontal/escada.

Testar pressão positiva e negativa, fluxo reverso, abertura fechada, variação
de área, `Cd`, densidade e expoente. Para portas verticais, testar fluxo em
sentidos opostos e convergência com o número de segmentos.

**Portão:** resultados analíticos, sinais e limites passam; abertura fechada
tem vazão zero; a discretização converge.

### Fase 2 — rede de pressão sem CFD

Resolver a rede impondo pressões externas. Para cada zona:

\[
R_i(p)=\sum_j \dot m_{ij}=0
\]

Testar redes de duas, quatro e vinte zonas, simetria, permutação dos nós,
aberturas fechadas, rede quase singular, inversão de vento e falha controlada
de convergência.

**Portão:** resíduo de massa dentro da tolerância definida no contrato e
resultados iguais entre serial e MPI.

### Fase 3 — transporte de massa e entalpia

Adicionar transporte de massa e entalpia entre zonas:

\[
\dot H_{a\rightarrow b}=\dot m_{a\rightarrow b}h_a
\]

Testar mistura de duas zonas, ar externo, fluxo reverso, temperaturas iguais,
temperaturas diferentes, passos temporais diferentes e equilíbrio de longo
prazo. Comparar a infiltração de `1 h^{-1}` como parâmetro e como aresta
equivalente de frestas.

**Portão:** conservação de massa e energia, estabilidade temporal e regressão
do modelo térmico sem ventilação.

### Fase 4 — leitura das condições externas do CFD

Ler, sem alterar o CFD, pressão, temperatura, densidade e velocidade nas
superfícies externas. Comparar pressão lida, pressão usada, vazão e sentido do
fluxo com um caso CFD de geometria simples e condições conhecidas.

**Portão:** leitura com unidades e sinais comprovados, sem alteração do caso
CFD de referência.

### Fase 5 — acoplamento térmico CFD--zonas

Fluxo inicial:

```text
CFD -> pressão/temperatura externa -> rede -> massa/entalpia -> zonas térmicas
     <- temperatura/fluxo térmico das zonas <-------------------------------
```

Começar com uma casa e uma abertura. Depois testar quatro quadrantes sem
portas, com troca a cada passo e troca esparsa. Medir relaxação, resíduos,
oscilações e dependência do intervalo de troca.

**Portão:** caso fechado reproduz a referência atual; ventilação não produz
oscilação artificial; serial e MPI concordam.

### Fase 6 — portas, escadas e 20 zonas

Introduzir progressivamente duas zonas com uma porta, quatro quadrantes com
uma e duas portas, casa C com térreo, superior e escada, condução pela laje
junto com fluxo pela escada e, por fim, a configuração completa de 20 zonas.

Testar explicitamente que condução, radiação, convecção pela laje e ar pela
escada não contam a mesma transferência duas vezes.

**Portão:** rede completa converge, conserva massa e energia e o caso sem
portas/escadas reproduz o piloto existente.

### Fase 7 — primeira influência fluidodinâmica no CFD

Começar por um CFD simples com uma abertura explícita. Introduzir, nesta
ordem: vazão mássica prescrita; vazão positiva e negativa; fonte de massa
controlada; momentum do ar introduzido; entalpia do ar introduzido.

Testar conservação global de massa, pressão, velocidade, temperatura,
`bounding`, fonte nula e duas fontes que se cancelam.

**Portão:** nenhum novo erro de continuidade ou instabilidade não explicada;
efeitos de massa, momentum e energia medidos separadamente.

### Fase 8 — acoplamento bidirecional completo

Usar acoplamento segregado: avançar o CFD, extrair condições externas,
resolver a rede, aplicar massa/momentum/entalpia, resolver novamente o CFD e
repetir até convergir.

Testar relaxação fixa, troca esparsa, troca a cada passo, múltiplas aberturas,
inversão de fluxo, retomada, serial, MPI e diferentes malhas.

**Portão:** convergência da rede e do CFD, balanço global, sensibilidade à
frequência de troca e independência aceitável da decomposição MPI.

### Fase 9 — verificação física e produção

Executar sensibilidade de `Cd`, área, expoente de fresta, infiltração, aberturas
e escada. Repetir casos-limite e controlar diff/MD5, número de processos,
resíduos, vazões, balanço de massa, balanço de energia e tempos de execução.

Só depois liberar a rodada de 24 h e os estudos físicos.

## 4. Ordem operacional resumida

1. contrato e oráculos;
2. gerador do grafo;
3. elementos isolados;
4. redes sem CFD;
5. entalpia;
6. leitura do CFD;
7. acoplamento térmico;
8. portas e escadas;
9. 20 zonas;
10. fonte de massa;
11. momentum;
12. entalpia no CFD;
13. acoplamento bidirecional;
14. sensibilidade e produção.

## 5. Referências técnicas

As referências e seus resumos ficam em [`../DECISOES.md`](../DECISOES.md), na
subseção "Referencias tecnicas para a ventilacao por rede multizona". Não
duplicar a bibliografia aqui; apontar para aquela fonte.

## 6. Estado de retomada

Na retomada, ler nesta ordem:

1. `../CLAUDE.md`;
2. `../infoParaInteligencia`;
3. `../DECISOES.md`, D96;
4. este arquivo;
5. `infoParaInteligencia` deste subprojeto;
6. o log de sessão mais recente em `../sessoes/`.

Antes de iniciar uma nova subfase, registrar em `../DECISOES.md` qualquer
decisão que altere o contrato, a topologia, a física, o solver ou os critérios
de aceitação.
