#pragma once

#include <string>
#include <vector>

namespace mqc
{

// Estrutura topologica da Fase 0. Ela nao contem areas, leis de vazao nem
// nomes de patch: esses dados pertencem ao contrato semantico e a etapas
// posteriores. Os IDs recebidos sao estaveis e independentes da malha.
struct NoRede
{
    std::string id;
    std::string papel;
};

struct ArestaRede
{
    std::string id;
    std::string tipo;
    std::string noA;
    std::string noB;
};

class RedeMultizona
{
public:
    void adicionaNo(const NoRede& no);
    void adicionaAresta(const ArestaRede& aresta);
    void valida() const;

    const std::vector<NoRede>& nos() const;
    const std::vector<ArestaRede>& arestas() const;

    // Forma textual canonica, ordenada por ID; serve apenas para testes e
    // intercambio estrutural nesta fase, nao e o contrato de vazao.
    std::string serializaCanonico() const;

private:
    std::vector<NoRede> nos_;
    std::vector<ArestaRede> arestas_;
};

} // namespace mqc
