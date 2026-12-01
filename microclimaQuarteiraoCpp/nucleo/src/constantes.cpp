#include "mqc/constantes.hpp"

namespace mqc
{

double sigmaPorQuartaPotencia(double temperaturaK)
{
    const double t2 = temperaturaK * temperaturaK;
    return sigma * t2 * t2;
}

} // namespace mqc
