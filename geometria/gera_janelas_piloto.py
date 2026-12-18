#!/usr/bin/env python3
"""Cria variante E4 com patches de janela, sem alterar a malha original."""
import argparse
import json
import math
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "malha"))
import gera_geometria as gg
import confere_malha as cm


def configura():
    with open(os.path.join(HERE, "janelas_piloto.json")) as f:
        return json.load(f)


def janelas(config, individuais=False):
    for chave in ("largura_m", "altura_m", "peitoril_por_pavimento_m",
                  "tolerancia_selecao_m", "erro_relativo_area_maximo"):
        if not math.isfinite(config[chave]) or config[chave] <= 0:
            raise ValueError("{} deve ser positivo e finito".format(chave))
    p = gg.le_parametros()
    dim = gg.dimensoes(p)
    casas = gg.le_casas()
    altura_pavimento = p["pe_direito_m"] + p["espessura_laje_m"]
    if p["casa_largura_m"] != 9.0 or p["casa_profundidade_m"] != 12.0:
        raise ValueError("configuracao das janelas exige fachadas de 9 m e 12 m")
    grupos = {}
    for nome in "ABCD":
        c = gg.casa_geometria(nome, casas[nome], p, dim)
        for andar in range(casas[nome]["pavimentos"]):
            z0 = andar * altura_pavimento + config["peitoril_por_pavimento_m"]
            z1 = z0 + config["altura_m"]
            if z0 <= andar * altura_pavimento or z1 >= (andar + 1) * altura_pavimento:
                raise ValueError("janela fora do pavimento " + nome)
            for ori, fixo, inicio, chave in (
                    ("oeste", c["x0"], c["ya"], "inicio_fachada_12m_m"),
                    ("leste", c["x1"], c["ya"], "inicio_fachada_12m_m"),
                    ("sul", c["ya"], c["x0"], "inicio_fachada_9m_m"),
                    ("norte", c["yb"], c["x0"], "inicio_fachada_9m_m")):
                zona = ("_terreo" if andar == 0 else "_superior") if nome == "C" else ""
                patch = "casa_{}_janela_{}{}".format(nome, ori, zona)
                boxes = []
                limite = (c["yb"] if ori in ("leste", "oeste") else c["x1"])
                for deslocamento in config[chave]:
                    a = inicio + deslocamento
                    b = a + config["largura_m"]
                    if a <= inicio or b >= limite:
                        raise ValueError("janela fora da fachada " + patch)
                    t = config["tolerancia_selecao_m"]
                    if ori in ("leste", "oeste"):
                        boxes.append(((fixo - t, a, z0), (fixo + t, b, z1)))
                    else:
                        boxes.append(((a, fixo - t, z0), (b, fixo + t, z1)))
                eixo = 1 if ori in ("leste", "oeste") else 0
                if (len(boxes) != 2 or
                        not (boxes[0][1][eixo] <= boxes[1][0][eixo] or
                             boxes[1][1][eixo] <= boxes[0][0][eixo])):
                    raise ValueError("configuracao invalida em " + patch)
                if individuais:
                    for indice, caixa in enumerate(boxes):
                        nome_individual = "{}_{}".format(patch, indice + 1)
                        grupos[nome_individual] = {
                            "casa": nome, "orientacao": ori,
                            "pavimento": andar, "indice": indice + 1,
                            "caixas_m": [caixa]}
                else:
                    grupos[patch] = {"casa": nome, "orientacao": ori,
                                     "pavimento": andar, "caixas_m": boxes}
    return grupos


def vetor(coords):
    return "(" + " ".join("{:.8g}".format(x) for x in coords) + ")"


def area_geometrica_ideal(dado, config):
    """Area das caixas deste patch; agrupado tem duas, individual tem uma."""
    return (len(dado["caixas_m"]) * config["largura_m"] *
            config["altura_m"])


