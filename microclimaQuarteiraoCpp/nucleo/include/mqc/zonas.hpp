#pragma once

// Solver de zonas termicas com interfaces conservativas. Porte de
// termica/multizona_quadrantes.py: resolve (oraculo: tag oraculo-python-v1).
//
// Contrato: temperaturas em K, fluxos em W/m2, areas em m2. Falha de validacao
// lanca std::invalid_argument; falha numerica (jacobiana singular, Newton sem
// reducao do residuo, sem convergencia) lanca std::runtime_error.

#include <map>
#include <optional>
#include <string>
#include <vector>

#include "mqc/constantes.hpp"

namespace mqc
{

struct Componente
{
    std::string nome;
    std::string tipo;        // "janela" recebe solar transmitido, nao deposita
    std::string orientacao;  // "solo" fica fora da media da T externa
    std::optional<std::string> patchCfd;   // so o glue le; resolve ignora
    double areaM2 = 0;
    double temperaturaExternaK = 0;
    double resistenciaCondutivaM2KW = 0;
    double hInternoWm2K = 0;
    double emissividadeInterna = 0;
    double irradianciaSolarWm2 = 0;
    double transmitanciaSolar = 0;
    std::optional<double> capacidadeArealJm2K;

    // Fluxos externos. Quando o fluxo pronto (vindo do CFD) falta, usa-se o
    // modelo sintetico: h*(Text - Ts) e absortancia*irradiancia.
    std::optional<double> fluxoConveccaoExternoParaSuperficieWm2;
    std::optional<double> fluxoSolarAbsorvidoExternoWm2;
    std::optional<double> absortanciaSolarExterna;
    std::optional<double> hExternoWm2K;
    double fluxoLwExternoWm2 = 0;
    std::optional<double> temperaturaCeuK;   // se presente, soma o LW do ceu
    double emissividadeExterna = 0.9;
    // Hipotese opt-in: parcela da radiacao solar absorvida removida como latente
    double fracaoEvaporativaSolar = 0;
};

struct CondicoesZona
{
    double renovacoesArH = 0;
    double rhoArKgM3 = 0;
    double cpArJKgK = 0;
    double ganhoInternoConvectivoW = 0;
    double fracaoSolarTransmitidaDiretaAoAr = 0;
    std::string distribuicaoSolarInterna = "proporcional_area_opaca";
    // Zona-reservatorio (solo profundo): o ar e a temperatura imposta, sem
    // balanco de energia nem capacidade
    std::optional<double> temperaturaArImpostaK;
};

struct Zona
{
    std::string nome;
    // Fatia da zona nos pesos por face do glue. Ausente: o sufixo _q<n> do nome
    std::optional<int> fatia;
    double volumeArM3 = 0;
    CondicoesZona condicoes;
    std::vector<Componente> componentes;
};

// Laje ou parede entre duas zonas: conducao conservativa, uma face em cada zona
struct Ligacao
{
    std::string nome;
    std::string zonaA, zonaB;
    double areaM2 = 0;
    double resistenciaCondutivaM2KW = 0;
    std::optional<double> capacidadeArealJm2K;
    double hZonaAWm2K = 0, hZonaBWm2K = 0;
    double emissividadeZonaA = 0, emissividadeZonaB = 0;
};

// Abertura de ar entre duas zonas bem misturadas. Vazao positiva vai de A para
// B; a potencia sensivel e aplicada com sinais opostos, logo e conservativa.
// A lei que calcula a vazao a partir das pressoes fica no adaptador CFD.
struct AberturaAr
{
    std::string nome;
    std::string zonaA, zonaB;
    double vazaoMassaKgS = 0;
};

struct Casa
{
    std::string nome;
    double trocaArInterzonalKgS = 0;   // legado: diferente de zero e recusado
    std::vector<Zona> zonas;
    std::vector<Ligacao> ligacoes;
    std::vector<AberturaAr> aberturasAr;
};

struct EstadoSuperficie
{
    std::optional<double> tFaceExternaK;   // ausente nas interfaces
    std::optional<double> tFaceInternaK;
};

struct EstadoZona
{
    double tArInternoK = 0;
    std::map<std::string, EstadoSuperficie> superficies;
};

using EstadoCasa = std::map<std::string, EstadoZona>;   // por nome de zona

struct ResultadoSuperficie
{
    std::string nome;
    std::optional<double> tFaceExternaK;   // ausente nas interfaces
    double tFaceInternaK = 0;
};

struct ResultadoZona
{
    std::string nome;
    double tArInternoK = 0;
    std::vector<ResultadoSuperficie> superficies;   // componentes, depois interfaces
};

struct FluxoInterface
{
    std::string nome, zonaA, zonaB;
    double potenciaAParaBW = 0;
};

struct ResultadoCasa
{
    std::string nome;
    std::vector<ResultadoZona> zonas;
    std::vector<FluxoInterface> interfaces;
    double residuoMaximoFinalWm2 = 0;
    int iteracoesNewton = 0;
};

// Sem anterior: regime permanente. Com anterior: Euler implicito, e deltaTS
// precisa ser informado junto (positivo).
ResultadoCasa resolve
(
    const Casa& casa,
    const EstadoCasa* anterior = nullptr,
    std::optional<double> deltaTS = std::nullopt,
    double tolerancia = toleranciaResiduoWm2,
    int maxIter = maxIteracoesNewton
);

// termica/modelo_zona.py: extrai_estado_temico, para encadear passos
EstadoCasa estadoDe(const ResultadoCasa& resultado);

} // namespace mqc
