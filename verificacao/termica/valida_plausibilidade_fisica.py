#!/usr/bin/env python3
"""Plausibilidade fisica de uma rodada termica acoplada (nao e validacao: nao
ha medicao no projeto).

Le ``termica_trocas/troca_*.json`` e confere criterios de conhecimento geral,
cada um com o numero medido. Resultado por criterio: ``ok``, ``aviso`` (fora
do esperado, a investigar) ou ``falha`` (violacao fisica ou numerica).

Criterios (todas as faixas sao hipoteses de literatura, nao calibracao):
  finito          nenhuma temperatura NaN/Inf; ar em [253, 345] K         (falha)
  faixa_superficie nenhuma face acima de 358 K (85 C: teto citado para
                  cobertura escura ao sol, sem hipotese de ganho extra)    (aviso)
  residuo         residuo de balanco de cada passo <= 1e-3 W/m2           (falha)
  condicao_inicial ar das zonas em t=0 perto de 20 C                      (aviso)
  amplitude       oscilacao diaria da superficie externa (telhado) >= 5 K (aviso)
  sotao_vs_topo   pico do sotao > pico do pavimento de topo da mesma casa  (aviso)
  defasagem       pico do ar interno do topo nao precede o da superficie
                  externa do telhado                                       (aviso)
  solo_asfalto    pico de superficie: asfalto > concreto > grama (literatura:
                  asfalto escuro > concreto > grama com evapotranspiracao)  (aviso)
  limites_do_ar   ar de cada zona dentro de [min, max] das suas faces
                  internas, com folga 0.5 K (ventilacao traz ar externo)    (aviso)

``--referencia`` compara os picos por ID D101 contra outra rodada na mesma
grade de tempo fisico (diferenca em K e em %, sobre a escala Celsius).

Uso: valida_plausibilidade_fisica.py <rodada> [--referencia <rodada>] [--saida json]
"""
import argparse
import glob
import json
import math
import os
import sys

import numpy as np

K0 = 273.15
LIMITES_K = (253.0, 345.0)
TETO_SUPERFICIE_K = 358.0
RESIDUO_MAX = 1e-3
FOLGA_AR_K = 0.5
PONTOS = ("sudoeste", "noroeste", "sudeste", "nordeste")


def id_zona(casa, nome):
    if casa == "solo" or nome.startswith("zona__"):
        return nome.replace("zona__", "zona:", 1).replace("__", "/")
    if nome == "sotao":
        return "zona:{}/sotao/unico".format(casa.lower())
    andar, q = nome.rsplit("_q", 1)
    return "zona:{}/{}/{}".format(casa.lower(), andar, PONTOS[int(q)])


def le_rodada(rodada):
    arquivos = sorted(glob.glob(os.path.join(rodada, "termica_trocas", "troca_*.json")))
    if not arquivos:
        raise SystemExit("sem termica_trocas em " + rodada)
    tempo = []
    ar = {}
    externas = {}
    internas = {}
    residuos = []
    for arquivo in arquivos:
        with open(arquivo) as f:
            dados = json.load(f)
        tempo.append(dados["tempo_transiente_s"])
        for casa in dados["casas"]:
            residuos.append(casa.get("residuo_maximo_final_W_m2", 0.0))
            for zona in casa["zonas"]:
                chave = id_zona(casa["nome"], zona["nome"])
                ar.setdefault(chave, []).append(zona["temperatura_ar_interno_K"])
                faces_ext, faces_int = [], []
                for sup in zona["superficies"]:
                    if "temperatura_face_externa_K" in sup:
                        faces_ext.append((sup["nome"], sup["temperatura_face_externa_K"]))
                    if "temperatura_face_interna_K" in sup:
                        faces_int.append(sup["temperatura_face_interna_K"])
                externas.setdefault(chave, []).append(faces_ext)
                internas.setdefault(chave, []).append(faces_int)
    ordem = np.argsort(tempo)
    tempo = np.asarray(tempo)[ordem]
    return {"t": tempo, "ar": {k: np.asarray(v)[ordem] for k, v in ar.items()},
            "ext": {k: [v[i] for i in ordem] for k, v in externas.items()},
            "int": {k: [v[i] for i in ordem] for k, v in internas.items()},
            "residuos": np.asarray(residuos)}


