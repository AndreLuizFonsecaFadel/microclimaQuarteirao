#!/usr/bin/env python3
"""Compara os pares E0a/E4 de 1,0 e 0,5 m da independencia de malha.

Requer numpy. Le campos reconstruidos, sondas, amostras comuns, y+ e pressoes
integradas. Uso: analisar_independencia_malha.py <diretorio-das-rodadas>
"""
import json
import math
import os
import re
import sys

import numpy as np

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(RAIZ, "modelo"))
import le_sondas  # noqa: E402


def campo_interno(path):
    txt = open(path).read()
    m = re.search(r"internalField\s+nonuniform\s+List<(scalar|vector)>\s+(\d+)\s*\((.*?)\)\s*;", txt, re.S)
    if not m:
        raise RuntimeError("internalField nao reconhecido: " + path)
    tipo, n, corpo = m.group(1), int(m.group(2)), m.group(3)
    if tipo == "vector":
        dados = np.fromstring(corpo.replace("(", " ").replace(")", " "), sep=" ").reshape((-1, 3))
    else:
        dados = np.fromstring(corpo, sep=" ")
    if len(dados) != n:
        raise RuntimeError("{}: declarou {}, leu {}".format(path, n, len(dados)))
    return dados


def estabilidade(caso):
    saida = {}
    for campo in ("U", "k", "epsilon", "p"):
        a = campo_interno(os.path.join(caso, "3500", campo))
        b = campo_interno(os.path.join(caso, "4000", campo))
        saida[campo] = {"l2_pct": float(100.0 * np.linalg.norm(b - a) / np.linalg.norm(b))}
        if campo == "U":
            du = np.linalg.norm(b - a, axis=1)
            saida[campo].update({
                "delta_max_m_s": float(du.max()),
                "n_delta_gt_0p01": int((du > 0.01).sum()),
                "pct_delta_gt_0p01": float(100.0 * (du > 0.01).mean()),
                "n_delta_gt_0p05": int((du > 0.05).sum()),
                "n_delta_gt_0p10": int((du > 0.10).sum()),
            })
    log = open(os.path.join(caso, "log.simpleFoam")).read()
    saida["bounding_eventos"] = len(re.findall(r"bounding (?:k|epsilon)", log))
    saida["iteracoes"] = len(re.findall(r"^Time = ", log, re.M))
    return saida


def sondas(caso):
    saida = {}
    for campo in ("U", "k", "p"):
        dados = le_sondas.le_sonda(caso, campo)
        fim = np.array(dados[-1][1], dtype=float)
        alvo = dados[-1][0] - 500
        antes = np.array([v for t, v in dados if t <= alvo][-1], dtype=float)
        saida[campo] = {
            "final": fim.tolist(),
            "deriva_500_pct": (100.0 * (fim / antes - 1.0)).tolist() if campo != "p" else None,
            "delta_p_500": (fim - antes).tolist() if campo == "p" else None,
        }
    return saida


def compara_sondas(grossa, fina):
    saida = {}
    for campo in ("U", "k", "p"):
        a = np.array(grossa[campo]["final"])
        b = np.array(fina[campo]["final"])
        saida[campo] = {
            "grossa": a.tolist(),
            "fina": b.tolist(),
            "variacao_pct": (100.0 * (b - a) / np.maximum(np.abs(a), 1e-30)).tolist() if campo != "p" else None,
            "delta_absoluto": (b - a).tolist(),
        }
    return saida


def le_amostra(caso, plano):
    path = os.path.join(caso, "postProcessing", "amostra", "4000", plano + "_p_U.xy")
    a = np.loadtxt(path)
    return {tuple(np.rint(l[:3] * 2.0).astype(int)): l[3:] for l in a}


