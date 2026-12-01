#pragma once

// Equacao linear pequena e densa, com a mesma eliminacao do oraculo
// (termica/modelo_zona.py: resolve_linear).

#include <vector>

namespace mqc
{

// Gauss com pivotamento parcial. Lanca std::runtime_error se a matriz for
// singular (pivo < 1e-14).
std::vector<double> resolveLinear
(
    std::vector<std::vector<double>> a, std::vector<double> b
);

// Maior valor absoluto
double norma(const std::vector<double>& v);

} // namespace mqc
