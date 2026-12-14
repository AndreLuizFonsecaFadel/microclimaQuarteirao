#pragma once

// Contrato termico em texto, lido uma vez na partida do functionObject.
// Substitui o caso_quadrantes.json do Python: sem dependencia de JSON no
// nucleo. Quem escreve e verificacao/termica/gera_contrato_cpp.py.
//
// Uma linha por registro, campos separados por espaco, "-" = ausente:
//   ceu <temperatura do ceu, K>
//   corte <casa> <x do corte> <y do corte>      centro dos quadrantes da casa
//   pesos <patch> <w0> <w1> <w2> <w3>           patch cuja zona-dona e conhecida
//                                               por construcao: todas as suas
//                                               faces usam estes pesos (soma 1)
//                                               em vez da divisao geometrica
//   casa / zona / comp / cfd / lig              ver gera_referencia_zonas_cpp.py
// Linha em branco e linha iniciada por '#' sao ignoradas.

#include <array>
#include <istream>
#include <map>
#include <optional>
#include <sstream>
#include <string>
#include <vector>

#include "mqc/glue.hpp"

namespace mqc
{

struct ContratoTexto
{
    ContratoZonas contrato;
    std::map<std::string, std::array<double, 2>> cortes;   // casa -> {x, y}
    std::map<std::string, std::array<double, 4>> pesos;    // patch -> pesos
};

// "-" vira nullopt; erro de formato lanca std::invalid_argument
std::optional<double> leOpcional(const std::string& s);

// casa / zona / comp / cfd / lig. Devolve false se a linha for de outro tipo.
bool leLinhaCasa
(
    const std::string& chave, std::istringstream& in, std::vector<Casa>& casas
);

// Linha de contrato: as de leLinhaCasa mais ceu, corte e pesos. false se desconhecida.
bool leLinhaContrato
(
    const std::string& chave, std::istringstream& in, ContratoTexto& contrato
);

// Le o arquivo todo. Linha desconhecida, campo ilegivel, linha de zona antes
// de casa ou contrato sem casa lancam std::invalid_argument, com o numero da
// linha na mensagem.
ContratoTexto leContratoTexto(std::istream& is);

} // namespace mqc
