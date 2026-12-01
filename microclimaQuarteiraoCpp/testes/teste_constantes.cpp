#include "mqc/constantes.hpp"
#include "teste_minimo.hpp"

int main()
{
    CHECK_PROXIMO(mqc::sigma, 5.670374419e-8, 1e-15);
    CHECK(mqc::tMinimaK < mqc::tMaximaK);
    CHECK(mqc::maxIteracoesNewton == 60);

    // Referencia calculada em Python: 5.670374419e-8 * 300**4
    CHECK_PROXIMO(mqc::sigmaPorQuartaPotencia(300.0), 459.300327939, 1e-10);

    return mqcTeste::resultado();
}
