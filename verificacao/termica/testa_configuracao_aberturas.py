#!/usr/bin/env python3
"""Testes do catalogo fechado por padrao de portas e janelas."""
from __future__ import print_function

import json
import os
import sys
import tempfile

RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), "../.."))
sys.path.insert(0, os.path.join(RAIZ, "termica"))
import configuracao_aberturas as configuracao
import prepara_caso_externo as prepara


def falha(condicao, texto):
    if not condicao:
        raise AssertionError(texto)


def main():
    base = configuracao.carrega_configuracao()
    falha(len(base) == 61, "E4 deve ter 20 portas, 40 janelas e uma escada")
    falha(not configuracao.ativas(base), "padrao deve manter tudo fechado")
    portas = [x for x in base.values() if x["tipo"] == "porta"]
    janelas = [x for x in base.values() if x["tipo"] == "janela"]
    escadas = [x for x in base.values() if x["tipo"] == "escada"]
    falha(len(portas) == 20 and len(janelas) == 40 and len(escadas) == 1,
          "contagem por tipo")
    falha(escadas[0]["area_maxima_m2"] == 4.0,
          "projecao da caixa da escada deve virar area opt-in")
    falha(base["entidade:a/terreo/janela/norte-1"]["patch_cfd_individual"] ==
          "casa_A_janela_norte_1", "patch individual da janela A")
    falha(base["entidade:c/superior/janela/leste-2"]["patch_cfd_individual"] ==
          "casa_C_janela_leste_superior_2", "patch individual da janela C")
    falha(base["entidade:a/terreo/janela/norte-1"]["zona_d101"] ==
          "zona:a/terreo/noroeste", "norte-1 deve pertencer ao quadrante oeste")
    falha(base["entidade:a/terreo/janela/sul-2"]["zona_d101"] ==
          "zona:a/terreo/sudeste", "sul-2 deve pertencer ao quadrante leste")
    falha(base["entidade:c/superior/janela/leste-2"]["zona_d101"] ==
          "zona:c/superior/nordeste", "pavimento e quadrante devem compor ID")
    falha(base["entidade:a/terreo/janela/norte-1"]["fracao_solar_transmitida"] == 1.0,
          "solar deve ser integral por padrao, independente do ar")
    alvo = "entidade:a/terreo/janela/norte-1"
    arq = tempfile.NamedTemporaryFile(mode="w", delete=False)
    try:
        json.dump({"aberturas": {alvo: {"estado": "fechada", "fracao_aberta": 0.0,
                                          "fracao_solar_transmitida": .25}}}, arq)
        arq.close()
        escolhido = configuracao.carrega_configuracao(arq.name)
        falha(not configuracao.ativas(escolhido), "ar fechado nao entra na rede")
        falha(escolhido[alvo]["area_maxima_m2"] == 2.0, "area nominal da janela")
        falha(escolhido[alvo]["fracao_solar_transmitida"] == .25,
              "solar nao depende de abertura de ar")
        aberto = configuracao.carrega_configuracao(
            os.path.join(RAIZ, "termica", "cenario_aberturas_exemplo.json"))
        manifesto = configuracao.manifesto_cfd(
            aberto, {"casa_A_janela_norte_1": 2.15912689})
        falha(len(manifesto) == 1, "somente janela externa aberta entra no CFD")
        falha(manifesto[0]["zona_d101"] == "zona:a/terreo/noroeste",
              "manifesto deve manter a zona D101 real")
        falha(manifesto[0]["zona_modelo"] == "A", "zona legado explicita")
        falha(manifesto[0]["adaptador_zona"] == "legado-agregado",
              "adaptador agregado nao pode se passar pelo no D101")
        falha(abs(manifesto[0]["area_efetiva_m2"] - 1.079563445) < 1e-9,
              "fracao de abertura reduz a area efetiva, nao a malha")
        falha(manifesto[0]["coeficiente_descarga"] == .6,
              "Cd hipotetico deve ser explicito no contrato")
        interno = configuracao.carrega_configuracao()
        porta = "entidade:c/terreo/porta/oeste"
        escada = "entidade:c/terreo-superior/escada/principal"
        with open(arq.name, "w") as saida:
            json.dump({"aberturas": {porta: {"estado": "aberta"},
                                      escada: {"estado": "aberta"}}}, saida)
        interno = configuracao.carrega_configuracao(arq.name)
        arestas = configuracao.arestas_internas(interno)
        falha(len(arestas) == 2 and any(x["tipo"] == "escada" and
                                         x["area_efetiva_m2"] == 4.0
                                         for x in arestas),
              "porta e escada abertas devem entrar na rede")
        with open(arq.name, "w") as saida:
            json.dump({"todas_abertas": True}, saida)
        todas = configuracao.carrega_configuracao(arq.name)
        falha(len(configuracao.ativas(todas)) == 61,
              "cenario todas_abertas deve abrir catalogo inteiro")
        falha(len(configuracao.arestas_internas(todas)) == 21,
              "cenario todas_abertas deve incluir portas e escada")
        calibrado = configuracao.carrega_configuracao(os.path.join(
            RAIZ, "termica", "cenario_aberturas_1ach.json"))
        falha(len(configuracao.ativas(calibrado)) == 61,
              "cenario 1 ACH deve manter todas as arestas abertas")
        exemplo_calibrado = calibrado[alvo]
        falha(abs(exemplo_calibrado["coeficiente_descarga"] - .2) < 1e-12,
              "cenario 1 ACH deve declarar Cd calibrado")
        falha(abs(exemplo_calibrado["fracao_aberta"] - .01141881125) < 1e-12,
              "cenario 1 ACH deve declarar area efetiva calibrada")
        falha(abs(exemplo_calibrado["coeficiente_descarga"] *
                  exemplo_calibrado["fracao_aberta"] / .6 -
                  .0038062704167) < 1e-8,
              "produto Cd-area deve reproduzir o fator da meta 1 ACH")
        componentes = [{"patch_cfd": "casa_A_janela_norte_1",
                        "transmitancia_solar": .75}]
        prepara.aplica_transmissao_solar_janelas(componentes, escolhido)
        falha(componentes[0]["transmitancia_solar"] == .1875,
              "contrato deve receber fator solar independente")
        destino = arq.name + "-nao-criado"
        try:
            prepara.prepara("/base-inexistente", destino, 1.0,
                            cenario_aberturas=arq.name)
        except ValueError as erro:
            falha("--janelas-individuais" in str(erro),
                  "cenario sem patches individuais deve ser recusado")
        else:
            raise AssertionError("cenario sem patches individuais foi aceito")
        falha(not os.path.exists(destino), "recusa nao deve criar destino")
    finally:
        os.unlink(arq.name)
    print("OK: catalogo de 61 aberturas e solar independente da abertura de ar")


if __name__ == "__main__":
    main()
