# Sessao: irradiancia, superficies externas e rodadas D101

Escopo autorizado: corrigir a irradiancia, tornar o tratamento de solo e
cobertura opt-in, procurar dados para validacao e repetir referencias em casos
novos. Branch `cpp-fase1`; casos e rodadas anteriores permanecem intocados.

## Fatos verificados

- `solarCalculator.C:313` usa `A / exp(B / sin(beta))`; A = 2229,78 e B =
  0,142 levam a 1934 W/m2 no zenite, acima de 1361 W/m2.
- A tabela ASHRAE clear-sky reproduzida em *Renewable and Efficient Electric
  Power Systems*, tabela 7.6, da para janeiro A = 1230 W/m2, B = 0,142 e
  C = 0,058. Os tres valores foram adotados nos padroes de janeiro.
- A estacao automatica INMET A652 (Forte de Copacabana) registra temperatura,
  umidade, vento e radiacao global horaria; a serie publicada tem dados desde
  2007. Ela nao mede temperatura de superficie e o D101 ainda nao tem o eixo
  `startTime 5` associado a hora local observada.
- `pipeline_um_comando.py --simular` passou antes das execucoes. Foram criados
  somente os casos novos `snappy_A1230_sotao_20261215_vento_congelado` e
  `snappy_A1230_solo_fisico_20261215_{malha,vento_congelado}`.
- Jobs submetidos: 7814789 (sotao; reconstrucao 7814790) e 7814791 (solo e
  superficies; reconstrucao 7814792), ambos com 8 processos. No ultimo
  acompanhamento, os dois estavam `RUNNING`, com `troca_0407.json` e
  `troca_0376.json`, respectivamente. Resultados e comparacao por ID/tempo
  ficam pendentes da conclusao.

## Hipoteses opt-in

- `fracao_evaporativa_solar`: remove a fracao declarada da radiacao solar
  absorvida pela grama como fluxo latente. O caso novo usa 0,60. Isto nao e
  Penman--Monteith: umidade, vento, disponibilidade de agua e fechamento
  completo do balanco de energia nao entram; portanto nao e evapotranspiracao
  validada.
- A camada efetiva existente continua representando a conducao vertical de
  solo semi-infinito somente no harmonico diario; harmonicos e transientes
  curtos nao sao casados.
- O caso novo usa absortancia 0,40 nas telhas e na laje de cobertura. O valor
  nao foi medido no quarteirao e nao vale como propriedade do telhado real.

## Verificacoes de software

- Testes Python novos: material/fluxo latente, opcoes de solo/cobertura e
  propagacao no pipeline.
- `ctest`: 8/8 com GCC 8.5.0 e 13.2; bibliotecas OpenFOAM recompiladas para o
  caso novo. O aviso preexistente `-Wdangling-reference` de GCC 13 permanece.
- Fonte, testes e log inicial: commit remoto `084a7d6`; os resultados brutos
  das rodadas continuam fora do Git.

## Pendencias

1. Esperar simulacao e reconstrucao; gerar os graficos e a tabela por ID D101
   e tempo fisico, em K e porcentagem.
2. A A652 ainda nao permite validar superficies e nao e co-localizada ao CFD;
   antes de criterio de aceitacao em K e preciso fixar hora/modelo comparavel
   e obter a serie horaria bruta com cobertura suficiente.
3. So o integrador pode consolidar estes `PENDENTE-*` em `DECISOES.md`.
