#!/usr/bin/env python3
"""Prepara contrato experimental de quatro zonas por pavimento."""
import argparse
import copy
import json
import os
import sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(RAIZ, "geometria"))
sys.path.insert(0, os.path.join(RAIZ, "malha"))
sys.path.insert(0, os.path.join(RAIZ, "geometria", "malhas_cad_e4"))
import dono_da_face
import identificadores_e4 as ids
import gera_geometria as geometria
import quadrantes_superficie
import confere_malha


def _componentes_por_construcao(c, base, casa, andar, i, medidas):
    """Componentes da zona i quando o patch ``base`` foi dividido por dono.

    O patch da propria zona vira o componente original (peso 1, declarado); o
    pedaco de cobertura (empena) vira ``<nome>_empena``, mesmas propriedades e
    orientacao, ligado ao patch ``base__cobertura`` por projecao geometrica.
    """
    dono = base + dono_da_face.SEPARADOR + ids.nome_execucao(
        ids.zona_id(casa.lower(), andar, ids.QUADRANTES[i]))
    cobertura = dono_da_face.nome_patch(base, "cobertura", None)
    if not any(m.startswith(base + dono_da_face.SEPARADOR) for m in medidas):
        raise ValueError("patch ausente: " + base)
    resultado = []
    for patch, nome in ((dono, c["nome"]), (cobertura, c["nome"] + "_empena")):
        if patch in medidas and medidas[patch][i] > 0.0:
            novo = copy.deepcopy(c)
            novo["nome"] = nome
            novo["area_m2"] = medidas[patch][i]
            novo["patch_cfd"] = patch
            resultado.append(novo)
    return resultado


