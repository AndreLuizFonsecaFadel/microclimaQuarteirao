# Lei de vazao para aberturas CFD

## FATO

- O CFD atual resolve somente o exterior; janelas e portas sao patches de
  parede com `externalCoupledTemperature`. Eles nao permitem passagem de massa.
- Foi adicionada `termica/aberturas.py`, lei opt-in de orificio:
  `mdot = Cd A sinal(dp) sqrt(2 rho |dp|)`. A transferencia sensivel e
  conservativa entre os dois nos: suas potencias sempre somam zero.
- `verificacao/termica/testa_aberturas.py` passou cinco testes. Tambem passaram
  `testa_modelo_zona.py` e `testa_multizona_quadrantes.py` sem regressao.

## HIPOTESE

- A lei de orificio e uma aproximacao de baixa velocidade. Area, Cd,
  pressao/volume interno e horario de abertura ainda nao foram medidos.

## Limite e proxima entrega

Nao foi submetido smoke CFD: converter apenas a condicao termica atual para
um patch aberto sem implementar o balanco de massa/pressao e a troca de
entalpia seria fisicamente enganoso. A proxima entrega deve acrescentar ao
contrato a abertura e seu no de pressao, adaptar o `zonasTermicas` para ler
`phi`/temperatura no patch, aplicar temperatura de zona em inflow para o CFD e
criar um caso novo cujo patch geometrico seja `patch`, nao `wall`.
