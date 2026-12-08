#!/usr/bin/env python3
"""Gera os dicionarios da malha grosseira (Fase 2, D49) de cada cenario.

Python 3.6, so stdlib. Le geometria/parametros.json, malha/parametros_malha.json e as
funcoes de geometria/gera_geometria.py; escreve em
familias/quarteirao/cenarios/<E>/system/:
    snappyHexMeshDict, topoSetDict, createPatchDict, changeDictionaryDict, Allmesh
e usa o blockMeshDict que o gera_geometria.py ja escreveu (malha de fundo de 8 m,
igual nos 6 cenarios).

Uso: python3 malha/gera_malha.py [--arestas=modo:nivel] [--resolucao=0.5]
       [--geometria=DIR] [--destino=DIR] [E0a ... E4]
(sem argumento = os 6, arestas do parametros_malha.json, escrita no proprio cenario).
--arestas=explicito:N liga o refino de aresta (D54); --destino=DIR escreve a variante
em DIR/<cenario>/ sem tocar nos cenarios oficiais.
--geometria=DIR usa geometria isolada e requer --destino diferente.
"""
import json
import copy
import os
import shutil
import shlex
import stat
import sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(RAIZ, "geometria"))
import gera_geometria as gg  # noqa: E402
import gera_janelas_piloto as jp  # noqa: E402


def le_json(*partes):
    with open(os.path.join(RAIZ, *partes)) as f:
        return json.load(f)


def vec(v):
    return "({:g} {:g} {:g})".format(*v)


def caixas_de_refino(pm, dim):
    """Caixas aninhadas em volta do quarteirao: iguais nos 6 cenarios."""
    qx, qy = dim["quarteirao_x"], dim["quarteirao_y"]
    saida = []
    for n in pm["caixas_de_refino"]["niveis"]:
        m = n["margem_m"]
        saida.append({
            "nome": "refino_nivel{}".format(n["nivel"]),
            "nivel": n["nivel"],
            "min": (qx[0] - m, qy[0] - m, -1.0),
            "max": (qx[1] + m, qy[1] + m, n["altura_m"]),
        })
    return saida


def retangulos_do_solo(cenario, p, dim, casas):
    """{patch: [(xa, ya, xb, yb)]} dos materiais que se separam do solo; o resto e grama."""
    ret = {}
    if cenario != "E0a":
        meia_rua = p["rua_pista_m"] / 2.0
        meia_larg = meia_rua + p["calcada_m"]
        x0, x1 = dim["quarteirao_x"]
        ret["rua_asfalto"] = [(x0, -meia_rua, x1, meia_rua)]
        # 3,5 m nao cai em fronteira de celula de 1 m: o empate vai para a rua (1e-3 evita face duplicada)
        ret["calcada"] = [(x0, -meia_larg, x1, -meia_rua - 1e-3), (x0, meia_rua + 1e-3, x1, meia_larg)]
    for c in casas:
        ret["garagem_" + c["nome"]] = [(c["gx0"], c["gya"], c["gx1"], c["gyb"])]
    return ret


def cabecalho(objeto):
    return gg.CABECALHO.format(objeto)


def superficies_meshing(casas, janelas):
    superficies = []
    for c in casas:
        for parte in ("paredes", c["parte_cobertura"]):
            superficies.append("casa_{}_{}".format(c["nome"], parte))
        superficies.extend(sorted(nome for nome in janelas
                                  if nome.startswith("casa_{}_janela_".format(c["nome"]))))
    return superficies


