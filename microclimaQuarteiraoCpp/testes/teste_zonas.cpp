#include "leitor_referencia.hpp"
#include "mqc/linear.hpp"
#include "mqc/zonas.hpp"

#include <cstdio>
#include <fstream>
#include <stdexcept>

// Compara o solver de zonas com a referencia gravada pelo oraculo Python
// (verificacao/termica/gera_referencia_zonas_cpp.py; formato descrito la).
namespace
{

struct Caso
{
    std::string id;
    bool transiente = false;
    std::optional<double> dt;
    double tol = 0;
    int maxIter = 0;
    std::vector<mqc::Casa> casas;   // uma so por caso
    mqc::EstadoCasa estado;
    bool erro = false;
    int iteracoes = 0;
    ref::EsperadoCasa esperado;
};

std::vector<Caso> leCasos(const std::string& caminho)
{
    std::ifstream arq(caminho);
    CHECK(arq.good());
    std::vector<Caso> casos;
    Caso c;
    mqc::EstadoZona* ez = nullptr;
    std::string linha;
    while (std::getline(arq, linha))
    {
        std::istringstream in(linha);
        std::string k;
        in >> k;
        if (k == "caso")
        {
            c = Caso();
            ez = nullptr;
            std::string modo, dt, tol;
            in >> c.id >> modo >> dt >> tol >> c.maxIter;
            c.transiente = modo == "trans";
            c.dt = ref::opt(dt);
            c.tol = std::stod(tol);
        }
        else if (k == "res")
        {
            std::string r;
            in >> r;
            c.erro = r == "erro";
            if (!c.erro)
            {
                double residuo;
                in >> residuo >> c.iteracoes;
            }
        }
        else if (k == "fim")
        {
            casos.push_back(c);
        }
        else if
        (
            !ref::leLinhaCasa(k, in, c.casas)
         && !ref::leLinhaEstado(k, in, c.estado, ez)
         && !ref::leLinhaResultado(k, in, c.esperado)
        )
        {
            std::fprintf(stderr, "linha desconhecida: %s\n", k.c_str());
            CHECK(false);
        }
    }
    return casos;
}

void comparaCaso(const Caso& c, ref::Diferencas& dif)
{
    mqc::ResultadoCasa r;
    bool lancou = false;
    try
    {
        r = mqc::resolve
        (
            c.casas.at(0), c.transiente ? &c.estado : nullptr, c.dt, c.tol,
            c.maxIter
        );
    }
    catch (const std::exception&)
    {
        lancou = true;
    }
    if (lancou != c.erro)
    {
        std::fprintf
        (
            stderr, "%s: Python %s, C++ %s\n", c.id.c_str(),
            c.erro ? "recusou" : "resolveu", lancou ? "recusou" : "resolveu"
        );
        CHECK(lancou == c.erro);
        return;
    }
    if (c.erro)
    {
        return;
    }

    if (r.iteracoesNewton != c.iteracoes)
    {
        std::fprintf
        (
            stderr, "%s: iteracoes Newton C++ %d, Python %d\n",
            c.id.c_str(), r.iteracoesNewton, c.iteracoes
        );
    }
    CHECK(r.iteracoesNewton == c.iteracoes);
    ref::comparaResultadoCasa(r, c.esperado, c.id, dif);
}

void testaLinear()
{
    // [2 1; 1 3] x = [4 7]  ->  x = [1 2]
    const auto x = mqc::resolveLinear({{2, 1}, {1, 3}}, {4, 7});
    CHECK_PROXIMO(x[0], 1.0, 1e-14);
    CHECK_PROXIMO(x[1], 2.0, 1e-14);

    // Pivo zero na diagonal exige troca de linhas
    const auto y = mqc::resolveLinear({{0, 1}, {1, 0}}, {3, 5});
    CHECK_PROXIMO(y[0], 5.0, 1e-14);
    CHECK_PROXIMO(y[1], 3.0, 1e-14);

    bool lancou = false;
    try
    {
        mqc::resolveLinear({{1, 2}, {2, 4}}, {1, 2});
    }
    catch (const std::runtime_error&)
    {
        lancou = true;
    }
    CHECK(lancou);
}

} // namespace

int main()
{
    testaLinear();

    const std::vector<Caso> casos =
        leCasos(std::string(MQC_DIR_DADOS) + "/referencia_zonas.txt");
    CHECK(casos.size() > 55);

    ref::Diferencas dif;
    int ok = 0, erro = 0;
    for (const Caso& c : casos)
    {
        comparaCaso(c, dif);
        (c.erro ? erro : ok)++;
    }
    CHECK(ok >= 39);
    CHECK(erro >= 18);
    std::printf
    (
        "%d casos ok, %d de erro; maior |dT| = %.3g K, maior |dP| = %.3g W\n",
        ok, erro, dif.maxT, dif.maxP
    );

    // Zona-reservatorio (ar imposto) e porao enterrado
    // (verificacao/termica/gera_referencia_reservatorio_cpp.py)
    const std::vector<Caso> reservatorio = leCasos
    (
        std::string(MQC_DIR_DADOS) + "/referencia_zonas_reservatorio.txt"
    );
    CHECK(reservatorio.size() == 41);
    ref::Diferencas difRes;
    int okRes = 0, erroRes = 0;
    for (const Caso& c : reservatorio)
    {
        comparaCaso(c, difRes);
        (c.erro ? erroRes : okRes)++;
    }
    CHECK(okRes == 37);
    CHECK(erroRes == 4);
    std::printf
    (
        "reservatorio: %d casos ok, %d de erro; maior |dT| = %.3g K, "
        "maior |dP| = %.3g W\n",
        okRes, erroRes, difRes.maxT, difRes.maxP
    );
    return mqcTeste::resultado();
}
