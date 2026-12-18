#include "mqc/zonas.hpp"

#include <cmath>
#include <stdexcept>
#include <unordered_map>
#include <unordered_set>

#include "mqc/linear.hpp"

namespace mqc
{

namespace
{

[[noreturn]] void invalido(const std::string& msg)
{
    throw std::invalid_argument(msg);
}

[[noreturn]] void numerico(const std::string& msg)
{
    throw std::runtime_error(msg);
}

double capacidadeAreal(const std::optional<double>& c, const std::string& nome)
{
    if (!c || !(*c > 0.0))
    {
        invalido("capacidade areal ausente ou nao positiva em " + nome);
    }
    return *c;
}

// Componente fisico de uma superficie interna: componentes da zona ou a face
// de uma interface vista desta zona
struct SuperficieInterna
{
    double areaM2;
    double emissividade;
    double irradiancia;
    double transmitancia;
    bool janela;
};

struct CompPrep
{
    const Componente* c;
    int iExt, iInt;
    double tExtAnt = 0, tIntAnt = 0;
    double capAreal = 0;
    double ceu4 = 0;
};

struct InterPrep
{
    const Ligacao* lig;
    double areaM2, h, emissividade;
    int i, iOutro = -1;
    double tIntAnt = 0;
    double capAreal = 0;
};

struct ZonaPrep
{
    const Zona* zona;
    int it;
    std::vector<CompPrep> comps;
    std::vector<InterPrep> inter;
    std::vector<int> idxTemp;      // faces internas: componentes, depois interfaces
    std::vector<double> pesosRad;  // area*emissividade, mesma ordem de idxTemp
    double somaPesosRad = 0;
    double areaTotal = 0;
    double tExt = 0;
    double paraAr = 0;
    std::vector<double> depositado;
    double tArAnt = 0;
};

struct Fluxos
{
    double conv, solar, lw;
};

Fluxos fluxosExternos(const CompPrep& p, double ts)
{
    const Componente& c = *p.c;
    Fluxos f;
    if (c.fluxoConveccaoExternoParaSuperficieWm2)
    {
        f.conv = *c.fluxoConveccaoExternoParaSuperficieWm2;
    }
    else
    {
        f.conv = *c.hExternoWm2K*(c.temperaturaExternaK - ts);
    }
    if (c.fluxoSolarAbsorvidoExternoWm2)
    {
        f.solar = *c.fluxoSolarAbsorvidoExternoWm2;
    }
    else
    {
        f.solar = *c.absortanciaSolarExterna*c.irradianciaSolarWm2;
    }
    f.solar -= c.fracaoEvaporativaSolar*std::max(0.0, f.solar);
    f.lw = c.fluxoLwExternoWm2;
    if (c.temperaturaCeuK)
    {
        f.lw += c.emissividadeExterna*sigma*(p.ceu4 - std::pow(ts, 4.0));
    }
    return f;
}

class Modelo
{
public:
    struct AberturaPrep { int zonaA, zonaB; double mdot; };
    std::vector<ZonaPrep> zonas;
    std::vector<AberturaPrep> aberturas;
    std::size_t n = 0;
    bool transiente = false;
    double dt = 0;

