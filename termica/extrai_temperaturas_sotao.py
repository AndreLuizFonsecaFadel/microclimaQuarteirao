#!/usr/bin/env python3
"""Temperaturas do sotao (e do pavimento de topo) por casa, a partir dos
termica_trocas/troca_NNNN.json de uma rodada.

Cada serie e indexada pelo ID D101 da zona (zona:<casa>/sotao/unico), nunca
pelo indice da zona. Com --referencia, compara com uma rodada sem sotao na
mesma grade de tempo fisico (interpolacao linear) e escreve a diferenca.

Uso: extrai_temperaturas_sotao.py <rodada> <saida_dir> [--referencia <rodada>]
Saidas (workspace, nao versionadas): sotao_<casa>.csv, resumo.json, sotao.png
"""
import argparse
import csv
import glob
import json
import os

import numpy as np

PASSO_GRADE_S = 288.0
ZONA_ANDAR = {"A": "terreo", "B": "terreo", "C": "superior"}


def id_zona(casa, nome):
    """Zona de execucao -> ID D101; terreo_qN/superior_qN sao apelidos legados."""
    if nome == "sotao":
        return "zona:{}/sotao/unico".format(casa.lower())
    if nome.startswith("zona__"):
        return "zona:" + nome[len("zona__"):].replace("__", "/")
    andar, q = nome.rsplit("_q", 1)
    ponto = ("sudoeste", "noroeste", "sudeste", "nordeste")[int(q)]
    return "zona:{}/{}/{}".format(casa.lower(), andar, ponto)


def le_series(rodada):
    series = {}
    arquivos = sorted(glob.glob(os.path.join(rodada, "termica_trocas", "troca_*.json")))
    if not arquivos:
        raise SystemExit("sem termica_trocas em " + rodada)
    for arquivo in arquivos:
        with open(arquivo) as f:
            dados = json.load(f)
        t = dados["tempo_transiente_s"]
        for casa in dados["casas"]:
            for zona in casa["zonas"]:
                chave = id_zona(casa["nome"], zona["nome"])
                series.setdefault(chave, []).append(
                    (t, zona["temperatura_ar_interno_C"]))
    return {k: np.array(sorted(v)) for k, v in series.items()}


def grade(series):
    fim = min(s[-1, 0] for s in series.values())
    return np.arange(0.0, fim + 1e-9, PASSO_GRADE_S)


def resumo(t, valores):
    i = int(np.argmax(valores))
    j = int(np.argmin(valores))
    return {"min_C": float(valores[j]), "t_min_s": float(t[j]),
            "media_C": float(np.mean(valores)),
            "max_C": float(valores[i]), "t_max_s": float(t[i])}


def media_topo(series, casa, t):
    """Media (nao ponderada) do ar dos quadrantes do ultimo pavimento da casa."""
    andar = ZONA_ANDAR[casa]
    chaves = [k for k in series if k.startswith("zona:{}/{}/".format(casa.lower(), andar))]
    return np.mean([np.interp(t, series[k][:, 0], series[k][:, 1]) for k in chaves],
                   axis=0)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("rodada")
    ap.add_argument("saida")
    ap.add_argument("--referencia")
    args = ap.parse_args()
    os.makedirs(args.saida, exist_ok=True)
    series = le_series(args.rodada)
    ref = le_series(args.referencia) if args.referencia else None
    t = grade(series)
    saida = {}
    for casa in ("A", "B", "C"):
        chave = "zona:{}/sotao/unico".format(casa.lower())
        if chave not in series:
            continue
        sotao = np.interp(t, series[chave][:, 0], series[chave][:, 1])
        topo = media_topo(series, casa, t)
        linhas = [sotao, topo]
        cab = ["tempo_s", "sotao_C", "topo_C"]
        info = {"id": chave, "sotao": resumo(t, sotao), "topo": resumo(t, topo),
                "n_trocas": int(len(series[chave]))}
        if ref is not None:
            topo_ref = media_topo(ref, casa, t)
            linhas.append(topo_ref)
            cab.append("topo_sem_sotao_C")
            dif = topo - topo_ref
            info["topo_com_menos_sem_K"] = {
                "media": float(np.mean(dif)), "max_abs": float(np.max(np.abs(dif)))}
        with open(os.path.join(args.saida, "sotao_{}.csv".format(casa)), "w") as f:
            w = csv.writer(f)
            w.writerow(cab)
            for i in range(len(t)):
                w.writerow(["%.1f" % t[i]] + ["%.4f" % l[i] for l in linhas])
        saida[chave] = info
    with open(os.path.join(args.saida, "resumo.json"), "w") as f:
        json.dump(saida, f, indent=2, sort_keys=True)
        f.write("\n")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, eixos = plt.subplots(len(saida), 1, sharex=True, figsize=(8, 2.8 * len(saida)))
    eixos = np.atleast_1d(eixos)
    for eixo, chave in zip(eixos, sorted(saida)):
        casa = chave.split(":")[1].split("/")[0].upper()
        dados = np.genfromtxt(os.path.join(args.saida, "sotao_{}.csv".format(casa)),
                              delimiter=",", names=True)
        eixo.plot(dados["tempo_s"] / 3600.0, dados["sotao_C"], label="sotao " + chave)
        eixo.plot(dados["tempo_s"] / 3600.0, dados["topo_C"], "--", label="pavimento de topo")
        eixo.set_ylabel("T ar (C)")
        eixo.legend(fontsize=7)
        eixo.grid(alpha=0.3)
    eixos[-1].set_xlabel("tempo transiente (h)")
    fig.tight_layout()
    fig.savefig(os.path.join(args.saida, "sotao.png"), dpi=120)
    print(json.dumps(saida, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
