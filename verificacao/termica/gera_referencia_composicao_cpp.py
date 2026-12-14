#!/usr/bin/env python3
"""Referencia do glue C++ para uma composicao D101 que nao e o E4.

Parte da composicao sintetica de ``geometria/testa_composicao_generica.py``
(tres edificios, porao, sotao, corredor, duplex; 11 zonas), monta o contrato
termico por zona com ``termica/gera_contrato_d101.py`` e uma malha CFD
sintetica (faixas de quadrilateros), e roda o oraculo Python em cadeia de
passos, como ``gera_referencia_glue_cpp.py`` faz com o D93. Aqui nada vem do
workspace: o teste C++ (``teste_glue``) roda tambem este arquivo, e prova que a
chave (patch, fatia) funciona sem andar nem quadrante.

Formato: o de ``referencia_glue.txt``, com registros ``fatia <n>`` apos cada
``zona`` e quantidade livre de pesos por ``face``.

Tambem grava ``contrato_composicao.txt``, o contrato no texto do functionObject.

Uso: python3 gera_referencia_composicao_cpp.py
"""
import copy
import json
import os
import random
import sys
import tempfile
import shutil

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../.."))
for sub in ("termica", "geometria", "verificacao/termica",
            "microclimaQuarteiraoCpp/execucao"):
    sys.path.insert(0, os.path.join(RAIZ, sub))
import external_coupled_quadrantes as glue
import gera_contrato_cpp
import gera_contrato_d101
import gera_referencia_glue_cpp as base
import gera_referencia_zonas_cpp as zonas
import modelo_zona
import testa_composicao_generica as composicao
import valida_arquitetura_e4 as arq

SAIDA = os.path.join(RAIZ, "microclimaQuarteiraoCpp", "testes", "dados",
                     "referencia_glue_composicao.txt")
CONTRATO = os.path.join(RAIZ, "microclimaQuarteiraoCpp", "testes", "dados",
                        "contrato_composicao.txt")
LADO_X, LADO_Y = 2.0, 3.0
DELTAS = (1.0, 30.0, 300.0)

# (zona, tipo, orientacao, patch, n_faces, peso). Um patch citado por mais de
# uma zona e dividido entre elas (pesos somam 1); sem patch nao ha CFD.
ENVOLTORIA = (
    ("zona:predio-17/porao/unico", "parede", "sul", "predio-17_porao_sul", 5, 1.0),
    ("zona:predio-17/porao/unico", "piso", "solo", None, 0, 1.0),
    ("zona:predio-17/terreo/sala-1", "parede", "sul", "predio-17_terreo_sul", 6, 0.5),
    ("zona:predio-17/terreo/sala-2", "parede", "sul", "predio-17_terreo_sul", 6, 0.5),
    ("zona:predio-17/terreo/corredor-1", "parede", "norte", "predio-17_terreo_norte", 4, 1.0),
    ("zona:predio-17/terreo/corredor-1", "janela", "norte", "predio-17_janela_norte", 3, 1.0),
    ("zona:predio-17/andar-1/sala-1", "parede", "oeste", "predio-17_andar1_oeste", 4, 1.0),
    ("zona:predio-17/andar-1/sala-2", "parede", "leste", "predio-17_andar1_leste", 4, 1.0),
    ("zona:predio-17/andar-1/corredor-1", "parede", "norte", "predio-17_andar1_norte", 3, 1.0),
    ("zona:predio-17/sotao/unico", "telhado", "telhado_oeste", "predio-17_telhado", 8, 1.0),
    ("zona:casa-b/terreo/unico", "parede", "sul", "casa-b_parede", 5, 1.0),
    ("zona:casa-b/terreo/unico", "piso", "solo", None, 0, 1.0),
    ("zona:casa-b/sotao/unico", "telhado", "telhado_leste", "casa-b_telhado", 4, 1.0),
    ("zona:casa-c/terreo/unico", "parede", "oeste", "casa-c_parede", 6, 1.0),
    ("zona:casa-c/terreo/unico", "telhado", "telhado_leste", "casa-c_telhado", 6, 1.0),
)


