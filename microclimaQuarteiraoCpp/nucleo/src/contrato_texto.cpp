#include "mqc/contrato_texto.hpp"

#include <cmath>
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
    if (chave != "zona" && chave != "comp" && chave != "cfd" && chave != "lig")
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
    if (casa.zonas.empty())
    {
        throw std::invalid_argument("linha '" + chave + "' antes de 'zona'");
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
        std::array<double, 4> w;
        in >> patch >> w[0] >> w[1] >> w[2] >> w[3];
        if (!in.fail())
        {
            validaPesosDeclarados(patch, w);
            if (!contrato.pesos.emplace(patch, w).second)
            {
                throw std::invalid_argument("pesos repetidos para " + patch);
            }
        }
        return true;
    }
    return leLinhaCasa(chave, in, contrato.contrato.casas);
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
