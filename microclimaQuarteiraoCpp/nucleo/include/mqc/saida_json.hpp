#pragma once

// Saida em JSON das trocas termicas, no mesmo formato do Python
// (json.dumps(indent=2, sort_keys=True) + "\n"): o pos-processamento existente
// le termica_trocas/troca_NNNN.json e termica_estado.json sem saber quem os
// escreveu. Oraculo: termica/external_coupled_quadrantes.processa e
// termica/external_coupled_adaptativo.executa.
//
// Valor nao finito lanca std::invalid_argument: o Python escreveria NaN, que
// nao e JSON, e nenhum leitor do projeto o aceita.

#include <string>
#include <vector>

#include "mqc/glue.hpp"
#include "mqc/zonas.hpp"

namespace mqc
{

// repr() do Python para float: o menor texto que volta ao mesmo double
std::string formataDouble(double valor);

// Mesmo resultado sem std::to_chars (unico caminho possivel no GCC 8); existe
// para o teste cruzar os dois caminhos
std::string formataDoublePortavel(double valor);

// termica_trocas/troca_NNNN.json
std::string jsonTroca
(
    const std::vector<ResultadoCasa>& casas,
    double deltaTS, double tempoS, int indice
);

// termica_estado.json: o que o passo seguinte (ou uma retomada) precisa
std::string jsonEstado
(
    const EstadoContrato& estado, double tempoS, int passos
);

// Retomada: o que o termica_estado.json guarda
struct EstadoRetomada
{
    EstadoContrato estado;
    double tempoS = 0;
    int passos = 0;
};

// Le o texto de jsonEstado (ou do Python). `modelo` e o estado inicial do
// contrato: casas, zonas e superficies do arquivo tem de ser exatamente as
// dele, senao lanca std::invalid_argument (estado de outro contrato).
EstadoRetomada leEstadoJson(const std::string& texto, const EstadoContrato& modelo);

} // namespace mqc
