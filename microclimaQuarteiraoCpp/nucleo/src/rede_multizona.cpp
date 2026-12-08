#include "mqc/rede_multizona.hpp"

#include <algorithm>
#include <set>
#include <sstream>
#include <stdexcept>

namespace mqc
{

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