def escreve_snappy(caminho, cenario, casas, pm, dim, arestas, janelas=(),
                   superficies_explicitas=None):
    nivel = pm["nivel_superficie_casa"]["valor"]
    caixas = caixas_de_refino(pm, dim)
    superficies = (list(superficies_explicitas) if superficies_explicitas is not None
                    else superficies_meshing(casas, janelas))
    com_casas = bool(superficies)
    explicito = arestas["modo"] == "explicito" and com_casas
    feicoes = "".join("        {{ file \"{}.eMesh\"; level {}; }}\n".format(s, arestas["nivel"])
                      for s in superficies) if explicito else ""

    with open(caminho, "w") as f:
        f.write(cabecalho("snappyHexMeshDict"))
        f.write("\n// Gerado por malha/gera_malha.py (D49); nao editar a mao.\n")
        f.write("// Cenario {}. Pisos e garagens ficam de fora: coincidem com o fundo do dominio,\n".format(cenario))
        f.write("// e o ar interno das casas sai da malha pelo locationInMesh. Sem camadas de parede.\n\n")
        f.write("castellatedMesh true;\nsnap {};\naddLayers false;\n\n".format("true" if com_casas else "false"))

        f.write("geometry\n{\n")
        for s in superficies:
            f.write("    {0}.stl\n    {{\n        type triSurfaceMesh;\n        name {0};\n    }}\n".format(s))
        for cx in caixas:
            f.write("    {}\n    {{\n        type box;\n        min {};\n        max {};\n    }}\n".format(
                cx["nome"], vec(cx["min"]), vec(cx["max"])))
        f.write("}\n\n")

        f.write("castellatedMeshControls\n{\n")
        f.write("    maxLocalCells 2000000;\n    maxGlobalCells 2000000;\n    minRefinementCells 0;\n")
        f.write("    maxLoadUnbalance 0.10;\n    nCellsBetweenLevels 3;\n")
        f.write("    features\n    (\n{}    );\n".format(feicoes))
        f.write("    refinementSurfaces\n    {\n")
        for s in superficies:
            f.write("        {}\n        {{\n            level ({} {});\n"
                    "            patchInfo {{ type wall; }}\n        }}\n".format(s, nivel, nivel))
        f.write("    }\n    resolveFeatureAngle 30;\n    refinementRegions\n    {\n")
        for cx in caixas:
            f.write("        {}\n        {{\n            mode inside;\n            levels ((1e15 {}));\n"
                    "        }}\n".format(cx["nome"], cx["nivel"]))
        f.write("    }}\n    locationInMesh {};\n    allowFreeStandingZoneFaces true;\n}}\n\n".format(
            vec(pm["ponto_no_ar"]["valor"])))

        f.write("snapControls\n{{\n    nSmoothPatch 3;\n    tolerance 2.0;\n    nSolveIter 100;\n"
                "    nRelaxIter 5;\n    nFeatureSnapIter 10;\n    implicitFeatureSnap {};\n"
                "    explicitFeatureSnap {};\n    multiRegionFeatureSnap false;\n}}\n\n".format(
                    "false" if explicito else "true", "true" if explicito else "false"))
        f.write("addLayersControls\n{\n    relativeSizes true;\n    layers {}\n    expansionRatio 1.0;\n"
                "    finalLayerThickness 0.3;\n    minThickness 0.1;\n}\n\n")
        f.write("meshQualityControls\n{\n    #includeEtc \"caseDicts/mesh/generation/meshQualityDict.cfg\"\n}\n\n")
        f.write("mergeTolerance 1e-6;\n")


def escreve_toposet(caminho, retangulos, tol_z):
    with open(caminho, "w") as f:
        f.write(cabecalho("topoSetDict"))
        f.write("\n// Gerado por malha/gera_malha.py (D49). Separa o patch terreno_grama (fundo do dominio)\n")
        f.write("// por material, pelas pegadas retangulares da geometria; o que sobra e grama.\n\nactions\n(\n")
        for nome, lista in retangulos.items():
            for i, (xa, ya, xb, yb) in enumerate(lista):
                f.write("    {{ name t_{0}_{1}; type faceSet; action new; source patchToFace; patch terreno_grama; }}\n"
                        "    {{ name t_{0}_{1}; type faceSet; action subset; source boxToFace;\n"
                        "      box ({2:g} {3:g} {4:g}) ({5:g} {6:g} {7:g}); }}\n".format(
                            nome, i, xa, ya, -tol_z, xb, yb, tol_z))
            f.write("    {{ name set_{0}; type faceSet; action new; source faceToFace; set t_{0}_0; }}\n".format(nome))
            for i in range(1, len(lista)):
                f.write("    {{ name set_{0}; type faceSet; action add; source faceToFace; set t_{0}_{1}; }}\n".format(nome, i))
        f.write(");\n")


def escreve_createpatch(caminho, retangulos):
    with open(caminho, "w") as f:
        f.write(cabecalho("createPatchDict"))
        f.write("\n// Gerado por malha/gera_malha.py (D49); nao editar a mao.\n\npointSync false;\n\npatches\n(\n")
        for nome in retangulos:
            f.write("    {{\n        name {0};\n        patchInfo {{ type wall; }}\n"
                    "        constructFrom set;\n        set set_{0};\n    }}\n".format(nome))
        f.write(");\n")


def escreve_changedict(caminho):
    # oeste e leste saem do snappyHexMesh como `patch`; o `symmetry` de campo (Fase 5, D58)
    # so e aceito sobre patch de tipo symmetry. createPatch nao troca o tipo de patch existente.
    with open(caminho, "w") as f:
        f.write(cabecalho("changeDictionaryDict"))
        f.write("\n// Gerado por malha/gera_malha.py (D58); nao editar a mao.\n\nboundary\n{\n")
        for nome in ("oeste", "leste"):
            f.write("    {} {{ type symmetry; inGroups List<word> 1(symmetry); }}\n".format(nome))
        f.write("}\n")


