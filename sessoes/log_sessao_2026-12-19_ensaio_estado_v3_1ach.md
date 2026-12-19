# Ensaio controlado: estado v3 com manifesto 1 ACH

Data: 2026-12-19.

## Objetivo

Isolar o FPE que ocorria a 0,12 s nos smokes 1 ACH, alterando uma unica
variavel: o manifesto `aberturas_cfd.json`. A referencia foi
`workspace/d101_cidade_e4_semantica/smoke_d101_todas_aberturas_v3`, que havia
concluido 2 s com 12 trocas e 8 processos.

## Controle experimental verificado

O caso novo e
`workspace/d101_cidade_e4_semantica/smoke_d101_todas_aberturas_1ach_estado_v3`.
Foram copiados do v3 somente `0/`, `constant/`, `system/`,
`caso_janelas.json` e `caso_quadrantes.json`; foi copiado somente o
`aberturas_cfd.json` do `smoke_d101_todas_aberturas_1ach_v4`. Nao foram
copiados `processor*`, tempos posteriores, `termica_estado.json`, logs ou
resultados.

| Insumo | Verificacao | Resultado |
|---|---|---|
| `0/` | MD5 dos 8 arquivos | identico ao v3 (0 % de arquivos distintos) |
| `constant/` | MD5 dos 17 arquivos | identico ao v3 (0 %) |
| `system/` | MD5 dos 8 arquivos | identico ao v3 (0 %) |
| `caso_janelas.json` | MD5 | identico: `b9c2d7c56994b5ce4702bc6f7f017fc0` |
| `caso_quadrantes.json` | MD5 | identico: `dae8095e05a84a5d050b94fba87ecaa4` |
| `aberturas_cfd.json` | MD5 | diferente, como planejado: v3 `09f59a197c380e1c6e6d30b708ee26f5`; 1 ACH `c448965db17e72b268f97d142d9efc8e` |
| Processamento | `numberOfSubdomains` e job | 8 processos; job `7832985` |

A validacao por `roda_termico_adaptativo.py --validar` e a submissao seca com
`submete_termico_adaptativo.sh -n --tempo 00:45:00` passaram antes da
submissao real.

## FATO

- O job `7832985` falhou em 42 s de relogio com `ExitCode 1:0`; a
  reconstrucao `7832986` permaneceu pendente por dependencia, pois a simulacao
  nao concluiu.
- Diferentemente dos casos 1 ACH anteriores, nao ocorreu FPE em
  `constrainPressure` a 0,12 s. O solver chegou a 1,39584 s; a troca 7 foi
  concluida em 1,19584 s e a tentativa da troca 8 falhou no callback.
- O erro exato foi `ERRO: Newton da rede de pressao nao reduziu o residuo`.
  Nao houve `Floating point exception` alem da mensagem inicial de que o
  trapping estava habilitado.
- A ultima troca registrada (`troca_0007.json`) teve soma das vazoes externas
  de `-7,3497689595438537e-08 kg/s`, modulo externo total de
  `0,20327421169354504 kg/s` e modulo interno total de
  `0,1537317822025123 kg/s`. Os residuos termicos finais por casa ficaram
  entre `6,444498410473898e-07` e `7,381949131968213e-07 W/m2`.
- A comparacao com a referencia de 2 s/12 trocas mostra que o ensaio atingiu
  69,792 % do tempo fisico e 58,333 % das trocas; portanto nao e rodada
  concluida nem mede o ACH final no CFD.

## HIPOTESE

O estado inicial do v4 participa do FPE precoce: com o estado v3 e o mesmo
manifesto 1 ACH, o FPE em `constrainPressure` nao reapareceu ate 1,39584 s.
Isso nao prova que ele seja a unica causa, pois o ensaio revelou outra falha,
posterior, de convergencia de Newton da rede de pressao.

## Pendencias

1. Manter este resultado como ensaio de diferenca unica; nao alterar outra
   variavel no mesmo caso.
2. Projetar o proximo ensaio para investigar somente a falha de Newton da
   rede, ou registrar explicitamente outra unica diferenca antes de submeter.
3. Nao interpretar a escala analitica de 1 ACH como calibracao fisica.
