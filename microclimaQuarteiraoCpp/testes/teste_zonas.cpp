#include "mqc/linear.hpp"
#include "mqc/zonas.hpp"
#include "teste_minimo.hpp"

#include <algorithm>
#include <cstdio>
#include <fstream>
#include <sstream>
#include <stdexcept>
#include <string>

// Compara o solver de zonas com a referencia gravada pelo oraculo Python
// (verificacao/termica/gera_referencia_zonas_cpp.py; formato descrito la).
namespace
{

// Paridade declarada em D96: |dT| <= ~1e-6 K. As duas implementacoes fazem as
// mesmas operacoes, entao a diferenca observada e bem menor; a tolerancia fica
// no valor do contrato para nao esconder regressao nem depender do compilador.
constexpr double tolTemperaturaK = 1e-6;
constexpr double tolPotenciaW = 1e-4;

std::optional<double> opt(const std::string& s)
{
    if (s == "-")
    {
        return std::nullopt;
    }
    return std::stod(s);
}

struct EsperadoSup
{
    std::string nome;
    std::optional<double> tExt;
    double tInt = 0;
};

struct EsperadoZona
{
    std::string nome;
    double tAr = 0;
    std::vector<EsperadoSup> sup;
};

struct EsperadoLig
{
    std::string nome, a, b;
    double potencia = 0;
};

struct Caso
{
    std::string id;
    bool transiente = false;
    std::optional<double> dt;
    double tol = 0;
    int maxIter = 0;
    mqc::Casa casa;
    mqc::EstadoCasa estado;
    bool erro = false;
    double residuo = 0;
    int iteracoes = 0;
    std::vector<EsperadoZona> zonas;
    std::vector<EsperadoLig> ligs;
};

std::vector<Caso> leCasos(const std::string& caminho)
{
    std::ifstream arq(caminho);
    CHECK(arq.good());
    std::vector<Caso> casos;
    Caso c;
    mqc::EstadoZona* ez = nullptr;
    std::string ezNome;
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
            c.dt = opt(dt);
            c.tol = std::stod(tol);
        }
        else if (k == "casa")
        {
            in >> c.casa.nome >> c.casa.trocaArInterzonalKgS;
        }
        else if (k == "zona")
        {
            mqc::Zona z;
            in >> z.nome >> z.volumeArM3 >> z.condicoes.renovacoesArH
               >> z.condicoes.rhoArKgM3 >> z.condicoes.cpArJKgK
               >> z.condicoes.ganhoInternoConvectivoW
               >> z.condicoes.fracaoSolarTransmitidaDiretaAoAr
               >> z.condicoes.distribuicaoSolarInterna;
            c.casa.zonas.push_back(z);
        }
        else if (k == "comp")
        {
            mqc::Componente p;
            std::string cap, fconv, fsol, abs, hext, flw, ceu, eext;
            in >> p.nome >> p.tipo >> p.orientacao >> p.areaM2
               >> p.temperaturaExternaK >> p.resistenciaCondutivaM2KW
               >> p.hInternoWm2K >> p.emissividadeInterna
               >> p.irradianciaSolarWm2 >> p.transmitanciaSolar
               >> cap >> fconv >> fsol >> abs >> hext >> flw >> ceu >> eext;
            p.capacidadeArealJm2K = opt(cap);
            p.fluxoConveccaoExternoParaSuperficieWm2 = opt(fconv);
            p.fluxoSolarAbsorvidoExternoWm2 = opt(fsol);
            p.absortanciaSolarExterna = opt(abs);
            p.hExternoWm2K = opt(hext);
            p.fluxoLwExternoWm2 = opt(flw).value_or(0.0);
            p.temperaturaCeuK = opt(ceu);
            p.emissividadeExterna = opt(eext).value_or(0.9);
            c.casa.zonas.back().componentes.push_back(p);
        }
        else if (k == "lig")
        {
            mqc::Ligacao l;
            std::string cap;
            in >> l.nome >> l.zonaA >> l.zonaB >> l.areaM2
               >> l.resistenciaCondutivaM2KW >> cap >> l.hZonaAWm2K
               >> l.hZonaBWm2K >> l.emissividadeZonaA >> l.emissividadeZonaB;
            l.capacidadeArealJm2K = opt(cap);
            c.casa.ligacoes.push_back(l);
        }
        else if (k == "est")
        {
            in >> ezNome;
            ez = &c.estado[ezNome];
            in >> ez->tArInternoK;
        }
        else if (k == "esup")
        {
            std::string nome, te, ti;
            in >> nome >> te >> ti;
            ez->superficies[nome] = {opt(te), opt(ti)};
        }
        else if (k == "res")
        {
            std::string r;
            in >> r;
            c.erro = r == "erro";
            if (!c.erro)
            {
                in >> c.residuo >> c.iteracoes;
            }
        }
        else if (k == "rzona")
        {
            EsperadoZona z;
            in >> z.nome >> z.tAr;
            c.zonas.push_back(z);
        }
        else if (k == "rsup")
        {
            EsperadoSup s;
            std::string te;
            in >> s.nome >> te >> s.tInt;
            s.tExt = opt(te);
            c.zonas.back().sup.push_back(s);
        }
        else if (k == "rlig")
        {
            EsperadoLig l;
            in >> l.nome >> l.a >> l.b >> l.potencia;
            c.ligs.push_back(l);
        }
        else if (k == "fim")
        {
            casos.push_back(c);
        }
    }
    return casos;
}

