#include "mqc/contrato_texto.hpp"

#include <cmath>
#include <set>
#include <stdexcept>

namespace mqc
{

std::optional<double> leOpcional(const std::string& s)
{
    if (s == "-")
    {
        return std::nullopt;
    }
    std::size_t usados = 0;
    const double v = std::stod(s, &usados);
    if (usados != s.size())
    {
        throw std::invalid_argument("numero ilegivel: " + s);
    }
    return v;
}

namespace
{

// Numero completo e finito; "1x", "nan" e "inf" nao passam
double leNumero(const std::string& s)
{
    std::size_t usados = 0;
    const double v = std::stod(s, &usados);
    if (usados != s.size() || !std::isfinite(v))
    {
        throw std::invalid_argument("numero ilegivel: " + s);
    }
    return v;
}

int leIndice(const std::string& s)
{
    std::size_t usados = 0;
    const int v = std::stoi(s, &usados);
    if (usados != s.size() || v < 0)
    {
        throw std::invalid_argument("indice ilegivel: " + s);
    }
    return v;
}

} // namespace

bool leLinhaCasa
(
    const std::string& chave, std::istringstream& in, std::vector<Casa>& casas
)
{
    if (chave == "casa")
    {
        casas.emplace_back();
        in >> casas.back().nome >> casas.back().trocaArInterzonalKgS;
        return true;
    }
    if
    (
        chave != "zona" && chave != "fatia" && chave != "arfixo" && chave != "comp"
     && chave != "cfd" && chave != "latente" && chave != "lig" && chave != "abertura"
    )
    {
        return false;
    }
    if (casas.empty())
    {
        throw std::invalid_argument("linha '" + chave + "' antes de 'casa'");
    }
    Casa& casa = casas.back();
    if (chave == "zona")
    {
        Zona z;
        in >> z.nome >> z.volumeArM3 >> z.condicoes.renovacoesArH
           >> z.condicoes.rhoArKgM3 >> z.condicoes.cpArJKgK
           >> z.condicoes.ganhoInternoConvectivoW
           >> z.condicoes.fracaoSolarTransmitidaDiretaAoAr
           >> z.condicoes.distribuicaoSolarInterna;
        casa.zonas.push_back(z);
        return true;
    }
    if (chave == "lig")
    {
        Ligacao l;
        std::string cap;
        in >> l.nome >> l.zonaA >> l.zonaB >> l.areaM2
           >> l.resistenciaCondutivaM2KW >> cap >> l.hZonaAWm2K
           >> l.hZonaBWm2K >> l.emissividadeZonaA >> l.emissividadeZonaB;
        l.capacidadeArealJm2K = leOpcional(cap);
        casa.ligacoes.push_back(l);
        return true;
    }
    if (chave == "abertura")
    {
        AberturaAr a;
        std::string vazao;
        in >> a.nome >> a.zonaA >> a.zonaB >> vazao;
        a.vazaoMassaKgS = leNumero(vazao);
        casa.aberturasAr.push_back(a);
        return true;
    }
    if (casa.zonas.empty())
    {
        throw std::invalid_argument("linha '" + chave + "' antes de 'zona'");
    }
    if (chave == "fatia")
    {
        std::string n;
        in >> n;
        if (!in.fail())
        {
            casa.zonas.back().fatia = leIndice(n);
        }
        return true;
    }
    if (chave == "arfixo")
    {
        std::string t;
        in >> t;
        if (!in.fail())
        {
            casa.zonas.back().condicoes.temperaturaArImpostaK = leNumero(t);
        }
        return true;
    }
    if (chave == "cfd")
    {
        std::string patch;
        in >> patch;
        if (casa.zonas.back().componentes.empty())
        {
            throw std::invalid_argument("linha 'cfd' antes de 'comp'");
        }
        casa.zonas.back().componentes.back().patchCfd = patch;
        return true;
    }
    if (chave == "latente")
    {
        std::string fracao;
        in >> fracao;
        if (casa.zonas.back().componentes.empty())
        {
            throw std::invalid_argument("linha 'latente' antes de 'comp'");
        }
        const double valor = leNumero(fracao);
        if (valor < 0 || valor > 1)
        {
            throw std::invalid_argument("fracao latente fora de [0, 1]");
        }
        casa.zonas.back().componentes.back().fracaoEvaporativaSolar = valor;
        return true;
    }
    Componente p;
    std::string cap, fconv, fsol, abs, hext, flw, ceu, eext;
    in >> p.nome >> p.tipo >> p.orientacao >> p.areaM2
       >> p.temperaturaExternaK >> p.resistenciaCondutivaM2KW
       >> p.hInternoWm2K >> p.emissividadeInterna
       >> p.irradianciaSolarWm2 >> p.transmitanciaSolar
       >> cap >> fconv >> fsol >> abs >> hext >> flw >> ceu >> eext;
    p.capacidadeArealJm2K = leOpcional(cap);
    p.fluxoConveccaoExternoParaSuperficieWm2 = leOpcional(fconv);
    p.fluxoSolarAbsorvidoExternoWm2 = leOpcional(fsol);
    p.absortanciaSolarExterna = leOpcional(abs);
    p.hExternoWm2K = leOpcional(hext);
    p.fluxoLwExternoWm2 = leOpcional(flw).value_or(0.0);
    p.temperaturaCeuK = leOpcional(ceu);
    p.emissividadeExterna = leOpcional(eext).value_or(0.9);
    casa.zonas.back().componentes.push_back(p);
    return true;
}

bool leLinhaContrato
(
    const std::string& chave, std::istringstream& in, ContratoTexto& contrato
)
{
    if (chave == "ceu")
    {
        in >> contrato.contrato.temperaturaCeuK;
        return true;
    }
    if (chave == "corte")
    {
        std::string casa;
        std::array<double, 2> c;
        in >> casa >> c[0] >> c[1];
        contrato.cortes[casa] = c;
        return true;
    }
    if (chave == "pesos")
    {
        std::string patch;
        in >> patch;
        std::vector<double> w;
        std::string campo;
        while (in >> campo)
        {
            w.push_back(leNumero(campo));
        }
        if (patch.empty() || w.empty())
        {
            throw std::invalid_argument("pesos sem patch ou sem valores");
        }
        validaPesosDeclarados(patch, w);
        if (!contrato.pesos.emplace(patch, w).second)
        {
            throw std::invalid_argument("pesos repetidos para " + patch);
        }
        in.clear(std::ios_base::eofbit);
        return true;
    }
    return leLinhaCasa(chave, in, contrato.contrato.casas);
}

void validaPesosContraZonas(const ContratoTexto& contrato)
{
    std::set<ChaveCfd> componentes;
    std::set<std::string> patches;
    for (const Casa& casa : contrato.contrato.casas)
    {
        for (const Zona& zona : casa.zonas)
        {
            for (const Componente& c : zona.componentes)
            {
                if (c.patchCfd)
                {
                    componentes.emplace(*c.patchCfd, fatiaDaZona(zona));
                    patches.insert(*c.patchCfd);
                }
            }
        }
    }
    for (const auto& [patch, pesos] : contrato.pesos)
    {
        if (!patches.count(patch))
        {
            throw std::invalid_argument
            (
                "pesos declarados para patch fora do contrato: " + patch
            );
        }
        for (std::size_t k = 0; k < pesos.size(); ++k)
        {
            if (pesos[k] > 0.0 && !componentes.count({patch, static_cast<int>(k)}))
            {
                throw std::invalid_argument
                (
                    "peso positivo sem zona de fatia " + std::to_string(k)
                  + " em " + patch
                );
            }
        }
    }
}

ContratoTexto leContratoTexto(std::istream& is)
{
    ContratoTexto r;
    std::string linha;
    int numero = 0;
    while (std::getline(is, linha))
    {
        ++numero;
        std::istringstream in(linha);
        std::string chave;
        if (!(in >> chave) || chave[0] == '#')
        {
            continue;
        }
        try
        {
            if (!leLinhaContrato(chave, in, r))
            {
                throw std::invalid_argument("registro desconhecido '" + chave + "'");
            }
            if (in.fail())
            {
                throw std::invalid_argument("campos ilegiveis ou faltando");
            }
            std::string sobra;
            if (in >> sobra)
            {
                throw std::invalid_argument("campo a mais: '" + sobra + "'");
            }
        }
        catch (const std::invalid_argument& e)
        {
            throw std::invalid_argument
            (
                "contrato, linha " + std::to_string(numero) + ": " + e.what()
            );
        }
        catch (const std::out_of_range& e)
        {
            throw std::invalid_argument
            (
                "contrato, linha " + std::to_string(numero) + ": numero fora de faixa"
            );
        }
    }
    if (r.contrato.casas.empty())
    {
        throw std::invalid_argument("contrato sem nenhuma casa");
    }
    return r;
}

} // namespace mqc
