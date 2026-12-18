#include "mqc/rede_multizona.hpp"
#include "teste_minimo.hpp"

#include <stdexcept>

int main()
{
    mqc::RedeMultizona rede;
    rede.adicionaNo({"no:exterior", "exterior"});
    rede.adicionaNo({"no:zona:a", "zona"});
    rede.adicionaNo({"no:zona:b", "zona"});
    rede.adicionaAresta({"aresta:porta", "porta", "no:zona:a", "no:zona:b"});
    rede.adicionaAresta({"aresta:janela", "janela", "no:zona:a", "no:exterior"});
    const std::string canonica = rede.serializaCanonico();
    CHECK(canonica == "no no:exterior exterior\n"
                      "no no:zona:a zona\n"
                      "no no:zona:b zona\n"
                      "aresta aresta:janela janela no:zona:a no:exterior\n"
                      "aresta aresta:porta porta no:zona:a no:zona:b\n");

    mqc::RedeMultizona invalida;
    invalida.adicionaNo({"no:zona:a", "zona"});
    invalida.adicionaAresta({"aresta:x", "porta", "no:zona:a", "no:ausente"});
    try
    {
        invalida.valida();
        CHECK(false);
    }
    catch (const std::invalid_argument&)
    {
        CHECK(true);
    }
    const auto pressao = mqc::resolveRedePressao
    (
        {"a", "b"},
        {{"entrada", "a", 6, 1, .6, 1.2}, {"saida", "b", -6, 1, .6, 1.2}},
        {{"porta", "a", "b", 1, .6, 1.2}}
    );
    CHECK(pressao.residuoMaximoKgS < 1e-9);
    // Oraculo Python termica/aberturas.py: mesmos dados, Newton e h=1e-3.
    CHECK_PROXIMO(pressao.pressoesZonaPa.at("a"), 2.0, 1e-7);
    CHECK_PROXIMO(pressao.pressoesZonaPa.at("b"), -2.0, 1e-7);
    CHECK(pressao.internas.at(0).vazaoAParaBKgS > 0);
    CHECK_PROXIMO(pressao.externas.at(0).vazaoEntrandoKgS,
                  pressao.internas.at(0).vazaoAParaBKgS, 1e-8);
    CHECK_PROXIMO(pressao.externas.at(1).vazaoEntrandoKgS,
                  -pressao.internas.at(0).vazaoAParaBKgS, 1e-8);
    const auto bifurcada = mqc::resolveRedePressao
    (
        {"a", "b", "c"},
        {{"entrada", "a", 8, 1, .6, 1.2}, {"saida_b", "b", -4, 1, .6, 1.2},
         {"saida_c", "c", -4, 1, .6, 1.2}},
        {{"porta_b", "a", "b", 1, .6, 1.2}, {"porta_c", "a", "c", 1, .6, 1.2}}
    );
    CHECK(bifurcada.residuoMaximoKgS < 1e-9);
    CHECK(bifurcada.internas.at(0).vazaoAParaBKgS > 0);
    CHECK(bifurcada.internas.at(1).vazaoAParaBKgS > 0);
    const auto desconectada = mqc::resolveRedePressao
    (
        {"casa_1", "casa_2"},
        {{"c1_leste", "casa_1", 3, 1, .6, 1.2},
         {"c1_oeste", "casa_1", -3, 1, .6, 1.2},
         {"c2_leste", "casa_2", 5, 1, .6, 1.2},
         {"c2_oeste", "casa_2", -5, 1, .6, 1.2}}
    );
    CHECK(desconectada.numeroComponentes == 2);
    CHECK(desconectada.residuoMaximoKgS < 1e-9);
    CHECK_PROXIMO(desconectada.pressoesZonaPa.at("casa_1"), 0, 1e-9);
    CHECK_PROXIMO(desconectada.pressoesZonaPa.at("casa_2"), 0, 1e-9);
    return mqcTeste::resultado();
}
