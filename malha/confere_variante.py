#!/usr/bin/env python3
"""Resume uma variante de malha sem alterar os malha.json oficiais.

Uso: python3 malha/confere_variante.py <diretorio-variante> E0a E4
Grava conferencia_malha.json em cada caso e um resumo no diretorio variante.
"""
import hashlib
import json
import os
import re
import sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(RAIZ, "malha"))
import confere_malha as cm  # noqa: E402
sys.path.insert(0, os.path.join(RAIZ, "geometria"))
import gera_geometria as gg  # noqa: E402


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for bloco in iter(lambda: f.read(1024 * 1024), b""):
            h.update(bloco)
    return h.hexdigest()


def metricas_checkmesh(path):
    txt = open(path).read()
    padroes = {
        "aspect_ratio_max": r"Max aspect ratio = ([0-9.eE+-]+)",
        "nao_ortogonalidade_max_graus": r"Mesh non-orthogonality Max: ([0-9.eE+-]+)",
        "nao_ortogonalidade_media_graus": r"Mesh non-orthogonality Max: [0-9.eE+-]+ average: ([0-9.eE+-]+)",
        "skewness_max": r"Max skewness = ([0-9.eE+-]+)",
        "celulas_concavas_checkmesh": r"Concave cells .* number of cells: (\d+)",
    }
    saida = {}
    for nome, expr in padroes.items():
        m = re.search(expr, txt)
        saida[nome] = float(m.group(1)) if m and nome != "celulas_concavas_checkmesh" else (int(m.group(1)) if m else None)
    saida["mesh_ok_literal"] = "Mesh OK." in txt
    saida["failed_checks"] = int(re.search(r"Failed (\d+) mesh checks", txt).group(1)) if "Failed " in txt else 0
    return saida


def confere(base, cenario, fora_e0a, caixa):
    caso = os.path.join(base, cenario)
    pm = os.path.join(caso, "constant", "polyMesh")
    pts = cm.le_pontos(pm)
    faces = cm.le_todas_as_faces(pm)
    geo = json.load(open(os.path.join(RAIZ, "familias", "quarteirao", "cenarios", cenario, "geometria.json")))
    patches = {}
    volume3 = 0.0
    for nome, inicio, nfaces in cm.le_boundary(pm):
        area = 0.0
        for face in faces[inicio:inicio + nfaces]:
            a, momento = cm.area_e_momento(pts, face)
            area += a
            volume3 += momento
        ref = geo["superficies"].get(nome, {}).get("area_m2")
        item = {"faces": nfaces, "area_m2": round(area, 4), "stl_m2": ref}
        if ref:
            item["variacao_pct"] = round(100.0 * (area - ref) / ref, 4)
        patches[nome] = item
    fora = cm.fora_da_caixa(pts, caixa)
    arquivos_md5 = {}
    for nome in ("blockMeshDict", "snappyHexMeshDict", "topoSetDict", "createPatchDict", "changeDictionaryDict"):
        path = os.path.join(caso, "system", nome)
        arquivos_md5[nome] = md5(path)
    saida = {
        "cenario": cenario,
        "celulas": cm.le_ncells(pm),
        "pontos": len(pts),
        "volume_m3": round(volume3 / 3.0, 3),
        "patches": patches,
        "pontos_fora_caixa_central": len(fora),
        "pontos_fora_caixa_central_diferentes_E0a": None if fora_e0a is None else len(fora ^ fora_e0a),
        "md5_dicionarios_malha": arquivos_md5,
        "checkMesh": metricas_checkmesh(os.path.join(caso, "log.checkMesh")),
    }
    with open(os.path.join(caso, "conferencia_malha.json"), "w") as f:
        json.dump(saida, f, indent=2, sort_keys=True)
        f.write("\n")
    return saida, fora


def main():
    if len(sys.argv) < 3:
        sys.exit("uso: confere_variante.py <diretorio-variante> E0a [E4 ...]")
    base = os.path.abspath(sys.argv[1])
    alvos = sys.argv[2:]
    manifesto = json.load(open(os.path.join(base, "variante_malha.json")))
    parametros = cm.gm.le_json("malha", "parametros_malha.json")
    incremento = manifesto["incremento_niveis"]
    for n in parametros["caixas_de_refino"]["niveis"]:
        n["nivel"] += incremento
    dim = gg.dimensoes(gg.le_parametros())
    maior = max(n["nivel"] for n in parametros["caixas_de_refino"]["niveis"])
    caixa = [c for c in cm.gm.caixas_de_refino(parametros, dim) if c["nivel"] == maior][0]
    _, fora_e0a = confere(base, "E0a", None, caixa)
    resultados = []
    for cenario in alvos:
        r, _ = confere(base, cenario, fora_e0a, caixa)
        resultados.append(r)
        print("{}: {} celulas; checkMesh falhas={}; pontos externos diferentes E0a={}".format(
            cenario, r["celulas"], r["checkMesh"]["failed_checks"],
            r["pontos_fora_caixa_central_diferentes_E0a"]))
    with open(os.path.join(base, "conferencia_malhas.json"), "w") as f:
        json.dump({"manifesto": manifesto, "casos": resultados}, f, indent=2, sort_keys=True)
        f.write("\n")


if __name__ == "__main__":
    main()