def serie_externa(rodada, zona, filtro):
    """Maior temperatura externa entre as faces cujo nome passa em ``filtro``."""
    valores = []
    for faces in rodada["ext"][zona]:
        vs = [v for n, v in faces if filtro(n)]
        valores.append(max(vs) if vs else float("nan"))
    return np.asarray(valores)


def criterio(nome, resultado, medida, detalhe):
    return {"criterio": nome, "resultado": resultado, "medida": medida, "detalhe": detalhe}


def confere(rodada):
    r = rodada
    saidas = []
    ar = np.concatenate([np.ravel(v) for v in r["ar"].values()])
    faces = np.asarray([t for lista in r["ext"].values() for fs in lista for _, t in fs]
                       + [t for lista in r["int"].values() for fs in lista for t in fs])
    ok_finito = bool(np.all(np.isfinite(ar)) and np.all(np.isfinite(faces)))
    ok_ar = ok_finito and ar.min() >= LIMITES_K[0] and ar.max() <= LIMITES_K[1]
    saidas.append(criterio("finito", "ok" if ok_ar else "falha",
                           {"ar_min_K": float(np.nanmin(ar)), "ar_max_K": float(np.nanmax(ar))},
                           "ar em {}".format(list(LIMITES_K))))
    onde = max(((t, z, n) for z, lista in r["ext"].items() for fs in lista for n, t in fs))
    saidas.append(criterio(
        "faixa_superficie", "ok" if onde[0] <= TETO_SUPERFICIE_K else "aviso",
        {"max_C": onde[0] - K0, "onde": "{} {}".format(onde[1], onde[2])},
        "teto {:.0f} C".format(TETO_SUPERFICIE_K - K0)))
    pior = float(np.max(r["residuos"]))
    saidas.append(criterio("residuo", "ok" if pior <= RESIDUO_MAX else "falha",
                           {"max_W_m2": pior}, "limite {:g}".format(RESIDUO_MAX)))

    inicio = [float(r["ar"][z][0]) - K0 for z in r["ar"] if not z.startswith("zona:solo/")]
    desvio = max(abs(v - 20.0) for v in inicio)
    saidas.append(criterio("condicao_inicial", "ok" if desvio < 1.0 else "aviso",
                           {"desvio_max_C": desvio}, "ar em t=0 esperado perto de 20 C"))

    casas = sorted({z.split("/")[0] for z in r["ar"] if not z.startswith("zona:solo/")})
    for casa in casas:
        zonas = [z for z in r["ar"] if z.startswith(casa + "/")]
        sotao = casa + "/sotao/unico"
        andares = [z for z in zonas if z != sotao]
        topo = max((z for z in andares), key=lambda z: float(np.max(r["ar"][z])))
        if sotao in r["ar"]:
            telhado = serie_externa(r, sotao, lambda n: n.startswith("telhado"))
            pico_sotao = float(np.max(r["ar"][sotao]))
            pico_topo = float(np.max(r["ar"][topo]))
            saidas.append(criterio(
                "sotao_vs_topo[{}]".format(casa), "ok" if pico_sotao > pico_topo else "aviso",
                {"sotao_C": pico_sotao - K0, "topo_C": pico_topo - K0}, topo))
            if np.isfinite(telhado).any():
                amp = float(np.nanmax(telhado) - np.nanmin(telhado))
                saidas.append(criterio(
                    "amplitude[{}]".format(casa), "ok" if amp >= 5.0 else "aviso",
                    {"telhado_K": amp}, "oscilacao da superficie externa do telhado"))
                t_telhado = float(r["t"][int(np.nanargmax(telhado))])
                t_topo = float(r["t"][int(np.argmax(r["ar"][topo]))])
                saidas.append(criterio(
                    "defasagem[{}]".format(casa), "ok" if t_topo >= t_telhado else "aviso",
                    {"pico_telhado_s": t_telhado, "pico_ar_topo_s": t_topo}, topo))

    solo = {}
    for zona in r["ext"]:
        if zona.startswith("zona:solo/"):
            solo[zona.split("/")[1]] = float(np.nanmax(serie_externa(r, zona, lambda n: True)))
    if {"rua-asfalto", "calcada", "terreno-grama"} <= set(solo):
        ordenado = solo["rua-asfalto"] > solo["calcada"] > solo["terreno-grama"]
        saidas.append(criterio(
            "solo_asfalto", "ok" if ordenado else "aviso",
            {k + "_C": v - K0 for k, v in sorted(solo.items())},
            "esperado asfalto > concreto > grama"))

    fora = 0
    total = 0
    for zona, ar in r["ar"].items():
        if zona.startswith("zona:solo/"):
            continue
        for i, faces in enumerate(r["int"][zona]):
            if not faces:
                continue
            total += 1
            if ar[i] > max(faces) + FOLGA_AR_K or ar[i] < min(faces) - FOLGA_AR_K:
                fora += 1
    saidas.append(criterio("limites_do_ar", "ok" if fora == 0 else "aviso",
                           {"instantes_fora": fora, "amostras": total},
                           "ar fora de [min, max] das faces internas +- {} K".format(FOLGA_AR_K)))
    return saidas


