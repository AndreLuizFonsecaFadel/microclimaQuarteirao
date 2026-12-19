# Handoff — diagnostico controlado das aberturas 1 ACH

Data: 2026-12-19.

## FATO

- O smoke completo que concluiu e
  `workspace/d101_cidade_e4_semantica/smoke_d101_todas_aberturas_v3`: 2 s,
  12 trocas e 8 processos.
- Os smokes 1 ACH v2, v3 e v4 abortaram em `t=0,12 s`, no
  `constrainPressure` do `buoyantPimpleFoam`, antes da primeira troca do
  callback termico. O v4 usou 303,15 K, portanto a temperatura inicial, por
  si so, nao explica o erro.
- V3 e v4 tem a mesma topologia de aberturas (40 externas e 21 internas), mas
  diferem no manifesto: v3 usa Cd=0,60 e fracao 1; 1 ACH usa Cd=0,20 e fracao
  0,01141881125. O produto Cd x area efetiva e 0,003806270417 do v3.
- A comparacao dos campos iniciais encontrou igualdade em `p`, `p_rgh` e
  `nut`, e diferenca em `U`, `T`, `k` e `epsilon`. Portanto a comparacao
  anterior nao isolou a alteracao do manifesto.
- Nenhum caso controlado novo foi criado nesta sessao: a tentativa de preparar
  o diretorio foi interrompida antes da criacao. Logo, nao existe resultado
  novo a interpretar.

## HIPOTESE

- O FPE pode depender da condutancia muito menor das aberturas, do estado
  inicial de vento/turbulencia, ou de ambos. Nao ha evidencia para escolher
  entre essas alternativas.

## Proximo procedimento

1. Ler `CLAUDE.md`, `infoParaInteligencia`, `DECISOES.md` e este log; rodar
   `git status` e `git log -3`.
2. Criar, sem tocar no v3, um novo diretorio em
   `workspace/d101_cidade_e4_semantica/`, por exemplo
   `smoke_d101_todas_aberturas_1ach_estado_v3`.
3. Copiar do v3 somente `0/`, `constant/`, `system/`, `caso_janelas.json` e
   `caso_quadrantes.json`. Copiar para ele somente o `aberturas_cfd.json` do
   v4. Nao copiar `processor*`, tempos posteriores, `termica_estado.json`,
   logs ou resultados.
4. Antes de submeter, conferir MD5 do novo caso contra v3 para cada insumo
   copiado e confirmar que apenas `aberturas_cfd.json` difere. Rodar
   `python3 execucao/roda_termico_adaptativo.py <caso> --validar`.
5. Usar primeiro `bash execucao/submete_termico_adaptativo.sh -n --tempo
   00:45:00 <caso>`. Se o comando estiver correto, submeter sem `-n`; o caso
   de referencia indica 2 s e 8 processos. A reconstrucao e dependente do
   sucesso da simulacao.
6. Registrar tempo atingido, trocas, residuo de massa e erro exato. So entao
   decidir o proximo ensaio de diferenca unica.

## Limites

- 1 ACH e uma escala analitica da vazao do v3, nao uma calibracao de
  ventilacao real. Mesmo uma conclusao do smoke nao valida temperatura ou
  vazao absolutas.
- Resultados brutos, tempos, `processor*`, videos e imagens permanecem fora
  do Git.
