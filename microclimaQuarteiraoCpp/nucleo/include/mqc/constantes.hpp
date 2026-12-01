#pragma once

// Constantes do modelo termico de zonas. Os valores replicam os do oraculo
// Python (tag oraculo-python-v1); divergir daqui quebra a paridade da Fase 1.

namespace mqc
{

// Stefan-Boltzmann [W/(m2 K4)]; termica/modelo_zona.py: SIGMA
constexpr double sigma = 5.670374419e-8;

// Janela de temperaturas aceita pelo Newton [K]; candidatos fora dela sao
// rejeitados pela busca linear (multizona_quadrantes.py, laco de Newton)
constexpr double tMinimaK = 180.0;
constexpr double tMaximaK = 500.0;

// Newton de multizona_quadrantes.resolve
constexpr double toleranciaResiduoWm2 = 1e-6;
constexpr int    maxIteracoesNewton = 60;
constexpr double passoJacobianoK = 1e-3;
constexpr double passoMinimoBusca = 1.0 / 1024.0;

// Euler implicito: a capacidade entra como cap = fatorCapacidade * C / dt
constexpr double fatorCapacidade = 0.5;

// sigma * T^4 [W/m2]
double sigmaPorQuartaPotencia(double temperaturaK);

} // namespace mqc