def escreve_surfacefeature(caminho, casas, janelas=()):
    with open(caminho, "w") as f:
        f.write(cabecalho("surfaceFeatureExtractDict"))
        f.write("\n// Gerado por malha/gera_malha.py (D54); nao editar a mao.\n\n")
        for superficie in superficies_meshing(casas, janelas):
                f.write("{}.stl\n{{\n    extractionMethod extractFromSurface;\n    writeObj yes;\n"
                        "    extractFromSurfaceCoeffs\n    {{\n        includedAngle 150;\n    }}\n}}\n\n".format(
                            superficie))


def texto_allmesh(explicito, etapas_janelas=""):
    return (ALLMESH.replace(
        "@FEICOES@", "surfaceFeatureExtract           > log.surfaceFeatureExtract 2>&1\n"
        if explicito else "").replace("@JANELAS@", etapas_janelas))


ALLMESH = """#!/bin/sh
# Gerado por malha/gera_malha.py (D49). Serial de proposito: o snappyHexMesh em
# paralelo da malhas que dependem da decomposicao, e aqui os 6 cenarios precisam
# ter a mesma malha longe das casas.
cd "${0%/*}/.." || exit 1
set -e
blockMesh                         > log.blockMesh 2>&1
@FEICOES@snappyHexMesh -overwrite          > log.snappyHexMesh 2>&1
topoSet                           > log.topoSet 2>&1
createPatch -overwrite            > log.createPatch 2>&1
@JANELAS@changeDictionary -constant        > log.changeDictionary 2>&1
checkMesh -allGeometry -allTopology > log.checkMesh 2>&1
touch case.foam
"""


def gera(cenario, p, pm, arestas, destino=None, geometria=None):
    dim = gg.dimensoes(p)
    pasta = (os.path.join(geometria, cenario) if geometria else
             os.path.join(RAIZ, "familias", "quarteirao", "cenarios", cenario))
    sysdir = os.path.join(pasta, "system")
    if not os.path.isfile(os.path.join(sysdir, "blockMeshDict")):
        sys.exit("falta {}/system/blockMeshDict: rode geometria/gera_geometria.py antes".format(cenario))
    todas = gg.le_casas()
    casas = [gg.casa_geometria(n, todas[n], p, dim) for n in gg.CASAS_POR_CENARIO[cenario]]
    ret = retangulos_do_solo(cenario, p, dim, casas)
    janelas = {}
    if geometria:
        with open(os.path.join(pasta, "geometria.json")) as f:
            manifesto = json.load(f)
        if manifesto.get("cenario") != cenario:
            raise ValueError("cenario de geometria inconsistente: " + pasta)
        if "janelas" in manifesto:
            atual = gg.md5(os.path.join(RAIZ, "geometria", "janelas_piloto.json"))
            if manifesto.get("janelas_md5") != atual:
                raise ValueError("geometria de janelas defasada: " + pasta)
            janelas = {nome: dado for nome, dado in jp.janelas(jp.configura()).items()
                       if dado["casa"] in gg.CASAS_POR_CENARIO[cenario]}
            declaradas = {nome for nome in manifesto["superficies"]
                          if "_janela_" in nome}
            if declaradas != set(janelas):
                raise ValueError("patches de janela inconsistentes: " + pasta)

    if destino:
        # variante de teste: copia o que o caso precisa e liga os STL do cenario
        pasta_v = os.path.join(destino, cenario)
        if geometria and os.path.exists(pasta_v) and os.listdir(pasta_v):
            raise ValueError("destino de malha nao esta vazio: " + pasta_v)
        sys_v = os.path.join(pasta_v, "system")
        tri_v = os.path.join(pasta_v, "constant", "triSurface")
        os.makedirs(sys_v, exist_ok=True)
        os.makedirs(tri_v, exist_ok=True)
        for nome in ("blockMeshDict", "controlDict", "fvSchemes", "fvSolution"):
            shutil.copy(os.path.join(sysdir, nome), sys_v)
        triorig = os.path.join(pasta, "constant", "triSurface")
        for stl in os.listdir(triorig):
            alvo = os.path.join(tri_v, stl)
            if stl.endswith(".stl") and not os.path.lexists(alvo):
                hull = os.path.join(pasta, "constant", "triSurfaceHull", stl)
                origem = hull if janelas and os.path.isfile(hull) else os.path.join(triorig, stl)
                os.symlink(origem, alvo)
        sysdir = sys_v

    escreve_snappy(os.path.join(sysdir, "snappyHexMeshDict"), cenario, casas, pm, dim, arestas)
    explicito = arestas["modo"] == "explicito" and bool(casas)
    if explicito:
        escreve_surfacefeature(os.path.join(sysdir, "surfaceFeatureExtractDict"), casas)
    escreve_toposet(os.path.join(sysdir, "topoSetDict"), ret, pm["cota_do_solo_para_separar_patches_m"]["valor"])
    escreve_createpatch(os.path.join(sysdir, "createPatchDict"), ret)
    escreve_changedict(os.path.join(sysdir, "changeDictionaryDict"))
    etapas_janelas = ""
    if janelas:
        jp.escreve_dicionarios(pasta_v, janelas, "janelasTopoSetDict",
                               "janelasCreatePatchDict")
        script = shlex.quote(os.path.relpath(
            os.path.join(RAIZ, "geometria", "gera_janelas_piloto.py"), pasta_v))
        etapas_janelas = (
            "topoSet -dict system/janelasTopoSetDict > log.topoSetJanelas 2>&1\n"
            "createPatch -dict system/janelasCreatePatchDict -overwrite > log.createPatchJanelas 2>&1\n"
            "python3 {} --verificar --cenario {} --destino . > log.verificaJanelas 2>&1\n"
        ).format(script, cenario)
    allmesh = os.path.join(sysdir, "Allmesh")
    with open(allmesh, "w") as f:
        f.write(texto_allmesh(explicito, etapas_janelas))
    os.chmod(allmesh, os.stat(allmesh).st_mode | stat.S_IXUSR | stat.S_IXGRP)
    print("{}: dicionarios de malha escritos em {} ({} casa(s), {} patches separados do solo, arestas {})".format(
        cenario, os.path.relpath(sysdir, RAIZ), len(casas), len(ret),
        "explicito nivel {}".format(arestas["nivel"]) if explicito else "implicito"))


