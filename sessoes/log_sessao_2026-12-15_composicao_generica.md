# Sessao 2026-12-15 — composicao termica generica (itens 1 a 5 do roteiro)

Pedido: "faca do 1 ao 5" do roteiro para o projeto servir a qualquer composicao
de casas, quadrantes, sotao, porao, solo, calcada, grama e asfalto.

## O que foi feito

1. **Esquema e validador unicos** — `termica/composicao_termica.py`
   (`valida`, `compoe`), `schemas/composicao_termica.schema.json`. Documento
   `composicao-termica-0.1`: arquitetura D101, superficies, solo (T profunda sem
   padrao + patches com material), condicoes e volumes por zona, propriedades de
   interface. Converte pelo `gera_contrato_d101.gera`, que ganhou o parametro
   opcional `interfaces` (padrao inalterado; `testa_gera_contrato_d101` 8 OK).
2. **Sotao e coberturas** — o sotao e uma zona D101 com `telhado`; sem sotao o
   telhado fica na zona de baixo. `volume_telhado_duas_aguas` e a mesma conta de
   `adiciona_sotao.volume_sotao` (teste: 72,0 m3 nas casas A, B e C do E4).
   `volumes_zonas` substitui o volume da arquitetura.
3. **Modelo termico do solo** — zona-reservatorio por patch
   (`zona:solo/<patch>/unico`), ar imposto, ACH 0, um componente (sem troca
   radiante lateral). `termica/materiais.{py,json}` + `camada_efetiva`: (R, C)
   que casam a admitancia diaria do semi-infinito (solucao unica; R ~ 0,99
   sqrt(alfa P / pi) / k). Espessura efetiva: 0,116 m (grama, asfalto), 0,137 m
   (concreto).
4. **Porao** — `piso_solo` e `parede_enterrada` (orientacao `solo`, face externa
   no solo profundo, h 1000 W/m2K, absortancia 0); zona so com solo exige
   `renovacoes_ar_h = 0` (recusa com a causa).
5. **Matriz de testes** — `verificacao/termica/testa_composicao_termica.py`
   (28 testes), `testa_materiais.py` (6).

Nucleo (Python e C++): `temperatura_ar_imposta_K` / registro `arfixo`; zona sem
superficie externa aceita com T imposta ou ACH 0.

## Comandos e resultados

```bash
source ativar_v2606.sh
python3 verificacao/termica/testa_materiais.py            # 6 OK
python3 verificacao/termica/testa_composicao_termica.py   # 28 OK
python3 verificacao/termica/gera_referencia_reservatorio_cpp.py   # 41 casos, 4 de erro
cd microclimaQuarteiraoCpp && touch testes/*.cpp nucleo/src/*.cpp nucleo/include/mqc/*.hpp
cmake --build build && ctest --test-dir build              # 8/8
```

- Referencia C++ nova: `referencia_zonas_reservatorio.txt`, md5
  `2db36839b195b41fd060e9da8f2b02f3`, identico em duas geracoes (semente fixa).
- C++ x Python: 37 casos ok, |dT| = 0 K e |dP| = 0 W (bit a bit), mesmas
  iteracoes de Newton; 4 recusas nos dois lados.
- Referencias legadas **nao regeneradas** e md5 inalterado: `referencia_zonas.txt`
  `17238b0c2799aed01811c62c176f77b5`, `referencia_glue.txt`
  `67ee787c36b36b516da37c70967972f8`, `contrato_D93.txt`
  `bbad4b203ae114deb0a67f44091bd5ed`, `referencia_glue_composicao.txt`
  `55230545bac5aa10bcfcf48d19797747`.
- Camada efetiva contra o semi-infinito (solver de producao, fluxo senoidal,
  4 dias, dt 300 s): harmonico diario amplitude -0,54 %, fase -0,31 grau (residuo
  do Euler implicito); **2o harmonico: amplitude -11,3 %, fase +17,4 graus**
  (nao casado por construcao).
- Matriz (6 composicoes: terreo so, predio com/sem porao, casa com/sem sotao,
  completa): equilibrio isotermico, balanco de energia do ar < 1e-3 W por zona
  recalculado do resultado, potencia das ligacoes, porao entre o solo e o
  terreo, solo analitico (Ts - Tprof = q (R + 1/h)), independencia da ordem das
  listas, recusas por mutacao da composicao (`TestaValidacao`).
- Exemplo (predio com porao, faces externas a 303,15 K, solo 290,15 K): porao
  294,24 K, terreo 301-303 K.

## Erros e correcoes

- Restricao de modelagem (nao e erro ocorrido): ladrilho de solo nao pode ter
  orientacao `solo`, que o tira da area externa da zona; usa-se `terreno`.
- `source ativar_v2606.sh` com caminho relativo falha em silencio fora da raiz:
  usar caminho absoluto.

## Fatos x hipoteses

Fatos (verificados): paridade bit a bit Python x C++; legadas intactas; erro da
camada efetiva acima; balancos da matriz.

Hipoteses (nao medidas): todos os valores de `materiais.json`; T do solo profundo
(declarada pelo autor, sem padrao); face externa do porao no solo a h = 1000
(limite superior do acoplamento); ACH 1/h do sotao; chao como media por patch
(sol e sombra no mesmo patch nao se distinguem).

## Pendencias

- CFD com chao acoplado: os patches de chao seguem `fixedValue 293,15` e o
  `zonasTermicas` exige `externalCoupledTemperature`; falta um caso novo
  (`0/T`, `boundaryRadiationProperties` por material, libs novas, ~1-2 h com 8
  processos). O efeito do chao sobre o ar e o radiante do quarteirao **nao foi
  medido**.
- Superficies sao declaradas, nao derivadas da geometria da arquitetura.
- Sem teste de glue C++ sobre composicao com solo (so parser e solver).
- Sem validacao fisica nem sensibilidade (roteiro, itens 6 a 8: pipeline de um
  comando, toolchain, validacao).
- Decisoes do autor: conjunto de materiais e modelo do solo
  (`PENDENTE-d101-modelo-termico-solo`), cobertura do CAD v4, ventilacao e forro
  do sotao.
