#!/usr/bin/env python3
"""Prepara variante snappyHexMesh a partir das superficies CAD SALOME.

Uso: prepara_snappy_superficies_salome.py [--multi-region-feature-snap]
     [--telhado-c-unificado] STLS_SEMANTICOS DESTINO
"""
from __future__ import print_function
import json
import os
import shutil
import stat
import sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(RAIZ, "malha"))
sys.path.insert(0, os.path.join(RAIZ, "geometria"))
import gera_geometria as gg
import gera_malha as gm


argumentos = sys.argv[1:]
multi_region_feature_snap = False
telhados_unificados = False
if "--multi-region-feature-snap" in argumentos:
    argumentos.remove("--multi-region-feature-snap")
    multi_region_feature_snap = True
if "--telhados-unificados" in argumentos:
    argumentos.remove("--telhados-unificados")
    telhados_unificados = True
if len(argumentos) != 2:
    raise SystemExit("uso: prepara_snappy_superficies_salome.py "
                     "[--multi-region-feature-snap] [--telhados-unificados] "
                     "STLS_SEMANTICOS DESTINO")
stls, destino = (os.path.abspath(x) for x in argumentos)
manifesto = os.path.join(stls, "manifesto_superficies_salome.json")
if not os.path.isfile(manifesto):
    raise RuntimeError("manifesto STL ausente: " + manifesto)
if os.path.exists(destino):
    raise RuntimeError("destino ja existe: " + destino)
with open(manifesto) as arquivo:
    dados = json.load(arquivo)
superficies = [item["patch_openfoam"] for item in dados.get("superficies", [])]
if len(superficies) != len(set(superficies)):
    raise RuntimeError("superficies termicas repetidas no manifesto")
for nome in superficies:
    if not os.path.isfile(os.path.join(stls, nome + ".stl")):
        raise RuntimeError("STL ausente: " + nome)

origem = os.path.join(RAIZ, "familias", "quarteirao", "cenarios", "E4")
os.makedirs(os.path.join(destino, "system"))
os.makedirs(os.path.join(destino, "constant", "triSurface"))
for nome in ("blockMeshDict", "controlDict", "fvSchemes", "fvSolution"):
    shutil.copy2(os.path.join(origem, "system", nome),
                 os.path.join(destino, "system", nome))
superficies_malha = list(superficies)
if telhados_unificados:
    for casa in "ABC":
        lados = ("casa_{}_telhado_leste".format(casa), "casa_{}_telhado_oeste".format(casa),
                 "casa_{}_telhado_cumeeira".format(casa))
        superficies_malha = [nome for nome in superficies_malha if nome not in lados]
        superficies_malha.append("casa_{}_telhado".format(casa))
for nome in superficies_malha:
    if nome not in ("casa_A_telhado", "casa_B_telhado", "casa_C_telhado"):
        shutil.copy2(os.path.join(stls, nome + ".stl"),
                     os.path.join(destino, "constant", "triSurface", nome + ".stl"))
if telhados_unificados:
    for casa in "ABC":
        origem_telhado = os.path.join(stls, "casa_{}_telhado_unificado.stl".format(casa))
        if not os.path.isfile(origem_telhado):
            raise RuntimeError("STL SALOME unificado do telhado {} ausente".format(casa))
        shutil.copy2(origem_telhado, os.path.join(
            destino, "constant", "triSurface", "casa_{}_telhado.stl".format(casa)))

p = gg.le_parametros()
dim = gg.dimensoes(p)
casas_info = gg.le_casas()
casas = [gg.casa_geometria(nome, casas_info[nome], p, dim)
         for nome in gg.CASAS_POR_CENARIO["E4"]]
pm = gm.le_json("malha", "parametros_malha.json")
arestas = dict(pm["arestas"]["valor"])
sistema = os.path.join(destino, "system")
gm.escreve_snappy(os.path.join(sistema, "snappyHexMeshDict"), "E4", casas,
                  pm, dim, arestas, superficies_explicitas=superficies_malha)
if telhados_unificados:
    caminho_snappy = os.path.join(sistema, "snappyHexMeshDict")
    with open(caminho_snappy) as arquivo:
        texto = arquivo.read()
    # A entrada permanece uma so regiao geometrica por telhado. A separacao
    # semantica e feita por normal com topoSet/createPatch.
    with open(caminho_snappy, "w") as arquivo:
        arquivo.write(texto)
