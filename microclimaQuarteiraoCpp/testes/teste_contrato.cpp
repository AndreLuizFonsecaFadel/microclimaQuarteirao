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
    mqc::validaPesosContraZonas(c);

    // Composicao fora do E4: sem "corte", fatia declarada, pesos de qualquer
    // comprimento, patch dividido entre duas zonas
    std::ifstream comp(std::string(MQC_DIR_DADOS) + "/contrato_composicao.txt");
    CHECK(comp.good());
    const mqc::ContratoTexto g = mqc::leContratoTexto(comp);
    mqc::validaPesosContraZonas(g);
    CHECK(g.contrato.casas.size() == 3);
    CHECK(g.cortes.empty());
    std::istringstream latente(
        "casa solo 0\n"
        "zona grama 1 0 1.2 1005 0 0 proporcional_area_opaca\n"
        "comp piso piso terreno 1 293.15 0.1 1000 0.9 0 0 1 - - 0.78 1000 0 - 0.95\n"
        "latente 0.6\n");
    const mqc::ContratoTexto solo = mqc::leContratoTexto(latente);
    CHECK(solo.contrato.casas[0].zonas[0].componentes[0].fracaoEvaporativaSolar == 0.6);
    std::istringstream abertura(
        "casa A 0\n"
        "zona sala 10 1 1.2 1005 0 0 proporcional_area_opaca\n"
        "zona quarto 10 1 1.2 1005 0 0 proporcional_area_opaca\n"
        "abertura porta sala quarto -0.12\n");
    const mqc::ContratoTexto comAbertura = mqc::leContratoTexto(abertura);
    CHECK(comAbertura.contrato.casas[0].aberturasAr.size() == 1);
    CHECK_PROXIMO(comAbertura.contrato.casas[0].aberturasAr[0].vazaoMassaKgS,
                  -0.12, 1e-14);
    CHECK(g.pesos.size() == 12);
    const std::vector<double>& dividido = g.pesos.at("predio-17_terreo_sul");
    int positivos = 0;
    for (double w : dividido)
    {
        positivos += w > 0.0;
    }
    CHECK(positivos == 2);
    for (const mqc::Casa& casa : g.contrato.casas)
    {
        for (const mqc::Zona& z : casa.zonas)
        {
            CHECK(z.fatia.has_value());
        }
    }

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
    CHECK(recusa(std::string(casaMinima) + "pesos p 1 0 0 0\npesos p 0 1 0 0\n"));

    // Linha "pesos" malformada nunca passa em silencio: campo ilegivel, sem
    // valores, sem patch, "#" no meio da linha e o parser de linha chamado
    // direto (que antes devolvia true com a linha rejeitada). Peso a mais nao
    // e erro: a quantidade e uma por fatia.
    CHECK(recusa(std::string(casaMinima) + "pesos p 1 0 0 0 lixo\n"));
    CHECK(recusa(std::string(casaMinima) + "pesos p 1 0 0 abc\n"));
    CHECK(recusa(std::string(casaMinima) + "pesos p 1 0 0 0 # c\n"));
    CHECK(recusa(std::string(casaMinima) + "pesos p 1x 0\n"));
    CHECK(recusa(std::string(casaMinima) + "pesos p nan\n"));
    CHECK(recusa(std::string(casaMinima) + "pesos p\n"));
    CHECK(recusa(std::string(casaMinima) + "pesos\n"));
    {
        mqc::ContratoTexto direto;
        std::istringstream in("p 1 0 0 abc");
        bool lancou = false;
        try
        {
            mqc::leLinhaContrato("pesos", in, direto);
        }
        catch (const std::invalid_argument&)
        {
            lancou = true;
        }
        CHECK(lancou);
        CHECK(direto.pesos.empty());
    }
    // Campo a mais em qualquer outro registro tambem e erro
    CHECK(recusa("casa A 0 7\n"));
    CHECK(recusa("ceu 293.15 1\n"));
    CHECK(recusa("casa A 0\nzona z0 10 1 1.2 1005 0 0 x extra\n"));

    // Quantidade de pesos livre: uma fatia por zona da casa
    std::istringstream muitos(std::string(casaMinima) +
        "pesos p 0 0 0.25 0 0.75 0 0 0 0 0 0\n");
    CHECK(mqc::leContratoTexto(muitos).pesos.at("p").size() == 11);

    // Fatia da zona: declarada, ou do sufixo _q<n> quando ausente
    std::istringstream comFatia(
        "casa A 0\n"
        "zona sala 10 1 1.2 1005 0 0 proporcional_area_opaca\n"
        "fatia 7\n"
        "zona z_q2 10 1 1.2 1005 0 0 proporcional_area_opaca\n");
    const mqc::ContratoTexto cf = mqc::leContratoTexto(comFatia);
    CHECK(cf.contrato.casas[0].zonas[0].fatia.value() == 7);
    CHECK(!cf.contrato.casas[0].zonas[1].fatia);
    CHECK(mqc::fatiaDaZona(cf.contrato.casas[0].zonas[0]) == 7);
    CHECK(mqc::fatiaDaZona(cf.contrato.casas[0].zonas[1]) == 2);
    CHECK(recusa(std::string(casaMinima) + "fatia -1\n"));
    CHECK(recusa(std::string(casaMinima) + "fatia x\n"));
    CHECK(recusa("casa A 0\nfatia 1\n"));

    // Pesos contra zonas: peso positivo precisa de zona na fatia, com cfd
    const std::string com2 = std::string(casaMinima) + "fatia 0\n" +
        "comp c parede sul 1 293 0.4 3 0.9 0 0 - - - 0.5 5 0 - 0.9\n"
        "cfd p\n";
    std::istringstream ok(com2 + "pesos p 1 0\n");
    mqc::validaPesosContraZonas(mqc::leContratoTexto(ok));
    for (const char* ruim :
         {"pesos p 0 1\n", "pesos outro 1 0\n"})
    {
        std::istringstream is(com2 + ruim);
        bool lancou = false;
        try
        {
            mqc::validaPesosContraZonas(mqc::leContratoTexto(is));
        }
        catch (const std::invalid_argument&)
        {
            lancou = true;
        }
        CHECK(lancou);
    }

    return mqcTeste::resultado();
}
