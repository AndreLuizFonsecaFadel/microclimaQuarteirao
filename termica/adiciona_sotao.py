#!/usr/bin/env python3
"""Acrescenta a zona termica ``sotao`` (D101: zona:<casa>/sotao/unico) a um
caso_quadrantes.json das casas de telhado em duas aguas.

O telhado e as empenas deixam as zonas do ultimo pavimento e passam a ser
componentes do sotao, que e uma zona unica por casa na fatia 4 (as fatias 0-3
sao os quadrantes). Os patches movidos ganham pesos declarados [0,0,0,0,1].
Entre cada quadrante do ultimo pavimento e o sotao entra um forro (ligacao).

Hipoteses declaradas (PENDENTE-d101-sotao-casas-ABC), nenhuma medida:
  - propriedades do forro = as da laje do projeto (R, capacidade, h);
  - sotao sem ganho interno e com renovacao de ar configuravel (padrao 1 /h,
    a convencao das demais zonas);
  - volume = secao do prisma de telhado (com a faixa plana da cumeeira) x
    profundidade da casa, descontada a banda de laje.

Uso: adiciona_sotao.py <entrada.json> <saida.json> [--renovacoes N]
"""
import argparse
import copy
import json
import os
import sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(RAIZ, "geometria"))
import gera_geometria

FATIA_SOTAO = 4
NOME_SOTAO = "sotao"
CUMEEIRA_LARGURA_M = 1.0  # SALOME_CUMEEIRA_LARGURA padrao de gera_cad_e4_salome.py
FORRO = {"resistencia_condutiva_m2K_W": 0.1142857143,
         "capacidade_areal_J_m2K": 400000.0,
         "h_zona_a_W_m2K": 3.0, "h_zona_b_W_m2K": 2.0,
         "emissividade_zona_a": 0.9, "emissividade_zona_b": 0.9}


def volume_sotao(geo):
    """Secao trapezoidal do prisma de telhado vezes a profundidade da casa."""
    meia = 0.5 * CUMEEIRA_LARGURA_M
    if meia >= geo["sv"]:
        raise ValueError("cumeeira maior que a largura util do telhado")
    altura = geo["r"] * (1.0 - meia / geo["sv"])
    largura = geo["x1"] - geo["x0"]
    return 0.5 * (largura + 2.0 * meia) * altura * (geo["yb"] - geo["ya"])


def da_cobertura(componente):
    return (componente.get("tipo") == "telhado"
            or str(componente.get("patch_cfd", "")).endswith("__cobertura"))


def agrega(componentes):
    """Soma as areas de componentes de mesmo (nome, patch); o resto tem de ser igual."""
    por_chave = {}
    for c in componentes:
        chave = (c["nome"], c.get("patch_cfd"))
        if chave not in por_chave:
            por_chave[chave] = copy.deepcopy(c)
            continue
        base = por_chave[chave]
        for campo in set(base) | set(c):
            if campo != "area_m2" and base.get(campo) != c.get(campo):
                raise ValueError("componente {} difere em {} entre quadrantes".format(
                    chave, campo))
        base["area_m2"] += c["area_m2"]
    return list(por_chave.values())


def adiciona_sotao_casa(casa, geo, renovacoes):
    zonas_topo = [z for z in casa["zonas"]
                  if any(da_cobertura(c) for c in z["componentes"])]
    if not zonas_topo:
        raise ValueError("casa {} sem componente de cobertura".format(casa["nome"]))
    movidos = []
    for zona in zonas_topo:
        movidos.extend(c for c in zona["componentes"] if da_cobertura(c))
        zona["componentes"] = [c for c in zona["componentes"] if not da_cobertura(c)]
    componentes = agrega(movidos)
    base = copy.deepcopy(zonas_topo[0]["condicoes_zona"])
    base.update({"renovacoes_ar_h": renovacoes, "ganho_interno_convectivo_W": 0.0,
                 "fracao_solar_transmitida_direta_ao_ar": 0.0,
                 "distribuicao_solar_interna": "proporcional_area_opaca"})
    if "fracao_janela_area_piso" in base:
        base["fracao_janela_area_piso"] = 0.0
    casa["zonas"].append({"nome": NOME_SOTAO, "fatia": FATIA_SOTAO,
                          "volume_ar_m3": volume_sotao(geo),
                          "condicoes_zona": base, "componentes": componentes})
    area_forro = (geo["x1"] - geo["x0"]) * (geo["yb"] - geo["ya"]) / 4.0
    for zona in zonas_topo:
        ligacao = {"nome": "forro_" + zona["nome"], "zona_a": zona["nome"],
                   "zona_b": NOME_SOTAO, "area_m2": area_forro}
        ligacao.update(FORRO)
        casa["acoplamentos_interzonais"].append(ligacao)
    return [c["patch_cfd"] for c in componentes if "patch_cfd" in c]


def adiciona_sotao(contrato, renovacoes=1.0):
    novo = copy.deepcopy(contrato)
    if any(z["nome"] == NOME_SOTAO for c in novo["casas"] for z in c["zonas"]):
        raise ValueError("contrato ja tem sotao")
    parametros = gera_geometria.le_parametros()
    casas = gera_geometria.le_casas()
    dimensoes = gera_geometria.dimensoes(parametros)
    declarados = novo.setdefault("pesos_declarados", {})
    feitas = []
    for casa in novo["casas"]:
        if casa.get("cobertura") != "telhado_2_aguas":
            continue
        geo = gera_geometria.casa_geometria(
            casa["nome"], casas[casa["nome"]], parametros, dimensoes)
        for patch in adiciona_sotao_casa(casa, geo, renovacoes):
            if patch in declarados:
                raise ValueError("patch de cobertura ja tem pesos: " + patch)
            declarados[patch] = [0.0, 0.0, 0.0, 0.0, 1.0]
        feitas.append(casa["nome"])
    if not feitas:
        raise ValueError("nenhuma casa de telhado em duas aguas")
    novo.setdefault("quadrantes", {})["sotao"] = (
        "zona unica por casa (fatia 4) com telhado e empenas; forro, volume e "
        "renovacao de ar sao hipoteses (PENDENTE-d101-sotao-casas-ABC)")
    return novo, feitas


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("entrada")
    ap.add_argument("saida")
    ap.add_argument("--renovacoes", type=float, default=1.0)
    args = ap.parse_args()
    with open(args.entrada) as arq:
        contrato = json.load(arq)
    novo, feitas = adiciona_sotao(contrato, args.renovacoes)
    with open(args.saida, "w") as arq:
        json.dump(novo, arq, indent=2, sort_keys=True)
        arq.write("\n")
    print("sotao em casas {} -> {}".format(",".join(feitas), args.saida))


if __name__ == "__main__":
    main()