if multi_region_feature_snap:
    caminho_snappy = os.path.join(sistema, "snappyHexMeshDict")
    with open(caminho_snappy) as arquivo:
        texto = arquivo.read()
    anterior = "    multiRegionFeatureSnap false;"
    if anterior not in texto:
        raise RuntimeError("multiRegionFeatureSnap nao encontrado no dicionario")
    with open(caminho_snappy, "w") as arquivo:
        arquivo.write(texto.replace(anterior,
                                    "    multiRegionFeatureSnap true;"))
ret = gm.retangulos_do_solo("E4", p, dim, casas)
gm.escreve_toposet(os.path.join(sistema, "topoSetDict"), ret,
                   pm["cota_do_solo_para_separar_patches_m"]["valor"])
gm.escreve_createpatch(os.path.join(sistema, "createPatchDict"), ret)
if telhados_unificados:
    topo = os.path.join(sistema, "topoSetDict")
    with open(topo) as arquivo:
        texto = arquivo.read()
    acoes = ""
    patches_c = ""
    for casa in "ABC":
        acoes += ("    { name casa_%s_telhado_leste; type faceSet; action new; source patchToFace; patch casa_%s_telhado; }\n"
                  "    { name casa_%s_telhado_leste; type faceSet; action subset; source normalToFace; normal (-0.2873478856 0 -0.9578262852); cos 0.02; }\n"
                  "    { name casa_%s_telhado_oeste; type faceSet; action new; source patchToFace; patch casa_%s_telhado; }\n"
                  "    { name casa_%s_telhado_oeste; type faceSet; action subset; source normalToFace; normal (0.2873478856 0 -0.9578262852); cos 0.02; }\n"
                  "    { name casa_%s_telhado_cumeeira; type faceSet; action new; source patchToFace; patch casa_%s_telhado; }\n"
                  "    { name casa_%s_telhado_cumeeira; type faceSet; action subset; source normalToFace; normal (0 0 -1); cos 0.02; }\n") % ((casa,) * 9)
        patches_c += ("    { name casa_%s_telhado_leste; patchInfo { type wall; } constructFrom set; set casa_%s_telhado_leste; }\n"
                      "    { name casa_%s_telhado_oeste; patchInfo { type wall; } constructFrom set; set casa_%s_telhado_oeste; }\n"
                      "    { name casa_%s_telhado_cumeeira; patchInfo { type wall; } constructFrom set; set casa_%s_telhado_cumeeira; }\n") % ((casa,) * 6)
    with open(topo, "w") as arquivo:
        arquivo.write(texto.replace(");\n", acoes + ");\n"))
    cria = os.path.join(sistema, "createPatchDict")
    with open(cria) as arquivo:
        texto = arquivo.read()
    with open(cria, "w") as arquivo:
        arquivo.write(texto.replace(");\n", patches_c + ");\n"))
gm.escreve_changedict(os.path.join(sistema, "changeDictionaryDict"))
allmesh = os.path.join(sistema, "Allmesh")
with open(allmesh, "w") as arquivo:
    arquivo.write(gm.texto_allmesh(False))
os.chmod(allmesh, os.stat(allmesh).st_mode | stat.S_IXUSR | stat.S_IXGRP)
with open(os.path.join(destino, "ORIGEM.md"), "w") as arquivo:
    arquivo.write("# Origem\n\n")
    arquivo.write("- Superficies: `{}`.\n".format(os.path.relpath(stls, destino)))
    arquivo.write("- Malha de fundo e dicionarios-base: `familias/quarteirao/cenarios/E4/`.\n")
    arquivo.write("- `multiRegionFeatureSnap`: `{}`.\n".format(
        "true" if multi_region_feature_snap else "false"))
    arquivo.write("- Telhados A/B/C em STL unico e conectado, com redivisao semantica por normal: `{}`.\n".format(
        "true" if telhados_unificados else "false"))
    arquivo.write("- Este caso e novo; D93 nao foi copiado ou alterado.\n")
print("Variante snappy SALOME preparada: {} ({} superficies semanticas, {} de malha)".format(
    destino, len(superficies), len(superficies_malha)))