def compara(atual, referencia):
    """Picos por ID D101 na grade de tempo fisico comum (so ate o menor fim)."""
    fim = min(atual["t"][-1], referencia["t"][-1])
    grade = np.arange(0.0, fim + 1e-9, 288.0)
    linhas = {}
    for zona in sorted(set(atual["ar"]) & set(referencia["ar"])):
        a = np.interp(grade, atual["t"], atual["ar"][zona]) - K0
        b = np.interp(grade, referencia["t"], referencia["ar"][zona]) - K0
        linhas[zona] = {"pico_C": float(a.max()), "pico_ref_C": float(b.max()),
                        "dif_K": float(a.max() - b.max()),
                        "dif_pct": float(100.0 * (a.max() - b.max()) / b.max()) if b.max() else math.nan,
                        "media_C": float(a.mean()), "media_ref_C": float(b.mean())}
    return {"ate_s": float(fim), "zonas": linhas,
            "so_nesta_rodada": sorted(set(atual["ar"]) - set(referencia["ar"]))}


def main():
    analisador = argparse.ArgumentParser(description=__doc__,
                                         formatter_class=argparse.RawDescriptionHelpFormatter)
    analisador.add_argument("rodada")
    analisador.add_argument("--referencia")
    analisador.add_argument("--saida", help="JSON de saida (workspace; nao versionar)")
    args = analisador.parse_args()
    rodada = le_rodada(args.rodada)
    resultado = {"rodada": os.path.abspath(args.rodada),
                 "tempo_final_s": float(rodada["t"][-1]), "n_trocas": int(len(rodada["t"])),
                 "criterios": confere(rodada)}
    if args.referencia:
        resultado["comparacao"] = compara(rodada, le_rodada(args.referencia))
    for item in resultado["criterios"]:
        print("{:6} {:28} {}".format(item["resultado"], item["criterio"], item["medida"]))
    if args.saida:
        with open(args.saida, "w") as arquivo:
            json.dump(resultado, arquivo, indent=2, sort_keys=True)
            arquivo.write("\n")
    return 1 if any(c["resultado"] == "falha" for c in resultado["criterios"]) else 0


if __name__ == "__main__":
    sys.exit(main())