    void residuos(const std::vector<double>& v, std::vector<double>& r) const
    {
        for (const ZonaPrep& d : zonas)
        {
            const Zona& zona = *d.zona;
            const CondicoesZona& cond = zona.condicoes;
            const double tar = v[d.it];

            double tmrt4 = 0.0;
            for (std::size_t k = 0; k < d.idxTemp.size(); ++k)
            {
                tmrt4 += d.pesosRad[k]*std::pow(v[d.idxTemp[k]], 4.0);
            }
            tmrt4 = tmrt4/d.somaPesosRad;

            double qAr = 0.0;
            for (std::size_t j = 0; j < d.comps.size(); ++j)
            {
                const CompPrep& p = d.comps[j];
                const Componente& c = *p.c;
                const double tso = v[p.iExt], tsi = v[p.iInt];
                const double qcond = (tso - tsi)/c.resistenciaCondutivaM2KW;
                const Fluxos f = fluxosExternos(p, tso);
                const double conv = c.hInternoWm2K*(tsi - tar);
                const double rad = c.emissividadeInterna*sigma
                    *(std::pow(tsi, 4.0) - tmrt4);
                double rext = f.conv + f.solar + f.lw - qcond;
                double rint = qcond + d.depositado[j] - conv - rad;
                if (transiente)
                {
                    const double cap = fatorCapacidade*p.capAreal/dt;
                    rext -= cap*(tso - p.tExtAnt);
                    rint -= cap*(tsi - p.tIntAnt);
                }
                r[p.iExt] = rext;
                r[p.iInt] = rint;
                qAr += c.areaM2*conv;
            }
            for (std::size_t j = 0; j < d.inter.size(); ++j)
            {
                const InterPrep& p = d.inter[j];
                const double face = v[p.i];
                const double qcond = (v[p.iOutro] - face)
                    /p.lig->resistenciaCondutivaM2KW;
                const double conv = p.h*(face - tar);
                const double rad = p.emissividade*sigma
                    *(std::pow(face, 4.0) - tmrt4);
                double ri = qcond + d.depositado[d.comps.size() + j] - conv - rad;
                if (transiente)
                {
                    ri -= fatorCapacidade*p.capAreal*(face - p.tIntAnt)/dt;
                }
                r[p.i] = ri;
                qAr += p.areaM2*conv;
            }
            if (cond.temperaturaArImpostaK)
            {
                r[d.it] = tar - *cond.temperaturaArImpostaK;
                continue;
            }
            const double mdot =
                cond.renovacoesArH*zona.volumeArM3*cond.rhoArKgM3/3600.0;
            qAr += mdot*cond.cpArJKgK*(d.tExt - tar);
            qAr += cond.ganhoInternoConvectivoW + d.paraAr;
            for (const AberturaPrep& a : aberturas)
            {
                if (a.zonaA == static_cast<int>(&d - zonas.data()))
                {
                    const ZonaPrep& outra = zonas[a.zonaB];
                    qAr += std::abs(a.mdot)*cond.cpArJKgK*(v[outra.it] - tar);
                }
                else if (a.zonaB == static_cast<int>(&d - zonas.data()))
                {
                    const ZonaPrep& outra = zonas[a.zonaA];
                    qAr += std::abs(a.mdot)*cond.cpArJKgK*(v[outra.it] - tar);
                }
            }
            if (transiente)
            {
                const double cap =
                    zona.volumeArM3*cond.rhoArKgM3*cond.cpArJKgK;
                qAr -= cap*(tar - d.tArAnt)/dt;
            }
            r[d.it] = qAr/d.areaTotal;
        }
    }
};

} // namespace

ResultadoCasa resolve
(
    const Casa& casa,
    const EstadoCasa* anterior,
    std::optional<double> deltaTS,
    double tolerancia,
    int maxIter
)
{
    if (casa.zonas.empty())
    {
        invalido("casa sem zonas");
    }
    std::unordered_map<std::string, std::size_t> indiceZona;
    for (std::size_t iz = 0; iz < casa.zonas.size(); ++iz)
    {
        if (!indiceZona.emplace(casa.zonas[iz].nome, iz).second)
        {
            invalido("nomes de zona duplicados");
        }
    }
    if ((anterior == nullptr) != !deltaTS)
    {
        invalido("estado anterior e delta_t_s devem ser informados juntos");
    }
    const bool transiente = anterior != nullptr;
    if (transiente)
    {
        if (!(*deltaTS > 0.0))
        {
            invalido("delta_t_s deve ser positivo");
        }
        if (anterior->empty())
        {
            invalido("estado anterior sem zonas em " + casa.nome);
        }
        if (anterior->size() != casa.zonas.size())
        {
            invalido("estado anterior nao corresponde as zonas");
        }
        for (const Zona& z : casa.zonas)
        {
            if (anterior->find(z.nome) == anterior->end())
            {
                invalido("estado anterior nao corresponde as zonas");
            }
        }
    }
    if (casa.trocaArInterzonalKgS != 0)
    {
        invalido("troca de ar interzonal nao implementada");
    }

    Modelo modelo;
    modelo.transiente = transiente;
    modelo.dt = transiente ? *deltaTS : 0.0;
    modelo.zonas.resize(casa.zonas.size());

    std::unordered_set<std::string> nomesAbertura;
    for (const AberturaAr& a : casa.aberturasAr)
    {
        const auto ia = indiceZona.find(a.zonaA);
        const auto ib = indiceZona.find(a.zonaB);
        if (!nomesAbertura.insert(a.nome).second || a.nome.empty()
            || ia == indiceZona.end() || ib == indiceZona.end() || ia == ib
            || !std::isfinite(a.vazaoMassaKgS))
        {
            invalido("abertura de ar invalida: " + a.nome);
        }
        modelo.aberturas.push_back
        (
            {static_cast<int>(ia->second), static_cast<int>(ib->second),
             a.vazaoMassaKgS}
        );
    }

    // Ligacoes: cada uma vira uma face em cada zona
    std::vector<std::vector<std::size_t>> ligsDaZona(casa.zonas.size());
    std::unordered_set<std::string> vistos;
    for (std::size_t il = 0; il < casa.ligacoes.size(); ++il)
    {
        const Ligacao& lig = casa.ligacoes[il];
        if (!vistos.insert(lig.nome).second)
        {
            invalido("nome de interface duplicado: " + lig.nome);
        }
        const auto a = indiceZona.find(lig.zonaA);
        const auto b = indiceZona.find(lig.zonaB);
        if (a == indiceZona.end() || b == indiceZona.end() || lig.zonaA == lig.zonaB)
        {
            invalido("interface liga zonas invalidas: " + lig.nome);
        }
        if (!(lig.areaM2 > 0) || !(lig.resistenciaCondutivaM2KW > 0))
        {
            invalido("interface com area ou resistencia invalida: " + lig.nome);
        }
        capacidadeAreal(lig.capacidadeArealJm2K, lig.nome);
        ligsDaZona[a->second].push_back(il);
        ligsDaZona[b->second].push_back(il);
    }

    std::vector<double> x;
    // (ligacao, zona) -> indice da incognita da face interna
    std::unordered_map<std::string, int> indiceFace;

    for (std::size_t iz = 0; iz < casa.zonas.size(); ++iz)
    {
        const Zona& zona = casa.zonas[iz];
        ZonaPrep& d = modelo.zonas[iz];
        d.zona = &zona;

        std::unordered_set<std::string> nomesSup;
        for (const Componente& c : zona.componentes)
        {
            nomesSup.insert(c.nome);
        }
        for (std::size_t il : ligsDaZona[iz])
        {
            nomesSup.insert(casa.ligacoes[il].nome);
        }
        if (nomesSup.size() != zona.componentes.size() + ligsDaZona[iz].size())
        {
            invalido("nomes de superficies duplicados em " + zona.nome);
        }

        double areaExt = 0.0;
        for (const Componente& c : zona.componentes)
        {
            if (c.orientacao != "solo")
            {
                areaExt += c.areaM2;
            }
        }
        const std::optional<double>& tImposta =
            zona.condicoes.temperaturaArImpostaK;
        if (tImposta && !(std::isfinite(*tImposta) && *tImposta > 180.0
                          && *tImposta < 500.0))
        {
            invalido("temperatura de ar imposta invalida em " + zona.nome);
        }
        if (areaExt > 0)
        {
            double somaTExt = 0.0;
            for (const Componente& c : zona.componentes)
            {
                if (c.orientacao != "solo")
                {
                    somaTExt += c.areaM2*c.temperaturaExternaK;
                }
            }
            d.tExt = somaTExt/areaExt;
        }
        else if (tImposta)
        {
            d.tExt = *tImposta;
        }
        else if (!zona.componentes.empty()
              && zona.condicoes.renovacoesArH == 0)
        {
            // zona enterrada sem renovacao: a T externa nao entra no balanco
            double areaSolo = 0.0, somaTSolo = 0.0;
            for (const Componente& c : zona.componentes)
            {
                areaSolo += c.areaM2;
                somaTSolo += c.areaM2*c.temperaturaExternaK;
            }
            d.tExt = somaTSolo/areaSolo;
        }
        else
        {
            invalido("zona sem superficie externa: " + zona.nome);
        }

        // Superficies internas: componentes, depois interfaces (lado desta zona)
        std::vector<SuperficieInterna> todas;
        for (const Componente& c : zona.componentes)
        {
            todas.push_back
            (
                {c.areaM2, c.emissividadeInterna, c.irradianciaSolarWm2,
                 c.transmitanciaSolar, c.tipo == "janela"}
            );
        }
        for (std::size_t il : ligsDaZona[iz])
        {
            const Ligacao& lig = casa.ligacoes[il];
            const bool ladoA = zona.nome == lig.zonaA;
            todas.push_back
            (
                {lig.areaM2,
                 ladoA ? lig.emissividadeZonaA : lig.emissividadeZonaB,
                 0.0, 0.0, false}
            );
        }
        d.areaTotal = 0.0;
        for (const SuperficieInterna& s : todas)
        {
            d.areaTotal += s.areaM2;
        }
        if (!(d.areaTotal > 0) || !(zona.volumeArM3 > 0))
        {
            invalido("area ou volume nao positivo em " + zona.nome);
        }

        // Solar interno
        const CondicoesZona& cond = zona.condicoes;
        double transmitido = 0.0;
        for (const SuperficieInterna& s : todas)
        {
            transmitido += s.areaM2*s.irradiancia*s.transmitancia;
        }
        d.paraAr = transmitido*cond.fracaoSolarTransmitidaDiretaAoAr;
        const double paraSuperficies = transmitido - d.paraAr;
        if (cond.distribuicaoSolarInterna != "proporcional_area_opaca")
        {
            invalido("distribuicao solar interna nao implementada");
        }
        double areaOpaca = 0.0;
        for (const SuperficieInterna& s : todas)
        {
            if (!s.janela)
            {
                areaOpaca += s.areaM2;
            }
        }
        d.depositado.assign(todas.size(), 0.0);
        for (std::size_t i = 0; i < todas.size(); ++i)
        {
            if (!todas[i].janela)
            {
                d.depositado[i] = paraSuperficies/areaOpaca;
            }
        }

        const EstadoZona* ant = nullptr;
        if (transiente)
        {
            ant = &anterior->at(zona.nome);
            auto procura = [&](const std::string& nome)
            {
                const auto it = ant->superficies.find(nome);
                if (it == ant->superficies.end())
                {
                    invalido("estado anterior incompleto em " + zona.nome);
                }
                return &it->second;
            };
            for (const Componente& c : zona.componentes)
            {
                procura(c.nome);
            }
            for (std::size_t il : ligsDaZona[iz])
            {
                procura(casa.ligacoes[il].nome);
            }
            d.tArAnt = ant->tArInternoK;
        }

        d.it = static_cast<int>(x.size());
        x.push_back(transiente ? ant->tArInternoK : d.tExt);

        for (const Componente& c : zona.componentes)
        {
            capacidadeAreal(c.capacidadeArealJm2K, c.nome);
            CompPrep p;
            p.c = &c;
            p.capAreal = *c.capacidadeArealJm2K;
            if (!c.fluxoConveccaoExternoParaSuperficieWm2 && !c.hExternoWm2K)
            {
                invalido("falta h externo em " + c.nome);
            }
            if (!c.fluxoSolarAbsorvidoExternoWm2 && !c.absortanciaSolarExterna)
            {
                invalido("falta absortancia solar em " + c.nome);
            }
            if (c.fracaoEvaporativaSolar < 0 || c.fracaoEvaporativaSolar > 1)
            {
                invalido("fracao evaporativa fora de [0, 1] em " + c.nome);
            }
            if (c.temperaturaCeuK)
            {
                p.ceu4 = std::pow(*c.temperaturaCeuK, 4.0);
            }
            double tExtIni = c.temperaturaExternaK, tIntIni = d.tExt;
            if (transiente)
            {
                const EstadoSuperficie& s = ant->superficies.at(c.nome);
                if (!s.tFaceExternaK || !s.tFaceInternaK)
                {
                    invalido("estado anterior incompleto em " + zona.nome);
                }
                p.tExtAnt = tExtIni = *s.tFaceExternaK;
                p.tIntAnt = tIntIni = *s.tFaceInternaK;
            }
            p.iExt = static_cast<int>(x.size());
            x.push_back(tExtIni);
            p.iInt = static_cast<int>(x.size());
            x.push_back(tIntIni);
            d.comps.push_back(p);
        }
        for (std::size_t il : ligsDaZona[iz])
        {
            const Ligacao& lig = casa.ligacoes[il];
            const bool ladoA = zona.nome == lig.zonaA;
            InterPrep p;
            p.lig = &lig;
            p.areaM2 = lig.areaM2;
            p.h = ladoA ? lig.hZonaAWm2K : lig.hZonaBWm2K;
            p.emissividade = ladoA ? lig.emissividadeZonaA : lig.emissividadeZonaB;
            p.capAreal = *lig.capacidadeArealJm2K;
            double tIni = d.tExt;
            if (transiente)
            {
                const EstadoSuperficie& s = ant->superficies.at(lig.nome);
                if (!s.tFaceInternaK)
                {
                    invalido("estado anterior incompleto em " + zona.nome);
                }
                p.tIntAnt = tIni = *s.tFaceInternaK;
            }
            p.i = static_cast<int>(x.size());
            x.push_back(tIni);
            indiceFace[lig.nome + "\n" + zona.nome] = p.i;
            d.inter.push_back(p);
        }

        for (const CompPrep& p : d.comps)
        {
            d.idxTemp.push_back(p.iInt);
        }
        for (const InterPrep& p : d.inter)
        {
            d.idxTemp.push_back(p.i);
        }
        for (const SuperficieInterna& s : todas)
        {
            d.pesosRad.push_back(s.areaM2*s.emissividade);
        }
        d.somaPesosRad = 0.0;
        for (double w : d.pesosRad)
        {
            d.somaPesosRad += w;
        }
    }
    for (ZonaPrep& d : modelo.zonas)
    {
        for (InterPrep& p : d.inter)
        {
            const std::string& outro =
                d.zona->nome == p.lig->zonaA ? p.lig->zonaB : p.lig->zonaA;
            p.iOutro = indiceFace.at(p.lig->nome + "\n" + outro);
        }
    }

    const std::size_t N = x.size();
    modelo.n = N;
    std::vector<double> r(N), rp(N), rc(N);
    std::vector<std::vector<double>> jac(N, std::vector<double>(N));
    double nr = 0.0;
    int it = 0;
    bool convergiu = false;
    for (it = 0; it < maxIter; ++it)
    {
        modelo.residuos(x, r);
        nr = norma(r);
        if (nr < tolerancia)
        {
            convergiu = true;
            break;
        }
        for (std::size_t j = 0; j < N; ++j)
        {
            std::vector<double> xp = x;
            xp[j] += passoJacobianoK;
            modelo.residuos(xp, rp);
            for (std::size_t i = 0; i < N; ++i)
            {
                jac[i][j] = (rp[i] - r[i])/passoJacobianoK;
            }
        }
        std::vector<double> menosR(N);
        for (std::size_t i = 0; i < N; ++i)
        {
            menosR[i] = -r[i];
        }
        const std::vector<double> dx = resolveLinear(jac, menosR);

        double passo = 1.0;
        bool aceito = false;
        std::vector<double> candidato(N);
        while (passo >= passoMinimoBusca)
        {
            double mn = 1e300, mx = -1e300;
            for (std::size_t i = 0; i < N; ++i)
            {
                candidato[i] = x[i] + passo*dx[i];
                mn = std::min(mn, candidato[i]);
                mx = std::max(mx, candidato[i]);
            }
            if (mn > tMinimaK && mx < tMaximaK)
            {
                modelo.residuos(candidato, rc);
                if (norma(rc) < nr)
                {
                    x = candidato;
                    aceito = true;
                    break;
                }
            }
            passo *= 0.5;
        }
        if (!aceito)
        {
            numerico("Newton nao reduziu o residuo em " + casa.nome);
        }
    }
    if (!convergiu)
    {
        numerico("modelo multizona nao convergiu em " + casa.nome);
    }
    for (double v : x)
    {
        if (!std::isfinite(v))
        {
            numerico("temperatura nao finita");
        }
    }

    ResultadoCasa res;
    res.nome = casa.nome;
    res.residuoMaximoFinalWm2 = nr;
    res.iteracoesNewton = it;
    for (const ZonaPrep& d : modelo.zonas)
    {
        ResultadoZona rz;
        rz.nome = d.zona->nome;
        rz.tArInternoK = x[d.it];
        for (const CompPrep& p : d.comps)
        {
            rz.superficies.push_back({p.c->nome, x[p.iExt], x[p.iInt]});
        }
        for (const InterPrep& p : d.inter)
        {
            rz.superficies.push_back({p.lig->nome, std::nullopt, x[p.i]});
        }
        res.zonas.push_back(std::move(rz));
    }
    for (const Ligacao& lig : casa.ligacoes)
    {
        const double a = x[indiceFace.at(lig.nome + "\n" + lig.zonaA)];
        const double b = x[indiceFace.at(lig.nome + "\n" + lig.zonaB)];
        res.interfaces.push_back
        (
            {lig.nome, lig.zonaA, lig.zonaB,
             lig.areaM2*(a - b)/lig.resistenciaCondutivaM2KW}
        );
    }
    return res;
}

EstadoCasa estadoDe(const ResultadoCasa& resultado)
{
    EstadoCasa estado;
    for (const ResultadoZona& z : resultado.zonas)
    {
        EstadoZona ez;
        ez.tArInternoK = z.tArInternoK;
        for (const ResultadoSuperficie& s : z.superficies)
        {
            ez.superficies[s.nome] = {s.tFaceExternaK, s.tFaceInternaK};
        }
        estado[z.nome] = std::move(ez);
    }
    return estado;
}

} // namespace mqc