def main():
    args = sys.argv[1:]
    arestas = dict(le_json("malha", "parametros_malha.json")["arestas"]["valor"])
    destino = None
    geometria = None
    resolucao = 1.0
    alvos = []
    while args:
        a = args.pop(0)
        if a.startswith("--arestas="):
            modo, _, nv = a.split("=", 1)[1].partition(":")
            arestas = {"modo": modo, "nivel": int(nv or arestas["nivel"])}
        elif a.startswith("--destino="):
            destino = os.path.abspath(a.split("=", 1)[1])
        elif a.startswith("--geometria="):
            geometria = os.path.abspath(a.split("=", 1)[1])
        elif a.startswith("--resolucao="):
            resolucao = float(a.split("=", 1)[1])
        else:
            alvos.append(a)
    alvos = alvos or list(gg.CENARIOS)
    if geometria and not destino:
        sys.exit("--geometria requer --destino para preservar os casos existentes")
    if geometria and os.path.realpath(geometria) == os.path.realpath(destino):
        sys.exit("--geometria e --destino devem ser diferentes")
    p = gg.le_parametros()
    pm = le_json("malha", "parametros_malha.json")
    if resolucao not in (1.0, 0.5, 0.25):
        sys.exit("resolucao invalida: use 1, 0.5 ou 0.25 m")
    incremento = {1.0: 0, 0.5: 1, 0.25: 2}[resolucao]
    if incremento:
        pm = copy.deepcopy(pm)
        pm["nivel_superficie_casa"]["valor"] += incremento
        for nivel in pm["caixas_de_refino"]["niveis"]:
            nivel["nivel"] += incremento
    for c in alvos:
        if c not in gg.CENARIOS:
            sys.exit("cenario desconhecido: {} (validos: {})".format(c, ", ".join(gg.CENARIOS)))
    if geometria:
        if len(set(alvos)) != len(alvos):
            sys.exit("cenario repetido")
        for c in alvos:
            pasta_v = os.path.join(destino, c)
            if os.path.exists(pasta_v) and (not os.path.isdir(pasta_v) or os.listdir(pasta_v)):
                sys.exit("destino de malha nao esta vazio: " + pasta_v)
    if destino:
        manifesto = {
            "gerado_por": "malha/gera_malha.py",
            "resolucao_central_m": resolucao,
            "incremento_niveis": incremento,
            "nivel_superficie_casa": pm["nivel_superficie_casa"]["valor"],
            "niveis_caixas": [n["nivel"] for n in pm["caixas_de_refino"]["niveis"]],
        }
        caminho_manifesto = os.path.join(destino, "variante_malha.json")
        if geometria and os.path.exists(caminho_manifesto):
            with open(caminho_manifesto) as f:
                anterior = json.load(f)
            if anterior != manifesto:
                sys.exit("manifesto de malha existente e incompativel: " + caminho_manifesto)
        else:
            os.makedirs(destino, exist_ok=True)
            with open(caminho_manifesto, "w") as f:
                json.dump(manifesto, f, indent=2, sort_keys=True)
                f.write("\n")
    for c in alvos:
        gera(c, p, pm, arestas, destino, geometria)


if __name__ == "__main__":
    main()
