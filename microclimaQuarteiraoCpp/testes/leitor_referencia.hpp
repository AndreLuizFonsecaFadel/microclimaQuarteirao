#pragma once

// Leitura e comparacao das referencias geradas pelo oraculo Python
// (verificacao/termica/gera_referencia_zonas_cpp.py documenta o formato de
// linha). Compartilhado por teste_zonas e teste_glue.

#include "mqc/zonas.hpp"
#include "teste_minimo.hpp"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <optional>
#include <sstream>
#include <string>
#include <vector>

namespace ref
{

// Paridade declarada em D96: |dT| <= ~1e-6 K. As duas implementacoes fazem as
// mesmas operacoes, entao a diferenca observada e bem menor; a tolerancia fica
// no valor do contrato para nao esconder regressao nem depender do compilador.
constexpr double tolTemperaturaK = 1e-6;
constexpr double tolPotenciaW = 1e-4;

inline std::optional<double> opt(const std::string& s)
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

struct EsperadoCasa
{
    std::vector<EsperadoZona> zonas;
    std::vector<EsperadoLig> ligs;
};

// casa / zona / comp / cfd / lig. Devolve false se a linha for de outro tipo.
inline bool leLinhaCasa
(
    const std::string& k, std::istringstream& in, std::vector<mqc::Casa>& casas
)
{
    if (k == "casa")
    {
        casas.emplace_back();
        in >> casas.back().nome >> casas.back().trocaArInterzonalKgS;
    }
    else if (k == "zona")
    {
        mqc::Zona z;
        in >> z.nome >> z.volumeArM3 >> z.condicoes.renovacoesArH
           >> z.condicoes.rhoArKgM3 >> z.condicoes.cpArJKgK
           >> z.condicoes.ganhoInternoConvectivoW
           >> z.condicoes.fracaoSolarTransmitidaDiretaAoAr
           >> z.condicoes.distribuicaoSolarInterna;
        casas.back().zonas.push_back(z);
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
        casas.back().zonas.back().componentes.push_back(p);
    }
    else if (k == "cfd")
    {
        std::string patch;
        in >> patch;
        casas.back().zonas.back().componentes.back().patchCfd = patch;
    }
    else if (k == "lig")
    {
        mqc::Ligacao l;
        std::string cap;
        in >> l.nome >> l.zonaA >> l.zonaB >> l.areaM2
           >> l.resistenciaCondutivaM2KW >> cap >> l.hZonaAWm2K
           >> l.hZonaBWm2K >> l.emissividadeZonaA >> l.emissividadeZonaB;
        l.capacidadeArealJm2K = opt(cap);
        casas.back().ligacoes.push_back(l);
    }
    else
    {
        return false;
    }
    return true;
}

// est / esup. `ez` aponta para a ultima zona do estado.
inline bool leLinhaEstado
(
    const std::string& k, std::istringstream& in, mqc::EstadoCasa& estado,
    mqc::EstadoZona*& ez
)
{
    if (k == "est")
    {
        std::string nome;
        in >> nome;
        ez = &estado[nome];
        in >> ez->tArInternoK;
    }
    else if (k == "esup")
    {
        std::string nome, te, ti;
        in >> nome >> te >> ti;
        ez->superficies[nome] = {opt(te), opt(ti)};
    }
    else
    {
        return false;
    }
    return true;
}

// rzona / rsup / rlig
inline bool leLinhaResultado
(
    const std::string& k, std::istringstream& in, EsperadoCasa& esperado
)
{
    if (k == "rzona")
    {
        EsperadoZona z;
        in >> z.nome >> z.tAr;
        esperado.zonas.push_back(z);
    }
    else if (k == "rsup")
    {
        EsperadoSup s;
        std::string te;
        in >> s.nome >> te >> s.tInt;
        s.tExt = opt(te);
        esperado.zonas.back().sup.push_back(s);
    }
    else if (k == "rlig")
    {
        EsperadoLig l;
        in >> l.nome >> l.a >> l.b >> l.potencia;
        esperado.ligs.push_back(l);
    }
    else
    {
        return false;
    }
    return true;
}

struct Diferencas
{
    double maxT = 0, maxP = 0;
};

inline void comparaTemperatura
(
    double obtido, double esperado, const std::string& onde, Diferencas& dif
)
{
    const double d = std::fabs(obtido - esperado);
    dif.maxT = std::max(dif.maxT, d);
    if (!(d <= tolTemperaturaK))
    {
        std::fprintf
        (
            stderr, "%s: obtido %.12g esperado %.12g\n",
            onde.c_str(), obtido, esperado
        );
        CHECK(d <= tolTemperaturaK);
    }
}

// Temperaturas das zonas e potencias das interfaces contra o esperado
inline void comparaResultadoCasa
(
    const mqc::ResultadoCasa& r, const EsperadoCasa& e, const std::string& id,
    Diferencas& dif
)
{
    CHECK(r.zonas.size() == e.zonas.size());
    CHECK(r.interfaces.size() == e.ligs.size());
    if (r.zonas.size() != e.zonas.size() || r.interfaces.size() != e.ligs.size())
    {
        return;
    }
    for (std::size_t iz = 0; iz < e.zonas.size(); ++iz)
    {
        const EsperadoZona& ez = e.zonas[iz];
        const mqc::ResultadoZona& z = r.zonas[iz];
        CHECK(z.nome == ez.nome);
        comparaTemperatura(z.tArInternoK, ez.tAr, id + " " + ez.nome + " T ar", dif);
        CHECK(z.superficies.size() == ez.sup.size());
        if (z.superficies.size() != ez.sup.size())
        {
            continue;
        }
        for (std::size_t is = 0; is < ez.sup.size(); ++is)
        {
            const EsperadoSup& es = ez.sup[is];
            CHECK(z.superficies[is].nome == es.nome);
            CHECK(z.superficies[is].tFaceExternaK.has_value()
                  == es.tExt.has_value());
            if (es.tExt && z.superficies[is].tFaceExternaK)
            {
                comparaTemperatura
                (
                    *z.superficies[is].tFaceExternaK, *es.tExt,
                    id + " " + es.nome + " T ext", dif
                );
            }
            comparaTemperatura
            (
                z.superficies[is].tFaceInternaK, es.tInt,
                id + " " + es.nome + " T int", dif
            );
        }
    }
    for (std::size_t il = 0; il < e.ligs.size(); ++il)
    {
        const double obtido = r.interfaces[il].potenciaAParaBW;
        const double d = std::fabs(obtido - e.ligs[il].potencia);
        dif.maxP = std::max(dif.maxP, d);
        CHECK(r.interfaces[il].nome == e.ligs[il].nome);
        if (!(d <= tolPotenciaW))
        {
            std::fprintf
            (
                stderr, "%s: potencia %s obtido %.12g esperado %.12g\n",
                id.c_str(), e.ligs[il].nome.c_str(), obtido, e.ligs[il].potencia
            );
        }
        CHECK(d <= tolPotenciaW);
    }
}

} // namespace ref