def escreve_dicionarios(destino, grupos, topo_nome="topoSetDict",
                        patch_nome="createPatchDict"):
    acoes = []
    patches = []
    for patch, dado in sorted(grupos.items()):
        partes = []
        for i, (lo, hi) in enumerate(dado["caixas_m"]):
            nome = "{}_{}".format(patch, i)
            partes.append(nome)
            acoes.append(
                "    {{ name {0}; type faceSet; action new; source patchToFace; "
                "patch casa_{1}_paredes; }}\n"
                "    {{ name {0}; type faceSet; action subset; source boxToFace; "
                "box {2} {3}; }}".format(nome, dado["casa"], vetor(lo), vetor(hi)))
        for i, parte in enumerate(partes):
            acoes.append(
                "    {{ name {0}; type faceSet; action {1}; "
                "source faceToFace; set {2}; }}".format(
                    patch, "new" if i == 0 else "add", parte))
        patches.append(
            "    {{ name {0}; patchInfo {{ type wall; }} "
            "constructFrom set; set {0}; }}".format(patch))
    sistema = os.path.join(destino, "system")
    for nome, corpo in (
            (topo_nome, "actions\n(\n" + "\n".join(acoes) + "\n);\n"),
            (patch_nome, "pointSync false;\npatches\n(\n" +
             "\n".join(patches) + "\n);\n")):
        with open(os.path.join(sistema, nome), "w") as f:
            f.write(gg.CABECALHO.format(nome) + "\n" + corpo)


def executa(cmd, destino, opcoes=()):
    with open(os.path.join(destino, "log." + cmd), "w") as log:
        subprocess.check_call([cmd, "-case", destino] + list(opcoes), stdout=log,
                              stderr=subprocess.STDOUT)