def gera(caso):
    with open(os.path.join(caso, "caso_janelas.json")) as f:
        contrato = json.load(f)
    if not contrato.get("janelas_reais"):
        raise ValueError("requer caso com janelas reais")
    p = geometria.le_parametros()
    infos = geometria.le_casas()
    dimensoes = geometria.dimensoes(p)
    pm = os.path.join(caso, "constant", "polyMesh")
    pontos = confere_malha.le_pontos(pm)
    faces = confere_malha.le_todas_as_faces(pm)
    medidas = {}
    declarados = {}
    for patch, inicio, quantidade in confere_malha.le_boundary(pm):
        if not patch.startswith("casa_") or not quantidade:
            continue
        nome = patch.split("_")[1]
        geo = geometria.casa_geometria(nome, infos[nome], p, dimensoes)
        # Superficie-zona por construcao: patch de zona-dona tem peso 1 para
        # ela, sem divisao geometrica; cobertura e patch nao dividido seguem
        # a projecao por quadrante
        dono = dono_da_face.zona_do_patch(patch)
        peso_declarado = None
        if dono is not None and dono[1] is not None:
            peso_declarado = [0.0] * 4
            peso_declarado[ids.QUADRANTES.index(dono[1].split("/")[-1])] = 1.0
            declarados[patch] = peso_declarado
        areas = [0.0] * 4
        for face in faces[inicio:inicio + quantidade]:
            vertices = [pontos[i] for i in face]
            frac = peso_declarado or quadrantes_superficie.fracoes(
                vertices, geo["xm"], (geo["ya"] + geo["yb"]) / 2.0)
            area, _ = confere_malha.area_e_momento(pontos, face)
            for i in range(4):
                areas[i] += area * frac[i]
        medidas[patch] = areas
    for casa in contrato["casas"]:
        nome = casa["nome"]
        pavimentos = (casa["zonas"] if "zonas" in casa else [{
            "nome": "terreo", "volume_ar_m3": casa["volume_ar_m3"],
            "condicoes_zona": casa["condicoes_zona"], "componentes": casa["componentes"]}])
        zonas = []
        ligacoes = []
        for pavimento in pavimentos:
            andar = pavimento["nome"]
            if andar not in ("terreo", "superior"):
                raise ValueError("pavimento desconhecido: " + andar)
            for i in range(4):
                zona = {"nome": "{}_q{}".format(andar, i),
                        "volume_ar_m3": pavimento["volume_ar_m3"] / 4.0,
                        "condicoes_zona": copy.deepcopy(pavimento["condicoes_zona"]),
                        "componentes": []}
                zona["condicoes_zona"]["ganho_interno_convectivo_W"] /= 4.0
                for componente in pavimento["componentes"]:
                    c = copy.deepcopy(componente)
                    if c["orientacao"] == "solo":
                        c["area_m2"] /= 4.0
                    else:
                        patch = "casa_{}_{}".format(nome, c["nome"])
                        if nome == "C" and c["nome"].startswith(("parede_", "janela_")):
                            patch += "_" + andar
                        if patch not in medidas:
                            zona["componentes"].extend(
                                _componentes_por_construcao(
                                    c, patch, nome, andar, i, medidas))
                            continue
                        c["area_m2"] = medidas[patch][i]
                        if c["area_m2"] <= 0.0:
                            continue
                        c["patch_cfd"] = patch
                    zona["componentes"].append(c)
                zonas.append(zona)
            exemplo = next(c for c in pavimento["componentes"]
                           if c["nome"].startswith("parede_"))
            for a, b, comprimento in (
                    (0, 1, p["casa_largura_m"] / 2.0),
                    (2, 3, p["casa_largura_m"] / 2.0),
                    (0, 2, p["casa_profundidade_m"] / 2.0),
                    (1, 3, p["casa_profundidade_m"] / 2.0)):
                ligacoes.append({
                    "nome": "parede_{}_q{}_q{}".format(andar, a, b),
                    "zona_a": "{}_q{}".format(andar, a),
                    "zona_b": "{}_q{}".format(andar, b),
                    "area_m2": comprimento * p["pe_direito_m"],
                    "resistencia_condutiva_m2K_W": exemplo["resistencia_condutiva_m2K_W"],
                    "capacidade_areal_J_m2K": exemplo["capacidade_areal_J_m2K"],
                    "h_zona_a_W_m2K": exemplo["h_interno_W_m2K"],
                    "h_zona_b_W_m2K": exemplo["h_interno_W_m2K"],
                    "emissividade_zona_a": exemplo["emissividade_interna"],
                    "emissividade_zona_b": exemplo["emissividade_interna"]})
        if len(pavimentos) == 2:
            if len(casa["acoplamentos_interzonais"]) != 1:
                raise ValueError("esperada uma laje original na casa " + nome)
            for i in range(4):
                lig = copy.deepcopy(casa["acoplamentos_interzonais"][0])
                lig["nome"] += "_q{}".format(i)
                lig["zona_a"] = "terreo_q{}".format(i)
                lig["zona_b"] = "superior_q{}".format(i)
                lig["area_m2"] /= 4.0
                ligacoes.append(lig)
        casa["zonas"] = zonas
        casa["acoplamentos_interzonais"] = ligacoes
        casa["troca_ar_interzonal_kg_s"] = 0.0
        casa["modelo_zonas"] = "quadrantes_experimental"
        casa.pop("componentes", None)
        casa.pop("condicoes_zona", None)
    if declarados:
        contrato["pesos_declarados"] = declarados
    contrato["quadrantes"] = {
        "ordem": ["x_menor_y_menor", "x_menor_y_maior",
                  "x_maior_y_menor", "x_maior_y_maior"],
        "parede_interna": "propriedades hipoteticas da parede externa",
        "troca_ar_por_portas": False,
        "estado": "contrato experimental; ainda nao acoplado ao CFD"}
    return contrato


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("caso")
    parser.add_argument("saida")
    args = parser.parse_args()
    dados = gera(os.path.abspath(args.caso))
    with open(args.saida, "x") as f:
        json.dump(dados, f, indent=2, sort_keys=True)
        f.write("\n")
    print("Contrato experimental criado: " + args.saida)


if __name__ == "__main__":
    main()
