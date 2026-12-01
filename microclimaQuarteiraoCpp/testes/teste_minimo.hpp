#pragma once

// Minirunner de testes, sem dependencia externa. Cada teste e um executavel;
// o codigo de saida diferente de zero reprova no ctest.

#include <cmath>
#include <cstdio>

namespace mqcTeste
{

inline int& falhas()
{
    static int n = 0;
    return n;
}

inline void confere(bool ok, const char* expr, const char* arq, int linha)
{
    if (!ok)
    {
        std::fprintf(stderr, "FALHA %s:%d: %s\n", arq, linha, expr);
        ++falhas();
    }
}

inline void confereProximo
(
    double obtido, double esperado, double tolRel,
    const char* expr, const char* arq, int linha
)
{
    const double ref = std::fabs(esperado) > 0 ? std::fabs(esperado) : 1.0;
    if (!(std::fabs(obtido - esperado) <= tolRel * ref))
    {
        std::fprintf
        (
            stderr, "FALHA %s:%d: %s (obtido %.12g, esperado %.12g)\n",
            arq, linha, expr, obtido, esperado
        );
        ++falhas();
    }
}

inline int resultado()
{
    if (falhas() == 0)
    {
        std::printf("ok\n");
        return 0;
    }
    std::fprintf(stderr, "%d falha(s)\n", falhas());
    return 1;
}

} // namespace mqcTeste

#define CHECK(c) mqcTeste::confere((c), #c, __FILE__, __LINE__)
#define CHECK_PROXIMO(obt, esp, tol) \
    mqcTeste::confereProximo((obt), (esp), (tol), #obt, __FILE__, __LINE__)
