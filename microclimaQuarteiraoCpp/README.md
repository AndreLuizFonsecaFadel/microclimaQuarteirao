# microclimaQuarteiraoCpp

Porte para C++ do acoplamento térmico CFD ↔ zonas de `microclimaQuarteirao`
(decisão D96 em `../DECISOES.md`). O oráculo é o código Python na tag
`oraculo-python-v1`.

## Estrutura

| Pasta | Conteúdo |
|---|---|
| `nucleo/` | C++17 puro, sem OpenFOAM: constantes, geometria, solver de zonas, glue CFD ↔ zonas |
| `testes/` | executáveis de teste (minirunner próprio, registrados no `ctest`) |
| `testes/dados/` | referências geradas pelo oráculo Python (ver `infoParaInteligencia`) |

O adaptador OpenFOAM (`functionObject zonasTermicas`) entra em passo posterior
e só depende do `nucleo/`.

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
