#pragma once

#include <string>
#include <map>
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

// Rede de pressao opt-in. Convencoes: vazao externa positiva entra na zona;
// vazao interna positiva vai de zonaA para zonaB. As pressoes externas devem
// vir do adaptador CFD; o nucleo nao inventa condicoes de contorno.
struct AberturaPressaoExterna
{
    std::string id, zona;
    double pressaoExternaPa = 0, areaM2 = 0, cd = 0, rhoKgM3 = 0;
};

struct AberturaPressaoInterna
{
    std::string id, zonaA, zonaB;
    double areaM2 = 0, cd = 0, rhoKgM3 = 0;
};

struct VazaoPressaoExterna
{
    std::string id, zona;
    double vazaoEntrandoKgS = 0;
};

struct VazaoPressaoInterna
{
    std::string id, zonaA, zonaB;
    double vazaoAParaBKgS = 0;
};

struct ResultadoRedePressao
{
    std::map<std::string, double> pressoesZonaPa;
    std::vector<VazaoPressaoExterna> externas;
    std::vector<VazaoPressaoInterna> internas;
    int numeroComponentes = 0;
    int iteracoesNewton = 0;
    double residuoMaximoKgS = 0;
};

double vazaoMassaOrificio(double deltaPPa, double areaM2, double cd,
                          double rhoKgM3);
ResultadoRedePressao resolveRedePressao
(
    const std::vector<std::string>& zonas,
    const std::vector<AberturaPressaoExterna>& externas,
    const std::vector<AberturaPressaoInterna>& internas = {},
    double toleranciaKgS = 1e-9, int maxIter = 50
);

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
