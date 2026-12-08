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
    return mqcTeste::resultado();
}
