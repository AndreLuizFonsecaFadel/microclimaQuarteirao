#include "mqc/geometria.hpp"
#include "teste_minimo.hpp"

#include <cstdio>
#include <fstream>
#include <sstream>
#include <stdexcept>
#include <string>

// Compara com a referencia gravada pelo oraculo Python
// (verificacao/termica/gera_referencia_geometria_cpp.py).
namespace
{

// Mesmas operacoes do Python; a folga cobre apenas diferenca de arredondamento
constexpr double tolAbs = 1e-12;

void testaReferencia(const std::string& caminho)
{
    std::ifstream arq(caminho);
    CHECK(arq.good());

    std::string linha;
    int ok = 0, erro = 0;
    while (std::getline(arq, linha))
    {
        std::istringstream in(linha);
        std::string tipo, nome;
        double xc, yc;
        std::size_t n;
        in >> tipo >> nome >> xc >> yc >> n;

        mqc::Poligono vert(n);
        for (mqc::Ponto& p : vert)
        {
            in >> p[0] >> p[1] >> p[2];
        }

        if (tipo == "erro")
        {
            ++erro;
            bool lancou = false;
            try
            {
                mqc::fracoes(vert, xc, yc);
            }
            catch (const std::invalid_argument&)
            {
                lancou = true;
            }
            if (!lancou)
            {
                std::fprintf(stderr, "esperava excecao em %s\n", nome.c_str());
            }
            CHECK(lancou);
            continue;
        }

        ++ok;
        double esperado[4], areaEsperada;
        in >> esperado[0] >> esperado[1] >> esperado[2] >> esperado[3]
           >> areaEsperada;

        try
        {
            const auto f = mqc::fracoes(vert, xc, yc);
            for (int i = 0; i < 4; ++i)
            {
                if (std::fabs(f[i] - esperado[i]) > tolAbs)
                {
                    std::fprintf
                    (
                        stderr, "%s: quadrante %d obtido %.17g esperado %.17g\n",
                        nome.c_str(), i, f[i], esperado[i]
                    );
                }
                CHECK(std::fabs(f[i] - esperado[i]) <= tolAbs);
            }
            const double a = mqc::areaTriangulada(vert);
            CHECK_PROXIMO(a, areaEsperada, 1e-12);
        }
        catch (const std::exception& e)
        {
            std::fprintf(stderr, "%s: excecao inesperada: %s\n",
                         nome.c_str(), e.what());
            CHECK(false);
        }
    }
    // Garante que o arquivo foi de fato lido
    CHECK(ok > 100);
    CHECK(erro >= 2);
    std::printf("%d casos ok, %d casos de erro\n", ok, erro);
}

} // namespace

int main()
{
    // Valores de mao, independentes do Python
    {
        const mqc::Poligono q = {{0, 0, 0}, {2, 0, 0}, {2, 2, 0}, {0, 2, 0}};
        const auto f = mqc::fracoes(q, 1, 1);
        for (double v : f)
        {
            CHECK_PROXIMO(v, 0.25, 1e-14);
        }
        CHECK_PROXIMO(mqc::area(q), 4.0, 1e-14);
    }
    {
        const mqc::Poligono p = {{0, 0, 0}, {2, 0, 0}, {2, 0, 2}, {0, 0, 2}};
        const auto f = mqc::fracoes(p, 0.5, 1);
        CHECK_PROXIMO(f[0], 0.25, 1e-14);
        CHECK_PROXIMO(f[2], 0.75, 1e-14);
        CHECK(f[1] == 0.0 && f[3] == 0.0);
    }

    testaReferencia(std::string(MQC_DIR_DADOS) + "/referencia_geometria.txt");
    return mqcTeste::resultado();
}
