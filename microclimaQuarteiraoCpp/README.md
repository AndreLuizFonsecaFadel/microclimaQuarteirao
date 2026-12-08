# microclimaQuarteiraoCpp

Porte para C++ do acoplamento térmico CFD ↔ zonas de `microclimaQuarteirao`
(decisão D96 em `../DECISOES.md`). O oráculo é o código Python na tag
`oraculo-python-v1`.

## Estrutura

| Pasta | Conteúdo |
|---|---|
| `nucleo/` | C++17 puro, sem OpenFOAM: constantes, geometria, solver de zonas, glue CFD ↔ zonas, saída JSON compatível com o Python |
| `testes/` | executáveis de teste (minirunner próprio, registrados no `ctest`) |
| `testes/dados/` | referências geradas pelo oráculo Python (ver `infoParaInteligencia`) |
| `openfoam/zonasTermicas/` | `functionObject` `zonasTermicas` (wmake, `libmicroclimaZonas`); compila o núcleo junto |
| `execucao/` | converte um caso preparado para o C++ e o submete ao SLURM |

O adaptador OpenFOAM só depende do `nucleo/`. Rodar um caso convertido:
`bash execucao/submete_zonas_cpp.sh <caso>`, ou pelo pipeline adaptativo
(`../execucao/submete_termico_adaptativo.sh`, que reconhece o caso C++). O C++
grava `termica_trocas/troca_NNNN.json` e `termica_estado.json` como o Python.
Uma rodada concluída continua com `execucao/prepara_retomada_cpp.py` e
`../execucao/submete_termico_adaptativo.sh --retomar`. Vento congelado:
`../execucao/prepara_vento_congelado.py` e `--comparar`; o `intervaloPassos` do
bloco `zonasTermicas` define a troca esparsa. Ver `infoParaInteligencia`.

O planejamento da rede configurável de ventilação e do acoplamento progressivo
com o CFD está em
[`PLANO_VENTILACAO_MULTIZONA.md`](PLANO_VENTILACAO_MULTIZONA.md). Essa é a
fonte do plano; decisões tomadas durante a implementação devem ser registradas
primeiro em `../DECISOES.md` e depois refletidas no `infoParaInteligencia`.

## Compilar e testar

```bash
source ../../ativar_v2606.sh
cmake -S . -B build
cmake --build build
ctest --test-dir build --output-on-failure
```

`build/` é ignorado pelo git.

## Convenção dos testes

Cada teste é um executável `testes/teste_*.cpp` que inclui `teste_minimo.hpp` e
termina em `return mqcTeste::resultado();`. Para acrescentar um, declarar o
executável e o `add_test` em `CMakeLists.txt`.
