// Contrato em texto: leitura do arquivo real da D93 e recusa de entradas
// malformadas. O contrato e gerado por verificacao/termica/gera_contrato_cpp.py.

#include "mqc/contrato_texto.hpp"
#include "teste_minimo.hpp"

#include <fstream>
#include <sstream>
#include <stdexcept>
#include <string>

namespace
{

bool recusa(const std::string& texto)
{
    std::istringstream is(texto);
    try
    {
        mqc::leContratoTexto(is);
    }
    catch (const std::invalid_argument&)
    {
        return true;
    }
    return false;
}

const char* casaMinima =
    "casa A 0\n"
    "zona z0 10 1 1.2 1005 0 0 proporcional_area_opaca\n";

} // namespace

int main()
{
    std::ifstream arq(std::string(MQC_DIR_DADOS) + "/contrato_D93.txt");
    CHECK(arq.good());
    const mqc::ContratoTexto c = mqc::leContratoTexto(arq);

    CHECK(c.contrato.casas.size() == 4);
    CHECK_PROXIMO(c.contrato.temperaturaCeuK, 293.15, 1e-12);
    CHECK(c.cortes.size() == 4);
    CHECK_PROXIMO(c.cortes.at("A")[0], -6.5, 1e-12);
    CHECK_PROXIMO(c.cortes.at("D")[1], -17.0, 1e-12);

    int comCfd = 0;
    int componentes = 0;
    for (const mqc::Casa& casa : c.contrato.casas)
    {
        CHECK(!casa.zonas.empty());
        for (const mqc::Zona& z : casa.zonas)
        {
            for (const mqc::Componente& p : z.componentes)
            {
                ++componentes;
                comCfd += p.patchCfd ? 1 : 0;
            }
        }
    }
    CHECK(comCfd == 103);
    CHECK(componentes > comCfd);

    // O contrato lido alimenta o glue sem erro
    CHECK(!mqc::inicializa(c.contrato).empty());

    CHECK(recusa(""));
    CHECK(recusa("ceu 293.15\n"));
    CHECK(recusa(std::string(casaMinima) + "registro_inventado 1\n"));
    CHECK(recusa("zona z0 10 1 1.2 1005 0 0 x\n"));
    CHECK(recusa("casa A\n"));
    CHECK(recusa("casa A 0\ncfd patch\n"));
    CHECK(recusa(std::string(casaMinima) + "comp p parede sul 1 2\n"));
    CHECK(recusa("ceu abc\n" + std::string(casaMinima)));
    CHECK(!recusa("# comentario\n\n" + std::string(casaMinima)));

    // Linha "pesos": patch de dono conhecido por construcao
    std::istringstream comPesos(std::string(casaMinima) +
        "pesos casa_A_parede_sul__zona__a__terreo__sudoeste 1 0 0 0\n");
    const mqc::ContratoTexto cp = mqc::leContratoTexto(comPesos);
    CHECK(cp.pesos.size() == 1);
    CHECK(cp.pesos.at("casa_A_parede_sul__zona__a__terreo__sudoeste")[0] == 1.0);
    CHECK(c.pesos.empty());
    CHECK(recusa(std::string(casaMinima) + "pesos p 0.5 0.4 0 0\n"));
    CHECK(recusa(std::string(casaMinima) + "pesos p 1.5 -0.5 0 0\n"));
    CHECK(recusa(std::string(casaMinima) + "pesos p 1 0 0\n"));
    CHECK(recusa(std::string(casaMinima) + "pesos p 1 0 0 0\npesos p 0 1 0 0\n"));

    return mqcTeste::resultado();
}