def monta_contrato():
    dados = composicao.composicao()
    entidades = arq.valida(dados, composicao.PARAMETROS)
    rede = arq.rede_da_arquitetura(dados, entidades)
    area_do_patch = {}
    for _, _, _, patch, n, _ in ENVOLTORIA:
        if patch:
            area_do_patch[patch] = n * LADO_X * LADO_Y
    envoltoria = []
    for zona, tipo, orientacao, patch, n, peso in ENVOLTORIA:
        item = {"zona": zona, "tipo": tipo, "orientacao": orientacao,
                "area_m2": area_do_patch[patch] if patch else 20.0, "peso": peso}
        if patch:
            item["patch"] = patch
        envoltoria.append(item)
    return gera_contrato_d101.gera(rede, envoltoria), area_do_patch


def escreve_malha(diretorio, area_do_patch):
    """patchPoints/patchFaces de faixas de quadrilateros (2 x 3 m cada)."""
    pontos, faces = [], []
    for k, patch in enumerate(sorted(area_do_patch)):
        n = int(round(area_do_patch[patch] / (LADO_X * LADO_Y)))
        pts, fcs = [], []
        for i in range(n):
            x0 = i * LADO_X
            base_i = len(pts)
            pts += [(x0, 10.0 * k, 0.0), (x0 + LADO_X, 10.0 * k, 0.0),
                    (x0 + LADO_X, 10.0 * k, LADO_Y), (x0, 10.0 * k, LADO_Y)]
            fcs.append(tuple(range(base_i, base_i + 4)))
        for lista, destino, formato in ((pts, pontos, True), (fcs, faces, False)):
            destino.append("// Group: sintetico")
            destino.append("// Patch: region0 " + patch)
            destino.append(str(len(lista)))
            destino.append("(")
            for item in lista:
                destino.append("(%s)" % " ".join(repr(v) for v in item) if formato
                               else "4(%s)" % " ".join(str(v) for v in item))
            destino.append(")")
    for nome, linhas in (("patchPoints", pontos), ("patchFaces", faces)):
        with open(os.path.join(diretorio, nome), "w") as arquivo:
            arquivo.write("\n".join(linhas) + "\n")


def main():
    contrato, area_do_patch = monta_contrato()
    tmp = tempfile.mkdtemp()
    try:
        escreve_malha(tmp, area_do_patch)
        faces = glue.le_geometria(os.path.join(tmp, "patchFaces"), False)
        blocos = [(p, len(v)) for p, v in faces.items()]
        pesos, areas = glue.prepara_pesos(
            tmp, blocos, contrato["pesos_declarados"])
    finally:
        shutil.rmtree(tmp)

    rng = random.Random(20261214)
    out = base.emite_cabecalho(contrato, blocos, pesos, areas, len(DELTAS))
    estado = glue.inicializa(contrato)
    anteriores, dados0, iteracoes = None, None, []
    for delta in DELTAS:
        dados = base.sorteia(rng, blocos, areas, anteriores)
        dados0 = dados0 or dados
        res, aplicadas = base.roda(
            blocos, pesos, areas, contrato, estado, delta, dados)
        out.extend(base.emite_passo(blocos, delta, dados, res, aplicadas))
        iteracoes.append(max(c["iteracoes_newton"] for c in res["casas"]))
        estado = modelo_zona.extrai_estado_temico(res)
        anteriores, k = {}, 0
        for patch, n in blocos:
            anteriores[patch] = aplicadas[k:k + n]
            k += n
    out.extend(base.emite_mutacoes(blocos, pesos, areas, contrato, dados0, DELTAS[0]))
    out.append("fim")
    # o mesmo contrato, no texto que o functionObject le (sem "corte": nenhuma
    # casa e do E4, todos os patches tem peso declarado)
    with open(CONTRATO, "w") as arquivo:
        arquivo.write("\n".join(gera_contrato_cpp.linhas_contrato(contrato)) + "\n")
    with open(SAIDA, "w") as arquivo:
        arquivo.write("\n".join(out) + "\n")
    print("%d casas, %d zonas, %d patches, %d faces, %d passos, newton max %s, "
          "%d linhas em %s" % (
              len(contrato["casas"]),
              sum(len(c["zonas"]) for c in contrato["casas"]), len(blocos),
              sum(n for _, n in blocos), len(DELTAS), iteracoes, len(out), SAIDA))


if __name__ == "__main__":
    main()
