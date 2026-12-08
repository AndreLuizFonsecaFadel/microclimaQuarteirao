# Verificador de balanco energetico das 20 zonas: disponibilidade de dados

## Pedido

Construir verificador reproduzivel, por zona e passo, com armazenamento no ar
e capacidades concentradas, conducao, conveccao/radiacao do CFD, solar,
infiltracao e trocas interzonais; apresentar graficos para as duas rodadas CAD
parciais e a D93 completa de 24 h.

## Evidencia verificada

Foram inspecionados JSONs de troca da D93 e da snappy CAD, o escritor
`microclimaQuarteiraoCpp/nucleo/src/saida_json.cpp` e o resolvedor Python
`termica/multizona_quadrantes.py`.

Cada `termica_trocas/troca_*.json` preserva:

- `tempo_transiente_s` e `delta_t_s`;
- temperaturas de ar e das faces;
- potencia de conducao nas interfaces interzonais;
- residuo maximo de Newton por casa.

Ele **nao** preserva, por zona ou por componente, as entradas efetivamente
usadas no passo: `fluxo_conveccao_externo_para_superficie_W_m2`, `qr`,
`qprimaryRad_0`, solar absorvido/distribuido, temperatura externa usada na
infiltracao, nem os termos de capacidade anteriores. O resolvedor calcula
essas parcelas internamente e o escritor atual so emite o estado final.

Os campos e alguns `postProcessing` ainda existentes podem permitir analises
parciais em tempos de escrita, mas nao recompõem as entradas de **cada troca**
nem separam de modo verificavel conveccao, radiacao e solar. Os casos CAD estao
ativos e nao devem ser alterados para gravar retrospectivamente.

## Consequencia

Nao e possivel produzir o balanco completo solicitado para as tres rodadas
existentes sem inventar ou inferir parcelas que nao foram registradas. Um
grafico que preenchesse essas colunas como se fossem medidas seria enganoso.

## Proximo passo necessario

Instrumentar a saida da rede, antes de uma nova rodada autorizada, para gravar
por zona e troca as seis parcelas e o fechamento, com unidades e sinais. A
implementacao deve cobrir o nucleo/adaptador C++ e manter a paridade com o
Python; depois um caso curto controlado valida soma, sinais e residual antes
de qualquer rodada longa. Os JSONs antigos podem receber somente um relatorio
de parcelas disponiveis e lacunas declaradas.
