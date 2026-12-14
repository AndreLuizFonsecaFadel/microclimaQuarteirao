#include "mqc/glue.hpp"

#include <algorithm>
#include <cmath>
#include <set>
#include <stdexcept>

namespace mqc
{

namespace
{

[[noreturn]] void invalido(const std::string& msg)
{
    throw std::invalid_argument(msg);
}

// math.isclose do Python
bool proximo(double a, double b, double relTol, double absTol)
{
    return std::fabs(a - b)
        <= std::max(relTol*std::max(std::fabs(a), std::fabs(b)), absTol);
}

std::string chaveTexto(const ChaveCfd& chave)
{
    return "(" + chave.first + ", " + std::to_string(chave.second) + ")";
}

// Chaves (patch, fatia) dos componentes do contrato, na ordem do contrato.
// Duas zonas da mesma fatia com o mesmo patch seriam ambiguas.
std::vector<ChaveCfd> chavesDoContrato(const ContratoZonas& contrato)
{
    std::vector<ChaveCfd> chaves;
    std::set<ChaveCfd> vistas;
    for (const Casa& casa : contrato.casas)
    {
        for (const Zona& zona : casa.zonas)
        {
            const int q = fatiaDaZona(zona);
            for (const Componente& c : zona.componentes)
            {
                if (!c.patchCfd)
                {
                    continue;
                }
                const ChaveCfd chave(*c.patchCfd, q);
                if (!vistas.insert(chave).second)
                {
                    invalido("componente duplicado: " + chaveTexto(chave));
                }
                chaves.push_back(chave);
            }
        }
    }
    return chaves;
}

bool finito(const FaceCfd& f)
{
    return std::isfinite(f.areaM2) && std::isfinite(f.temperaturaK)
        && std::isfinite(f.qdotWm2) && std::isfinite(f.qrWm2)
        && std::isfinite(f.qPrimarioWm2);
}

} // namespace

GeometriaFace preparaFace
(
    const Poligono& vertices, double xCentro, double yCentro
)
{
    const std::array<double, 4> w = fracoes(vertices, xCentro, yCentro);
    return {std::vector<double>(w.begin(), w.end()), areaTriangulada(vertices)};
}

GeometriaFace preparaFaceDeclarada
(
    const Poligono& vertices, const std::vector<double>& pesos
)
{
    return {pesos, areaTriangulada(vertices)};
}

void validaPesosDeclarados
(
    const std::string& patch, const std::vector<double>& pesos
)
{
    if (pesos.empty())
    {
        invalido("pesos declarados vazios em " + patch);
    }
    double soma = 0.0;
    for (double w : pesos)
    {
        if (!std::isfinite(w) || w < 0.0 || w > 1.0)
        {
            invalido("pesos declarados fora de [0, 1] em " + patch);
        }
        soma += w;
    }
    if (std::fabs(soma - 1.0) > 1e-9)
    {
        invalido("pesos declarados de " + patch + " nao somam 1");
    }
}

int quadranteDaZona(const std::string& nomeZona)
{
    const std::size_t pos = nomeZona.rfind("_q");
    if (pos == std::string::npos || pos + 2 >= nomeZona.size())
    {
        invalido("zona sem sufixo _q<quadrante>: " + nomeZona);
    }
    const std::string sufixo = nomeZona.substr(pos + 2);
    if (sufixo.size() != 1 || sufixo[0] < '0' || sufixo[0] > '3')
    {
        invalido("quadrante fora de 0..3 na zona " + nomeZona);
    }
    return sufixo[0] - '0';
}

int fatiaDaZona(const Zona& zona)
{
    if (zona.fatia)
    {
        if (*zona.fatia < 0)
        {
            invalido("fatia negativa na zona " + zona.nome);
        }
        return *zona.fatia;
    }
    return quadranteDaZona(zona.nome);
}

EstadoContrato inicializa(const ContratoZonas& contrato)
{
    EstadoContrato estado;
    for (const Casa& casa : contrato.casas)
    {
        estado[casa.nome] = estadoDe(resolve(casa));
    }
    return estado;
}

SomasCfd agrega(const ContratoZonas& contrato, const Patches& patches)
{
    SomasCfd somas;
    std::map<std::string, std::vector<int>> quadrantes;
    for (const ChaveCfd& chave : chavesDoContrato(contrato))
    {
        quadrantes[chave.first].push_back(chave.second);
        somas[chave] = SomaCfd();
    }

    for (const auto& [patch, faces] : patches)
    {
        const auto usados = quadrantes.find(patch);
        for (std::size_t i = 0; i < faces.size(); ++i)
        {
            const FaceCfd& face = faces[i];
            const std::string onde = patch + " face " + std::to_string(i);
            if (!finito(face))
            {
                invalido("dado nao finito em " + onde);
            }
            if (!proximo(face.areaM2, face.areaGeometricaM2, 1e-3, 1e-5))
            {
                invalido("area por face inconsistente em " + onde);
            }
            if (face.areaM2 <= 0)
            {
                invalido("area CFD nao positiva: " + patch);
            }
            for (std::size_t q = 0; q < face.pesos.size(); ++q)
            {
                if (face.pesos[q] <= 0.0)
                {
                    continue;
                }
                const bool tem = usados != quadrantes.end()
                    && std::find
                       (
                           usados->second.begin(), usados->second.end(),
                           static_cast<int>(q)
                       ) != usados->second.end();
                if (!tem)
                {
                    invalido
                    (
                        "face sem componente termico: " + patch + " q"
                      + std::to_string(q)
                    );
                }
            }
            if (usados == quadrantes.end())
            {
                continue;
            }
            for (int q : usados->second)
            {
                SomaCfd& s = somas[ChaveCfd(patch, q)];
                const double a = face.areaM2
                    *(static_cast<std::size_t>(q) < face.pesos.size()
                      ? face.pesos[q] : 0.0);
                s.areaM2 += a;
                s.areaQdot += a*face.qdotWm2;
                s.areaQr += a*face.qrWm2;
                s.areaQPrimario += a*face.qPrimarioWm2;
            }
        }
    }
    return somas;
}

std::vector<ResultadoCasa> resolveContrato
(
    const ContratoZonas& contrato,
    const SomasCfd& somas,
    const EstadoContrato& anterior,
    double deltaTS
)
{
    ContratoZonas entrada = contrato;
    std::set<ChaveCfd> usadas;
    for (Casa& casa : entrada.casas)
    {
        for (Zona& zona : casa.zonas)
        {
            const int q = fatiaDaZona(zona);
            for (Componente& c : zona.componentes)
            {
                if (!c.patchCfd)
                {
                    continue;
                }
                const ChaveCfd chave(*c.patchCfd, q);
                if (!usadas.insert(chave).second)
                {
                    invalido("componente duplicado: " + chaveTexto(chave));
                }
                const auto it = somas.find(chave);
                if (it == somas.end())
                {
                    invalido("sem soma do CFD para " + chaveTexto(chave));
                }
                const SomaCfd& s = it->second;
                const double area = s.areaM2;
                if
                (
                    !(area > 0)
                 || !proximo(area, c.areaM2, 1e-3, 1e-6)
                )
                {
                    invalido("area CFD inconsistente: " + chaveTexto(chave));
                }
                c.areaM2 = area;
                const double qdot = s.areaQdot/area;
                const double qr = s.areaQr/area;
                const double primario = s.areaQPrimario/area;
                const double solar = qr - 2.0*primario;
                if (solar < -1e-5)
                {
                    invalido
                    (
                        "fluxo solar absorvido negativo: " + chaveTexto(chave)
                    );
                }
                if (!c.absortanciaSolarExterna)
                {
                    invalido("componente sem absortancia: " + c.nome);
                }
                const double alfa = *c.absortanciaSolarExterna;
                if (alfa <= 0)
                {
                    invalido
                    (
                        "absortancia nao positiva: " + chaveTexto(chave)
                    );
                }
                const double irradiancia = std::max(0.0, solar/alfa);
                c.irradianciaSolarWm2 = irradiancia;
                c.fluxoSolarAbsorvidoExternoWm2 = alfa*irradiancia;
                c.fluxoConveccaoExternoParaSuperficieWm2 = -qdot;
                c.temperaturaCeuK = contrato.temperaturaCeuK;
            }
        }
    }

    std::vector<ResultadoCasa> resultados;
    for (const Casa& casa : entrada.casas)
    {
        const auto it = anterior.find(casa.nome);
        if (it == anterior.end())
        {
            invalido("estado anterior sem a casa " + casa.nome);
        }
        resultados.push_back(resolve(casa, &it->second, deltaTS));
    }
    return resultados;
}

TemperaturasCfd temperaturasExternas
(
    const ContratoZonas& contrato,
    const std::vector<ResultadoCasa>& casas
)
{
    if (casas.size() != contrato.casas.size())
    {
        invalido("numero de casas do resultado difere do contrato");
    }
    TemperaturasCfd temperaturas;
    for (std::size_t ic = 0; ic < casas.size(); ++ic)
    {
        const Casa& casa = contrato.casas[ic];
        if (casas[ic].zonas.size() != casa.zonas.size())
        {
            invalido("numero de zonas do resultado difere do contrato");
        }
        for (std::size_t iz = 0; iz < casa.zonas.size(); ++iz)
        {
            const Zona& zona = casa.zonas[iz];
            const int q = fatiaDaZona(zona);
            for (const Componente& c : zona.componentes)
            {
                if (!c.patchCfd)
                {
                    continue;
                }
                const ResultadoSuperficie* achada = nullptr;
                for (const ResultadoSuperficie& s : casas[ic].zonas[iz].superficies)
                {
                    if (s.nome == c.nome)
                    {
                        achada = &s;
                        break;
                    }
                }
                if (!achada || !achada->tFaceExternaK)
                {
                    invalido("resultado sem face externa de " + c.nome);
                }
                temperaturas[ChaveCfd(*c.patchCfd, q)] = *achada->tFaceExternaK;
            }
        }
    }
    return temperaturas;
}

std::map<std::string, std::vector<double>> distribui
(
    const Patches& patches,
    const TemperaturasCfd& temperaturas,
    double relaxacao
)
{
    std::map<std::string, std::vector<double>> aplicadas;
    for (const auto& [patch, faces] : patches)
    {
        std::vector<double>& saida = aplicadas[patch];
        saida.reserve(faces.size());
        for (const FaceCfd& face : faces)
        {
            double alvo = 0.0;
            for (std::size_t k = 0; k < face.pesos.size(); ++k)
            {
                if (!(face.pesos[k] > 0.0))
                {
                    continue;
                }
                const int q = static_cast<int>(k);
                const auto it = temperaturas.find(ChaveCfd(patch, q));
                if (it == temperaturas.end())
                {
                    invalido
                    (
                        "sem temperatura para " + chaveTexto(ChaveCfd(patch, q))
                    );
                }
                alvo += face.pesos[k]*it->second;
            }
            saida.push_back
            (
                face.temperaturaK + relaxacao*(alvo - face.temperaturaK)
            );
        }
    }
    return aplicadas;
}

SaidaTroca processa
(
    const ContratoZonas& contrato,
    const Patches& patches,
    const EstadoContrato& anterior,
    double deltaTS,
    double relaxacao
)
{
    SaidaTroca saida;
    const SomasCfd somas = agrega(contrato, patches);
    saida.casas = resolveContrato(contrato, somas, anterior, deltaTS);
    saida.temperaturaAplicadaK =
        distribui(patches, temperaturasExternas(contrato, saida.casas), relaxacao);
    for (const ResultadoCasa& casa : saida.casas)
    {
        saida.estado[casa.nome] = estadoDe(casa);
    }
    return saida;
}

} // namespace mqc