def resultado(destino, grupos, config):
    pm = os.path.join(destino, "constant", "polyMesh")
    pontos = cm.le_pontos(pm)
    faces = cm.le_todas_as_faces(pm)
    fronteiras = {n: (ini, qtd) for n, ini, qtd in cm.le_boundary(pm)}
    pasta = os.path.join(destino, "superficies")
    os.makedirs(pasta, exist_ok=True)
    ideais = os.path.join(destino, "janelas_geometria_ideal")
    os.makedirs(ideais, exist_ok=True)
    for nome, dado in grupos.items():
        triangulos = []
        for lo, hi in dado["caixas_m"]:
            z0, z1 = lo[2], hi[2]
            if dado["orientacao"] in ("leste", "oeste"):
                x = (lo[0] + hi[0]) / 2.0
                sentido = 1 if dado["orientacao"] == "leste" else -1
                triangulos.extend(gg.quad(
                    (x, lo[1], z0), (x, hi[1], z0),
                    (x, hi[1], z1), (x, lo[1], z1), (sentido, 0, 0)))
            else:
                y = (lo[1] + hi[1]) / 2.0
                sentido = 1 if dado["orientacao"] == "norte" else -1
                triangulos.extend(gg.quad(
                    (lo[0], y, z0), (hi[0], y, z0),
                    (hi[0], y, z1), (lo[0], y, z1), (0, sentido, 0)))
        caminho = os.path.join(ideais, nome + ".stl")
        gg.escreve_stl(caminho, nome, triangulos)
        medida, _ = gg.area_e_caixa(gg.le_stl(caminho))
        if abs(medida - area_geometrica_ideal(dado, config)) > 1e-6:
            raise ValueError("area da geometria ideal incorreta: " + nome)
    resultados = {}
    for nome, (inicio, quantidade) in fronteiras.items():
        if not nome.startswith("casa_"):
            continue
        triangulos = []
        area = 0.0
        areas_janelas = [0.0] * len(grupos[nome]["caixas_m"]) if nome in grupos else []
        faces_janelas = [0] * len(areas_janelas)
        for face in faces[inicio:inicio + quantidade]:
            a, _ = cm.area_e_momento(pontos, face)
            area += a
            if nome in grupos:
                centro = [sum(pontos[v][i] for v in face) / len(face)
                          for i in range(3)]
                matches = [j for j, (lo, hi) in enumerate(grupos[nome]["caixas_m"])
                           if all(lo[k] <= centro[k] <= hi[k] for k in range(3))]
                if len(matches) != 1:
                    raise ValueError("{}: face fora de uma unica janela: {}".format(
                        nome, centro))
                areas_janelas[matches[0]] += a
                faces_janelas[matches[0]] += 1
            for i in range(1, len(face) - 1):
                triangulos.append((pontos[face[0]], pontos[face[i]],
                                   pontos[face[i + 1]]))
        if triangulos:
            gg.escreve_stl(os.path.join(pasta, nome + ".stl"), nome, triangulos)
        if nome in grupos:
            esperada = area_geometrica_ideal(grupos[nome], config)
            erro_relativo = abs(area - esperada) / esperada
            if quantidade == 0 or erro_relativo > config["erro_relativo_area_maximo"]:
                raise ValueError("{}: area da malha {:.6f} m2; esperada {:.6f}"
                                 .format(nome, area, esperada))
            area_janela = config["largura_m"] * config["altura_m"]
            if any(n == 0 or abs(a / area_janela - 1) >
                   config["erro_relativo_area_maximo"]
                   for n, a in zip(faces_janelas, areas_janelas)):
                raise ValueError("{}: janela sem faces ou fora da tolerancia de area"
                                 .format(nome))
            resultados[nome] = dict(grupos[nome], faces=quantidade,
                                    area_malha_m2=area, area_geometrica_m2=esperada,
                                    areas_janelas_m2=areas_janelas,
                                    faces_por_janela=faces_janelas,
                                    diferenca_percentual=(area / esperada - 1) * 100)
    ausentes = set(grupos) - set(resultados)
    if ausentes:
        raise ValueError("patches de janela ausentes: " + ", ".join(sorted(ausentes)))
    with open(os.path.join(destino, "janelas.json"), "w") as f:
        json.dump({"configuracao": config, "patches": resultados}, f,
                  indent=2, sort_keys=True)
        f.write("\n")
    print("{} patches de janela, {} faces, area total {:.3f} m2; erro maximo {:.2f}%".format(
        len(resultados), sum(v["faces"] for v in resultados.values()),
        sum(v["area_malha_m2"] for v in resultados.values()),
        max(abs(v["diferenca_percentual"]) for v in resultados.values())))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default=os.path.join(
        ROOT, "familias/quarteirao/cenarios/E4"))
    parser.add_argument("--destino", required=True)
    parser.add_argument("--verificar", action="store_true",
                        help="verifica patches ja criados no destino")
    parser.add_argument("--individuais", action="store_true",
                        help="um patch por janela fisica, para cenarios de abertura")
    parser.add_argument("--cenario", choices=gg.CENARIOS, default="E4")
    args = parser.parse_args()
    base = os.path.abspath(args.base)
    destino = os.path.abspath(args.destino)
    if not args.verificar and os.path.exists(destino):
        raise ValueError("destino ja existe: " + destino)
    config = configura()
    grupos = {nome: dado for nome, dado in janelas(config, args.individuais).items()
              if dado["casa"] in gg.CASAS_POR_CENARIO[args.cenario]}
    if not grupos:
        raise ValueError("cenario sem janelas: " + args.cenario)
    if args.verificar:
        resultado(destino, grupos, config)
        return
    os.makedirs(os.path.join(destino, "constant"))
    shutil.copytree(os.path.join(base, "constant", "polyMesh"),
                    os.path.join(destino, "constant", "polyMesh"))
    shutil.copytree(os.path.join(base, "system"), os.path.join(destino, "system"))
    open(os.path.join(destino, "case.foam"), "w").close()
    escreve_dicionarios(destino, grupos)
    executa("topoSet", destino)
    executa("createPatch", destino, ("-overwrite",))
    resultado(destino, grupos, config)
    print("variante: " + destino)


if __name__ == "__main__":
    main()