struct Diferencas
{
    double maxT = 0, maxP = 0;
};

void comparaCaso(const Caso& c, Diferencas& dif)
{
    mqc::ResultadoCasa r;
    bool lancou = false;
    try
    {
        r = mqc::resolve
        (
            c.casa, c.transiente ? &c.estado : nullptr, c.dt, c.tol, c.maxIter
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
    CHECK(r.zonas.size() == c.zonas.size());
    CHECK(r.interfaces.size() == c.ligs.size());
    if (r.zonas.size() != c.zonas.size() || r.interfaces.size() != c.ligs.size())
    {
        return;
    }

    auto compara = [&](double obtido, double esperado, const std::string& onde)
    {
        const double d = std::fabs(obtido - esperado);
        dif.maxT = std::max(dif.maxT, d);
        if (!(d <= tolTemperaturaK))
        {
            std::fprintf
            (
                stderr, "%s: %s obtido %.12g esperado %.12g\n",
                c.id.c_str(), onde.c_str(), obtido, esperado
            );
            CHECK(d <= tolTemperaturaK);
        }
    };

    for (std::size_t iz = 0; iz < c.zonas.size(); ++iz)
    {
        const EsperadoZona& e = c.zonas[iz];
        const mqc::ResultadoZona& z = r.zonas[iz];
        CHECK(z.nome == e.nome);
        compara(z.tArInternoK, e.tAr, e.nome + " T ar");
        CHECK(z.superficies.size() == e.sup.size());
        if (z.superficies.size() != e.sup.size())
        {
            continue;
        }
        for (std::size_t is = 0; is < e.sup.size(); ++is)
        {
            CHECK(z.superficies[is].nome == e.sup[is].nome);
            CHECK(z.superficies[is].tFaceExternaK.has_value()
                  == e.sup[is].tExt.has_value());
            if (e.sup[is].tExt && z.superficies[is].tFaceExternaK)
            {
                compara
                (
                    *z.superficies[is].tFaceExternaK, *e.sup[is].tExt,
                    e.sup[is].nome + " T ext"
                );
            }
            compara
            (
                z.superficies[is].tFaceInternaK, e.sup[is].tInt,
                e.sup[is].nome + " T int"
            );
        }
    }
    for (std::size_t il = 0; il < c.ligs.size(); ++il)
    {
        const double d = std::fabs
        (
            r.interfaces[il].potenciaAParaBW - c.ligs[il].potencia
        );
        dif.maxP = std::max(dif.maxP, d);
        CHECK(r.interfaces[il].nome == c.ligs[il].nome);
        if (!(d <= tolPotenciaW))
        {
            std::fprintf
            (
                stderr, "%s: potencia %s obtido %.12g esperado %.12g\n",
                c.id.c_str(), c.ligs[il].nome.c_str(),
                r.interfaces[il].potenciaAParaBW, c.ligs[il].potencia
            );
        }
        CHECK(d <= tolPotenciaW);
    }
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

    Diferencas dif;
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
    return mqcTeste::resultado();
}
