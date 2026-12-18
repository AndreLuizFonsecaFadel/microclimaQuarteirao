#include "mqc/rede_multizona.hpp"

#include <algorithm>
#include <cmath>
#include <map>
#include <queue>
#include <set>
#include <sstream>
#include <stdexcept>

namespace mqc
{

namespace
{

void validaOrificio(double area, double cd, double rho)
{
    if (!std::isfinite(area) || !std::isfinite(cd) || !std::isfinite(rho)
        || area <= 0 || cd <= 0 || cd > 1 || rho <= 0)
    {
        throw std::invalid_argument("area, Cd ou densidade invalidos");
    }
}

std::vector<double> resolveLinear(std::vector<std::vector<double>> a,
                                  std::vector<double> b)
{
    const std::size_t n = b.size();
    for (std::size_t col = 0; col < n; ++col)
    {
        std::size_t pivo = col;
        for (std::size_t i = col + 1; i < n; ++i)
        {
            if (std::abs(a[i][col]) > std::abs(a[pivo][col])) pivo = i;
        }
        if (std::abs(a[pivo][col]) < 1e-14)
        {
            throw std::runtime_error("jacobiana singular da rede de pressao");
        }
        std::swap(a[col], a[pivo]);
        std::swap(b[col], b[pivo]);
        const double d = a[col][col];
        for (std::size_t j = col; j < n; ++j) a[col][j] /= d;
        b[col] /= d;
        for (std::size_t i = 0; i < n; ++i)
        {
            if (i == col) continue;
            const double f = a[i][col];
            for (std::size_t j = col; j < n; ++j) a[i][j] -= f*a[col][j];
            b[i] -= f*b[col];
        }
    }
    return b;
}

} // namespace

double vazaoMassaOrificio(double dp, double area, double cd, double rho)
{
    if (!std::isfinite(dp)) throw std::invalid_argument("parametro de abertura nao finito");
    validaOrificio(area, cd, rho);
    if (dp == 0) return 0;
    return (dp > 0 ? 1.0 : -1.0)*cd*area*std::sqrt(2.0*rho*std::abs(dp));
}

ResultadoRedePressao resolveRedePressao
(
    const std::vector<std::string>& zonas,
    const std::vector<AberturaPressaoExterna>& externas,
    const std::vector<AberturaPressaoInterna>& internas,
    double tolerancia, int maxIter
)
{
    if (zonas.empty() || tolerancia <= 0 || maxIter < 1)
        throw std::invalid_argument("parametros invalidos da rede de pressao");
    std::map<std::string, int> indice;
    for (std::size_t i = 0; i < zonas.size(); ++i)
    {
        if (zonas[i].empty() || !indice.emplace(zonas[i], int(i)).second)
            throw std::invalid_argument("zonas invalidas na rede de pressao");
    }
    if (externas.empty()) throw std::invalid_argument("rede sem abertura externa");
    std::set<std::string> ids;
    std::vector<std::vector<const AberturaPressaoExterna*>> porZona(zonas.size());
    double media = 0;
    for (const auto& a : externas)
    {
        if (a.id.empty() || !ids.insert(a.id).second || !indice.count(a.zona)
            || !std::isfinite(a.pressaoExternaPa))
            throw std::invalid_argument("abertura externa invalida");
        validaOrificio(a.areaM2, a.cd, a.rhoKgM3);
        porZona[indice.at(a.zona)].push_back(&a);
        media += a.pressaoExternaPa;
    }
    std::vector<std::pair<int, int>> conexoes;
    for (const auto& a : internas)
    {
        if (a.id.empty() || !ids.insert(a.id).second || !indice.count(a.zonaA)
            || !indice.count(a.zonaB) || a.zonaA == a.zonaB)
            throw std::invalid_argument("abertura interna invalida");
        validaOrificio(a.areaM2, a.cd, a.rhoKgM3);
        conexoes.push_back({indice.at(a.zonaA), indice.at(a.zonaB)});
    }
    // Particiona explicitamente os componentes: casas/pavimentos sem porta
    // entre si sao redes fisicamente independentes, mas podem ser resolvidas
    // na mesma chamada. Cada uma precisa de pelo menos uma face externa.
    std::vector<std::vector<int>> adj(zonas.size());
    for (const auto& c : conexoes)
    {
        adj[c.first].push_back(c.second);
        adj[c.second].push_back(c.first);
    }
    std::vector<int> componente(zonas.size(), -1);
    int numeroComponentes = 0;
    for (std::size_t inicio = 0; inicio < zonas.size(); ++inicio)
    {
        if (componente[inicio] >= 0) continue;
        bool temExterior = false;
        std::queue<int> fila;
        fila.push(int(inicio)); componente[inicio] = numeroComponentes;
        while (!fila.empty())
        {
            const int i = fila.front(); fila.pop();
            temExterior = temExterior || !porZona[i].empty();
            for (int vizinho : adj[i])
                if (componente[vizinho] < 0)
                {
                    componente[vizinho] = numeroComponentes;
                    fila.push(vizinho);
                }
        }
        if (!temExterior)
            throw std::invalid_argument("componente da rede sem abertura externa");
        ++numeroComponentes;
    }
    media /= externas.size();
    std::vector<double> p(zonas.size(), media);
    for (std::size_t i = 0; i < zonas.size(); ++i)
        if (!porZona[i].empty())
        {
            p[i] = 0;
            for (const auto* a : porZona[i]) p[i] += a->pressaoExternaPa;
            p[i] /= porZona[i].size();
        }
    const auto balancos = [&](const std::vector<double>& pp)
    {
        std::vector<double> r(zonas.size(), 0);
        for (std::size_t i = 0; i < zonas.size(); ++i)
            for (const auto* a : porZona[i])
                r[i] += vazaoMassaOrificio(a->pressaoExternaPa - pp[i], a->areaM2, a->cd, a->rhoKgM3);
        for (std::size_t k = 0; k < internas.size(); ++k)
        {
            const auto& a = internas[k]; const auto c = conexoes[k];
            const double m = vazaoMassaOrificio(pp[c.first] - pp[c.second], a.areaM2, a.cd, a.rhoKgM3);
            r[c.first] -= m; r[c.second] += m;
        }
        return r;
    };
    ResultadoRedePressao out;
    out.numeroComponentes = numeroComponentes;
    for (int it = 0; it < maxIter; ++it)
    {
        const auto r = balancos(p);
        double norma = 0; for (double x : r) norma = std::max(norma, std::abs(x));
        if (norma < tolerancia)
        {
            out.iteracoesNewton = it; out.residuoMaximoKgS = norma; break;
        }
        std::vector<std::vector<double>> jac(zonas.size(), std::vector<double>(zonas.size()));
        for (std::size_t j = 0; j < zonas.size(); ++j)
        {
            auto pp = p; pp[j] += 1e-3; const auto rp = balancos(pp);
            for (std::size_t i = 0; i < zonas.size(); ++i) jac[i][j] = (rp[i] - r[i])/1e-3;
        }
        std::vector<double> menos(r.size());
        for (std::size_t i = 0; i < r.size(); ++i) menos[i] = -r[i];
        const auto dp = resolveLinear(jac, menos);
        for (std::size_t i = 0; i < p.size(); ++i) p[i] += dp[i];
        if (it + 1 == maxIter) throw std::runtime_error("rede de pressao nao convergiu");
    }
    for (std::size_t i = 0; i < zonas.size(); ++i) out.pressoesZonaPa[zonas[i]] = p[i];
    for (const auto& a : externas)
        out.externas.push_back({a.id, a.zona, vazaoMassaOrificio(a.pressaoExternaPa - p[indice.at(a.zona)], a.areaM2, a.cd, a.rhoKgM3)});
    for (std::size_t k = 0; k < internas.size(); ++k)
    {
        const auto& a = internas[k]; const auto c = conexoes[k];
        out.internas.push_back({a.id, a.zonaA, a.zonaB, vazaoMassaOrificio(p[c.first] - p[c.second], a.areaM2, a.cd, a.rhoKgM3)});
    }
    return out;
}

void RedeMultizona::adicionaNo(const NoRede& no)
{
    nos_.push_back(no);
}

void RedeMultizona::adicionaAresta(const ArestaRede& aresta)
{
    arestas_.push_back(aresta);
}

void RedeMultizona::valida() const
{
    std::set<std::string> idsNos;
    for (const NoRede& no : nos_)
    {
        if (no.id.empty() || no.papel.empty())
        {
            throw std::invalid_argument("no de rede sem id ou papel");
        }
        if (!idsNos.insert(no.id).second)
        {
            throw std::invalid_argument("id de no duplicado: " + no.id);
        }
    }
    std::set<std::string> idsArestas;
    for (const ArestaRede& aresta : arestas_)
    {
        if (aresta.id.empty() || aresta.tipo.empty()
            || aresta.noA.empty() || aresta.noB.empty())
        {
            throw std::invalid_argument("aresta de rede incompleta");
        }
        if (!idsArestas.insert(aresta.id).second)
        {
            throw std::invalid_argument("id de aresta duplicado: " + aresta.id);
        }
        if (aresta.noA == aresta.noB)
        {
            throw std::invalid_argument("aresta liga o mesmo no: " + aresta.id);
        }
        if (idsNos.count(aresta.noA) == 0 || idsNos.count(aresta.noB) == 0)
        {
            throw std::invalid_argument("aresta referencia no ausente: " + aresta.id);
        }
    }
}

const std::vector<NoRede>& RedeMultizona::nos() const
{
    return nos_;
}

const std::vector<ArestaRede>& RedeMultizona::arestas() const
{
    return arestas_;
}

std::string RedeMultizona::serializaCanonico() const
{
    valida();
    std::vector<NoRede> nos = nos_;
    std::vector<ArestaRede> arestas = arestas_;
    std::sort(nos.begin(), nos.end(), [](const NoRede& a, const NoRede& b)
    {
        return a.id < b.id;
    });
    std::sort(arestas.begin(), arestas.end(), [](const ArestaRede& a, const ArestaRede& b)
    {
        return a.id < b.id;
    });
    std::ostringstream saida;
    for (const NoRede& no : nos)
    {
        saida << "no " << no.id << " " << no.papel << "\n";
    }
    for (const ArestaRede& aresta : arestas)
    {
        saida << "aresta " << aresta.id << " " << aresta.tipo << " "
              << aresta.noA << " " << aresta.noB << "\n";
    }
    return saida.str();
}

} // namespace mqc
