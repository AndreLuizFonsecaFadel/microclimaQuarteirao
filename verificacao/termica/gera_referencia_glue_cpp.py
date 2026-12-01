#!/usr/bin/env python3
"""Gera a referencia do glue CFD <-> zonas que o teste C++ compara com o Python.

Roda o oraculo (termica/external_coupled_quadrantes.py: processa) sobre os 4
casas e as 1092 faces reais da rodada D93, em cadeia de passos: cada passo le
T.out/qr.out/qprimaryRad_0.out sinteticos (escritos num diretorio temporario,
como o externalCoupled faria), grava T.in e o JSON da troca, e o estado de um
passo alimenta o seguinte. A T do CFD de cada passo parte da T aplicada no
anterior mais um ruido, como numa rodada acoplada.

Tambem grava as mutacoes de entrada (nome) que o Python recusa; o teste C++
aplica a mesma mutacao pelo nome e exige que o C++ recuse tambem. O gerador
aborta se o Python NAO recusar uma delas.

Formato (valores com %.17g, os dados de face com %.9g; "-" = ausente):
  glue <temperatura_ceu_K> <n_passos>
  casa/zona/comp/cfd/lig ...        contrato (formato de gera_referencia_zonas_cpp)
  patch <nome> <n_faces>            na ordem dos blocos do CFD
  face <area_geom> <p0> <p1> <p2> <p3>      (n_faces linhas por patch)
  passo <delta_t_s>
  dado <area> <T> <qdot> <qr> <qprimario>   (uma por face, na ordem acima)
  rcasa <nome>
  rzona/rsup/rlig ...               resultado de cada casa
  taplic <T_aplicada_K>             (uma por face, na ordem acima)
  fimpasso
  mutacao <nome>
  fim
Precisa de workspace/D93_quadrantes_24h_preparado/comms/casasCoupled
(patchPoints, patchFaces) e do caso_quadrantes.json, que nao sao versionados.
Uso: python3 gera_referencia_glue_cpp.py
"""
import copy
import json
import math
import os
import random
import shutil
import sys
import tempfile

RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), "../.."))
sys.path.insert(0, os.path.join(RAIZ, "termica"))
sys.path.insert(0, os.path.join(RAIZ, "geometria"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import external_coupled_quadrantes as glue
import gera_referencia_zonas_cpp as zonas
import modelo_zona

SAIDA = os.path.join(RAIZ, "microclimaQuarteiraoCpp", "testes", "dados",
                     "referencia_glue.txt")
COMMS = os.path.join(RAIZ, "workspace", "D93_quadrantes_24h_preparado",
                     "comms", "casasCoupled")
DELTAS = (1.0, 30.0, 300.0)
ERROS = (ValueError, KeyError, IndexError, ZeroDivisionError)


def g9(v):
    """Dado de face: arredondado para 9 algarismos, igual no Python e no C++."""
    return float("%.9g" % v)


def escreve_cfd(diretorio, blocos, dados):
    """T.out (area T qdot 0), qr.out (qr 0) e qprimaryRad_0.out (prim 0)."""
    arqs = {"T.out": [], "qr.out": [], "qprimaryRad_0.out": []}
    for patch, _ in blocos:
        for area, t, qdot, qr, prim in dados[patch]:
            arqs["T.out"].append("%s %s %s 0" % (
                repr(area), repr(t), repr(qdot)))
            arqs["qr.out"].append("%s 0" % repr(qr))
            arqs["qprimaryRad_0.out"].append("%s 0" % repr(prim))
    for nome, linhas in arqs.items():
        with open(os.path.join(diretorio, nome), "w") as arq:
            arq.write("\n".join(linhas) + "\n")


def roda(blocos, pesos, areas, contrato, estado, delta, dados):
    """Uma troca pelo processa do Python; devolve (resultado, T aplicadas)."""
    tmp = tempfile.mkdtemp()
    try:
        escreve_cfd(tmp, blocos, dados)
        res = glue.processa(tmp, blocos, pesos, areas, copy.deepcopy(contrato),
                            copy.deepcopy(estado), delta, 0.0, 0,
                            os.path.join(tmp, "res"))
        aplicadas = [float(l.split()[0]) for l in
                     open(os.path.join(tmp, "T.in")).read().splitlines()
                     if not l.startswith("#")]
        return res, aplicadas
    finally:
        shutil.rmtree(tmp)


def sorteia(rng, blocos, areas, anteriores):
    """Dados sinteticos do CFD; solar = qr - 2*prim fica sempre >= 0."""
    dados = {}
    for patch, n in blocos:
        linhas = []
        for i in range(n):
            t = (anteriores[patch][i] + rng.uniform(-0.3, 0.3)
                 if anteriores else rng.uniform(288.0, 306.0))
            linhas.append((g9(areas[patch][i]), g9(t),
                           g9(rng.uniform(-80.0, 80.0)),
                           g9(rng.uniform(0.0, 200.0)),
                           g9(rng.uniform(-250.0, 0.0))))
        dados[patch] = linhas
    return dados


def componentes_cfd(contrato):
    """(casa, zona, componente) com patch_cfd, na ordem do contrato."""
    for casa in contrato["casas"]:
        for zona in casa["zonas"]:
            for c in zona["componentes"]:
                if "patch_cfd" in c:
                    yield casa, zona, c


def aplica_mutacao(nome, contrato, estado, dados):
    """Mesmas mutacoes que o teste C++ reproduz pelo nome (ver teste_glue.cpp)."""
    casa, zona, c = next(componentes_cfd(contrato))
    patch = c["patch_cfd"]
    if nome == "dado_nao_finito":
        a, t, q, qr, p = dados[patch][0]
        dados[patch][0] = (a, t, float("nan"), qr, p)
    elif nome == "area_da_face_inconsistente":
        a, t, q, qr, p = dados[patch][0]
        dados[patch][0] = (g9(a * 1.01), t, q, qr, p)
    elif nome == "area_do_componente_inconsistente":
        c["area_m2"] *= 1.01
    elif nome == "solar_negativo":
        dados[patch] = [(a, t, q, -100.0, 0.0) for a, t, q, _, _ in dados[patch]]
    elif nome == "absortancia_nula":
        c["absortancia_solar_externa"] = 0.0
    elif nome == "componente_duplicado":
        for _, z, _ in componentes_cfd(contrato):
            cfd = [k for k in z["componentes"] if "patch_cfd" in k]
            if len(cfd) >= 2:
                cfd[1]["patch_cfd"] = cfd[0]["patch_cfd"]
                break
    elif nome == "face_sem_componente":
        del c["patch_cfd"]
    elif nome == "patch_inexistente":
        c["patch_cfd"] = "patch_que_nao_existe"
    elif nome == "estado_sem_casa":
        del estado["casas"][contrato["casas"][-1]["nome"]]
    else:
        raise SystemExit("mutacao desconhecida: " + nome)


MUTACOES = ("dado_nao_finito", "area_da_face_inconsistente",
            "area_do_componente_inconsistente", "solar_negativo",
            "absortancia_nula", "componente_duplicado", "face_sem_componente",
            "patch_inexistente", "estado_sem_casa")


def emite_cabecalho(contrato, blocos, pesos, areas, n_passos):
    out = ["glue %s %d" % (zonas.f(contrato["temperatura_ceu_K"]), n_passos)]
    for casa in contrato["casas"]:
        out.extend(zonas.linhas_casa(casa, com_cfd=True))
    for patch, n in blocos:
        out.append("patch %s %d" % (patch, n))
        for i in range(n):
            out.append("face %s %s" % (zonas.f(areas[patch][i]),
                                       " ".join(zonas.f(w) for w in pesos[patch][i])))
    return out


def emite_passo(blocos, delta, dados, res, aplicadas, formato_dado="%.9g"):
    out = ["passo %s" % zonas.f(delta)]
    for patch, _ in blocos:
        for linha in dados[patch]:
            out.append("dado %s" % " ".join(formato_dado % v for v in linha))
    for casa in res["casas"]:
        out.append("rcasa %s" % casa["nome"])
        for z in casa["zonas"]:
            out.append("rzona %s %s" % (
                z["nome"], zonas.f(z["temperatura_ar_interno_K"])))
            for s in z["superficies"]:
                out.append("rsup %s %s %s" % (
                    s["nome"], zonas.f(s.get("temperatura_face_externa_K")),
                    zonas.f(s["temperatura_face_interna_K"])))
        for x in casa["acoplamentos_interzonais"]:
            out.append("rlig %s %s %s %s" % (
                x["nome"], x["zona_a"], x["zona_b"],
                zonas.f(x["potencia_a_para_b_W"])))
    out.extend("taplic %.12g" % v for v in aplicadas)
    out.append("fimpasso")
    return out


def emite_mutacoes(blocos, pesos, areas, contrato, dados0, delta0, verbose=True):
    """O Python tem de recusar todas, sobre os dados e o estado do 1o passo
    (os mesmos que o teste C++ usa)."""
    out = []
    estado0 = glue.inicializa(contrato)
    for nome in MUTACOES:
        c2, e2 = copy.deepcopy(contrato), copy.deepcopy(estado0)
        d2 = {p: list(v) for p, v in dados0.items()}
        aplica_mutacao(nome, c2, e2, d2)
        try:
            roda(blocos, pesos, areas, c2, e2, delta0, d2)
        except ERROS as erro:
            if verbose:
                print("  %-34s -> %s" % (nome, str(erro)[:70]))
            out.append("mutacao " + nome)
        else:
            raise SystemExit("o Python aceitou a mutacao " + nome)
    return out


def main():
    contrato = json.load(open(os.path.join(
        RAIZ, "workspace", "D93_quadrantes_24h_preparado",
        "caso_quadrantes.json")))
    faces = glue.le_geometria(os.path.join(COMMS, "patchFaces"), False)
    blocos = [(p, len(v)) for p, v in faces.items()]
    pesos, areas = glue.prepara_pesos(COMMS, blocos)
    rng = random.Random(20261202)

    out = emite_cabecalho(contrato, blocos, pesos, areas, len(DELTAS))
    estado = glue.inicializa(contrato)
    anteriores = None
    iteracoes = []
    dados0 = None
    for delta in DELTAS:
        dados = sorteia(rng, blocos, areas, anteriores)
        if dados0 is None:
            dados0 = dados
        res, aplicadas = roda(blocos, pesos, areas, contrato, estado, delta, dados)
        out.extend(emite_passo(blocos, delta, dados, res, aplicadas))
        iteracoes.append(max(c["iteracoes_newton"] for c in res["casas"]))
        estado = modelo_zona.extrai_estado_temico(res)
        anteriores, k = {}, 0
        for patch, n in blocos:
            anteriores[patch] = aplicadas[k:k + n]
            k += n

    out.extend(emite_mutacoes(blocos, pesos, areas, contrato, dados0, DELTAS[0]))
    out.append("fim")

    with open(SAIDA, "w") as arq:
        arq.write("\n".join(out) + "\n")
    print("%d faces, %d passos, %d mutacoes, %d linhas, newton max %s em %s" % (
        sum(n for _, n in blocos), len(DELTAS), len(MUTACOES), len(out),
        iteracoes, SAIDA))


if __name__ == "__main__":
    main()
