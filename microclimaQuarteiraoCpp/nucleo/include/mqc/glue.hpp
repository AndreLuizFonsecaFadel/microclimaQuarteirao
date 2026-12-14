#pragma once

// Cola entre o CFD e o solver de zonas. Porte de
// termica/external_coupled_quadrantes.py: prepara_pesos (por face), processa e
// inicializa (oraculo: tag oraculo-python-v1).
//
// O Python faz tudo numa chamada que le arquivos. Aqui o trabalho tem tres
// estagios, para que o adaptador OpenFOAM em paralelo possa somar entre ranks
// so o que e somavel:
//
//   1. agrega()              local: faces -> somas por (patch, quadrante)
//   2. resolveContrato()     mestre: somas -> zonas termicas
//   3. distribui()           local: T das zonas -> T aplicada em cada face
//
// processa() encadeia os tres numa so thread e e o que o teste compara com o
// Python. Falha de validacao lanca std::invalid_argument; falha numerica do
// solver, std::runtime_error.

#include <array>
#include <map>
#include <string>
#include <utility>
#include <vector>

#include "mqc/geometria.hpp"
#include "mqc/zonas.hpp"

namespace mqc
{

// Dados de uma face do CFD no instante da troca. Os pesos (fracao da area em
// cada fatia, indexados pela fatia da zona) e a area geometrica nascem da
// geometria ou da construcao, uma vez so.
struct FaceCfd
{
    double areaM2 = 0;
    double temperaturaK = 0;       // T atual da parede no CFD
    double qdotWm2 = 0;
    double qrWm2 = 0;
    double qPrimarioWm2 = 0;
    std::vector<double> pesos;
    double areaGeometricaM2 = 0;
};

using PatchCfd = std::vector<FaceCfd>;
using Patches = std::map<std::string, PatchCfd>;

struct ContratoZonas
{
    std::vector<Casa> casas;   // componentes com patchCfd recebem fluxos do CFD
    double temperaturaCeuK = 0;
};

using EstadoContrato = std::map<std::string, EstadoCasa>;   // por nome de casa

using ChaveCfd = std::pair<std::string, int>;   // (patch, fatia da zona)

// Somas ponderadas por area, as unicas grandezas que atravessam ranks
struct SomaCfd
{
    double areaM2 = 0;
    double areaQdot = 0;
    double areaQr = 0;
    double areaQPrimario = 0;
};

using SomasCfd = std::map<ChaveCfd, SomaCfd>;
using TemperaturasCfd = std::map<ChaveCfd, double>;

struct GeometriaFace
{
    std::vector<double> pesos;
    double areaM2;
};

// prepara_pesos para uma face: fracoes por quadrante e area triangulada
GeometriaFace preparaFace
(
    const Poligono& vertices, double xCentro, double yCentro
);

// Face de patch cuja zona-dona e declarada (superficie-zona por construcao):
// area triangulada como em preparaFace, pesos os declarados (um por fatia,
// quantas forem as fatias do patch)
GeometriaFace preparaFaceDeclarada
(
    const Poligono& vertices, const std::vector<double>& pesos
);

// Pesos declarados: pelo menos um, finitos, em [0, 1] e somando 1 (tolerancia
// 1e-9); std::invalid_argument caso contrario
void validaPesosDeclarados
(
    const std::string& patch, const std::vector<double>& pesos
);

// Quadrante do sufixo "_q<n>" do nome da zona, n em 0..3
int quadranteDaZona(const std::string& nomeZona);

// Fatia da zona: a declarada no contrato e, na falta dela, o quadrante do
// sufixo "_q<n>" (contrato dos quadrantes do E4)
int fatiaDaZona(const Zona& zona);

// Estado em regime permanente de cada casa, para o primeiro passo
EstadoContrato inicializa(const ContratoZonas& contrato);

// Estagio 1. Confere cada face (dados finitos, area coerente com a geometria,
// quadrante com peso positivo tem componente termico) e soma por (patch,
// quadrante) as areas e os fluxos ponderados. Uma chave por componente do
// contrato com patchCfd, mesmo que as faces locais nao a toquem: um rank sem
// faces de um patch passa o patch vazio ou ausente, e contribui com zeros. Patch
// sem nenhuma face em lugar nenhum so aparece em resolveContrato, como area nula.
SomasCfd agrega(const ContratoZonas& contrato, const Patches& patches);

// Estagio 2. Converte as somas em fluxos medios por componente e resolve as
// zonas de cada casa a partir do estado anterior.
std::vector<ResultadoCasa> resolveContrato
(
    const ContratoZonas& contrato,
    const SomasCfd& somas,
    const EstadoContrato& anterior,
    double deltaTS
);

// T da face externa de cada componente ligado ao CFD, por (patch, quadrante)
TemperaturasCfd temperaturasExternas
(
    const ContratoZonas& contrato,
    const std::vector<ResultadoCasa>& casas
);

// Estagio 3. T a aplicar em cada face: media dos quadrantes ponderada pelos
// pesos, relaxada a partir da T atual: T + relaxacao*(alvo - T).
std::map<std::string, std::vector<double>> distribui
(
    const Patches& patches,
    const TemperaturasCfd& temperaturas,
    double relaxacao = 0.2
);

struct SaidaTroca
{
    std::vector<ResultadoCasa> casas;
    std::map<std::string, std::vector<double>> temperaturaAplicadaK;
    EstadoContrato estado;   // entrada do passo seguinte
};

// Os tres estagios em sequencia (um rank so)
SaidaTroca processa
(
    const ContratoZonas& contrato,
    const Patches& patches,
    const EstadoContrato& anterior,
    double deltaTS,
    double relaxacao = 0.2
);

} // namespace mqc