def compara_plano(caso_g, caso_f, plano):
    g, f = le_amostra(caso_g, plano), le_amostra(caso_f, plano)
    chaves = sorted(set(g).intersection(f))
    ag = np.array([g[k] for k in chaves])
    af = np.array([f[k] for k in chaves])
    xyz = np.array(chaves, dtype=float) / 2.0
    ug, uf = ag[:, 1:4], af[:, 1:4]
    magg, magf = np.linalg.norm(ug, axis=1), np.linalg.norm(uf, axis=1)
    x, y = xyz[:, 0], xyz[:, 1]
    if plano == "z1p5":
        esteira = (np.abs(x) <= 12.0) & (((y >= -11.0) & (y <= 10.0)) | ((y >= 23.0) & (y <= 45.0)))
    else:
        esteira = (x >= 0.0) & (x <= 12.0) & (y >= 23.0) & (y <= 45.0)

    def metricas(u, mag, mascara):
        area = 0.25
        return {
            "pontos": int(mascara.sum()),
            "U_Uref_media": float((mag[mascara] / 3.0).mean()),
            "U_Uref_min": float((mag[mascara] / 3.0).min()),
            "U_Uref_max": float((mag[mascara] / 3.0).max()),
            "area_recirculacao_Uy_neg_m2": float(area * ((u[:, 1] < 0) & mascara).sum()),
            "area_baixa_vel_U_Uref_lt_0p3_m2": float(area * ((mag / 3.0 < 0.3) & mascara).sum()),
        }

    return {
        "pontos_comuns": len(chaves),
        "l2_U_pct": float(100.0 * np.linalg.norm(uf - ug) / np.linalg.norm(uf)),
        "l2_modU_pct": float(100.0 * np.linalg.norm(magf - magg) / np.linalg.norm(magf)),
        "dominio_grosso": metricas(ug, magg, np.ones(len(chaves), dtype=bool)),
        "dominio_fino": metricas(uf, magf, np.ones(len(chaves), dtype=bool)),
        "esteiras_grosso": metricas(ug, magg, esteira),
        "esteiras_fino": metricas(uf, magf, esteira),
        "classificacao_recirculacao_diverge_pct": float(100.0 * np.mean((ug[:, 1] < 0) != (uf[:, 1] < 0))),
    }


def pressao(caso):
    saida = {}
    for casa in "ABCD":
        saida[casa] = {}
        for op in ("areaAverage", "areaIntegrate"):
            pasta = os.path.join(caso, "postProcessing", "p_{}_{}".format(casa, op), "4000")
            nomes = sorted(n for n in os.listdir(pasta) if n.startswith("surfaceFieldValue") and n.endswith(".dat"))
            linhas = []
            for nome in reversed(nomes):
                linhas = [l for l in open(os.path.join(pasta, nome)) if not l.startswith("#") and len(l.split()) > 1]
                if linhas:
                    break
            if not linhas:
                raise RuntimeError("sem valor de pressao em " + pasta)
            linha = linhas[-1]
            valor = float(linha.split()[1])
            saida[casa][op] = valor
            saida[casa][op + "_SI_rho1p2"] = 1.2 * valor
    return saida


def yplus(caso):
    path = os.path.join(caso, "postProcessing", "yPlus", "4000", "yPlus.dat")
    saida = {}
    for linha in open(path):
        if linha.startswith("#") or not linha.strip():
            continue
        v = linha.split()
        saida[v[1]] = {"min": float(v[2]), "max": float(v[3]), "media": float(v[4])}
    return saida


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    base = os.path.abspath(sys.argv[1])
    resultado = {"Uref_m_s": 3.0, "area_por_ponto_amostra_m2": 0.25, "casos": {}, "comparacoes": {}}
    for cenario in ("E0a", "E4"):
        nomes = {r: os.path.join(base, "{}_{}_kEpsilon_4000".format(cenario, r)) for r in ("1m", "0p5m")}
        for resolucao, caso in nomes.items():
            resultado["casos"][cenario + "_" + resolucao] = {
                "estabilidade": estabilidade(caso),
                "sondas": sondas(caso),
                "yplus": yplus(caso),
            }
        comp = {
            "sondas": compara_sondas(resultado["casos"][cenario + "_1m"]["sondas"], resultado["casos"][cenario + "_0p5m"]["sondas"]),
            "planos": {p: compara_plano(nomes["1m"], nomes["0p5m"], p) for p in ("z1p5", "z4p5")},
        }
        if cenario == "E4":
            pg, pf = pressao(nomes["1m"]), pressao(nomes["0p5m"])
            comp["pressao_fachadas"] = {"1m": pg, "0p5m": pf, "variacao_pct": {
                c: {op: 100.0 * (pf[c][op] - pg[c][op]) / abs(pg[c][op]) for op in ("areaAverage", "areaIntegrate")}
                for c in "ABCD"}}
        resultado["comparacoes"][cenario] = comp
    path = os.path.join(base, "resultado_independencia_malha.json")
    with open(path, "w") as f:
        json.dump(resultado, f, indent=2, sort_keys=True)
        f.write("\n")
    print(path)


if __name__ == "__main__":
    main()
