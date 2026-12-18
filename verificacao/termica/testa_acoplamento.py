#!/usr/bin/env python3
"""Teste controlado do contrato externo -> interno D71."""
import json
import os
import shutil
import sys
import tempfile


RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(RAIZ, "termica"))
import acopla_externo_interno as acopla
import modelo_zona


def perto(a, b, tol, mensagem):
    if abs(a - b) > tol:
        raise AssertionError("{}: {} vs {}".format(mensagem, a, b))


def escreve_media(raiz, patch):
    caminho = os.path.join(raiz, "postProcessing", "media_" + patch, "0")
    os.makedirs(caminho)
    with open(os.path.join(caminho, "surfaceFieldValue.dat"), "w") as f:
        f.write("# Time areaAverage(qr) areaAverage(wallHeatFlux) areaAverage(T)\n")
        f.write("10 -100 130 310\n")


def testa_janelas_reais(tmp):
    with open(os.path.join(RAIZ, "termica", "caso_permanente_15h.json")) as f:
        caso = json.load(f)
    caso["janelas_reais"] = True
    caminho = os.path.join(tmp, "contrato_janelas.json")
    with open(caminho, "w") as f:
        json.dump(caso, f)
    medias = {}
    for casa in acopla.CASAS:
        zonas = ("terreo", "superior") if casa == "C" else (None,)
        for zona in zonas:
            for ori in acopla.ORIENTACOES:
                parede = acopla.nome_patch_parede(casa, ori, zona)
                janela = acopla.nome_patch_janela(casa, ori, zona)
                medias[parede] = {"qr_W_m2": 15.0,
                                  "qprimaryRad_W_m2": -25.0,
                                  "wallHeatFlux_W_m2": 15.0}
                medias[janela] = {"qr_W_m2": 10.0,
                                  "qprimaryRad_W_m2": -10.0,
                                  "wallHeatFlux_W_m2": 20.0}
        for ori in acopla.partes_cobertura(casa):
            medias["casa_{}_{}".format(casa, ori)] = {
                "qr_W_m2": 15.0, "qprimaryRad_W_m2": -25.0,
                "wallHeatFlux_W_m2": 15.0}
    entrada = acopla.prepara_entrada_medias(medias, caminho, 298.15, "teste")
    componentes = {c["nome"]: c for c in entrada["casas"][0]["componentes"]}
    perto(componentes["parede_norte"]["fluxo_solar_absorvido_externo_W_m2"],
          65.0, 1e-10, "solar parede")
    perto(componentes["janela_norte"]["fluxo_solar_absorvido_externo_W_m2"],
          30.0, 1e-10, "solar janela")
    perto(componentes["janela_norte"]["irradiancia_solar_W_m2"],
          300.0, 1e-10, "irradiancia janela")
    inicial = modelo_zona.calcula_dados(caso)
    estado = modelo_zona.extrai_estado_temico(inicial)
    resultado = modelo_zona.calcula_dados_transiente(entrada, estado, 1.0, 600.0)
    esperado = sum(c["area_m2"] * c["irradiancia_solar_W_m2"] *
                   c["transmitancia_solar"] for c in componentes.values())
    perto(resultado["casas"][0]["solar_transmitido_janelas_W"], esperado,
          1e-6, "solar CFD nao deve ser escalado novamente")
    saidas = acopla.temperaturas_patches(entrada, resultado)
    superficies = {s["nome"]: s for s in resultado["casas"][0]["superficies"]}
    perto(saidas["casa_A_janela_norte"],
          superficies["janela_norte"]["temperatura_face_externa_K"], 1e-10,
          "temperatura propria da janela")
    perto(saidas["casa_A_parede_norte"],
          superficies["parede_norte"]["temperatura_face_externa_K"], 1e-10,
          "temperatura propria da parede")
    if len(saidas) != 47:
        raise AssertionError("numero incorreto de patches acoplados")
    del medias["casa_A_janela_norte"]
    try:
        acopla.prepara_entrada_medias(medias, caminho, 298.15, "teste")
    except ValueError:
        pass
    else:
        raise AssertionError("janela sem dados CFD foi aceita")


def testa_janelas_individuais():
    componentes = {
        "janela_norte_1": {"patch_cfd": "casa_A_janela_norte_1"},
        "janela_norte_2": {"patch_cfd": "casa_A_janela_norte_2"}}
    esperado = [("casa_A_janela_norte_1", "janela_norte_1"),
                ("casa_A_janela_norte_2", "janela_norte_2")]
    if acopla.janelas_reais_da_orientacao(componentes, "A", "norte") != esperado:
        raise AssertionError("patches individuais de janela nao foram preservados")


def main():
    tmp = tempfile.mkdtemp(prefix="teste_acoplamento_D71_")
    try:
        for casa in acopla.CASAS:
            for ori in acopla.ORIENTACOES:
                if casa == "C":
                    for zona in ("terreo", "superior"):
                        escreve_media(tmp, acopla.nome_patch_parede(
                            casa, ori, zona))
                else:
                    escreve_media(tmp, acopla.nome_patch_parede(casa, ori))
            for ori in acopla.partes_cobertura(casa):
                escreve_media(tmp, "casa_{}_{}".format(casa, ori))
        entrada = acopla.prepara_entrada(
            tmp, os.path.join(RAIZ, "termica", "caso_permanente_15h.json"), 298.15)
        comp = {c["nome"]: c for c in entrada["casas"][0]["componentes"]}
        perto(comp["parede_norte"]["fluxo_conveccao_externo_para_superficie_W_m2"],
              -30.0, 1e-12, "sinal da conveccao")
        perto(comp["parede_norte"]["fluxo_solar_absorvido_externo_W_m2"],
              100.0, 1e-12, "solar parede")
        perto(comp["janela_norte"]["fluxo_solar_absorvido_externo_W_m2"],
              20.0, 1e-12, "solar janela virtual")
        perto(comp["janela_norte"]["irradiancia_solar_W_m2"],
              200.0, 1e-12, "irradiancia inferida")
        caminho = os.path.join(tmp, "entrada.json")
        with open(caminho, "w") as f:
            json.dump(entrada, f)
        resultado = modelo_zona.calcula(caminho)
        if not all(c["convergiu"] for c in resultado["casas"]):
            raise AssertionError("modelo interno nao convergiu")
        casa_c = next(c for c in resultado["casas"] if c["nome"] == "C")
        if len(casa_c["zonas"]) != 2:
            raise AssertionError("acoplamento deve preservar duas zonas em C")
        patches = acopla.temperaturas_patches(entrada, resultado)
        esperados_c = [acopla.nome_patch_parede("C", ori, zona)
                       for zona in ("terreo", "superior")
                       for ori in acopla.ORIENTACOES]
        if not all(p in patches for p in esperados_c):
            raise AssertionError("temperaturas por pavimento ausentes")
        testa_janelas_reais(tmp)
        testa_janelas_individuais()
        print("OK: sinais, janelas virtuais, duas zonas e solucao interna D71/D73")
    finally:
        shutil.rmtree(tmp)
    return 0


if __name__ == "__main__":
    sys.exit(main())
