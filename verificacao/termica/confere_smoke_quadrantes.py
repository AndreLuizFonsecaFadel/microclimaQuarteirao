#!/usr/bin/env python3
"""Confere passos, zonas e campos de um smoke multizona reconstruido."""
import argparse
import json
import math
import os
import re


def confere(caso, fim, periodo, intervalo, log):
    pasta = os.path.join(caso, "termica_trocas")
    arquivos = []
    for nome in os.listdir(pasta):
        match = re.fullmatch(r"troca_(\d+)\.json", nome)
        if match:
            arquivos.append((int(match.group(1)), nome))
    arquivos.sort()
    if not arquivos:
        raise ValueError("nenhuma troca")
    anterior = 0.0
    tempos = []
    residuo = 0.0
    for esperado, (indice, nome) in enumerate(arquivos, 1):
        if indice != esperado:
            raise ValueError("indice de troca ausente")
        with open(os.path.join(pasta, nome)) as arquivo:
            troca = json.load(arquivo)
        tempo = troca["tempo_transiente_s"]
        delta = troca["delta_t_s"]
        if (not math.isfinite(tempo) or not math.isfinite(delta) or delta <= 0
                or not math.isclose(tempo - anterior, delta,
                                    rel_tol=1e-10, abs_tol=1e-9)):
            raise ValueError("tempo ou delta inconsistente na troca " + nome)
        etapa = int(math.floor((anterior + 1e-8) / periodo))
        teto = 0.2 * 1.1 ** etapa
        if delta > teto + 1e-9:
            raise ValueError("teto excedido na troca " + nome)
        zonas = [z for casa in troca["casas"] for z in casa["zonas"]]
        if len(zonas) != 20 or any(
                not math.isfinite(z["temperatura_ar_interno_K"]) for z in zonas):
            raise ValueError("zonas invalidas na troca " + nome)
        residuos = [c["residuo_maximo_final_W_m2"] for c in troca["casas"]]
        if any(not math.isfinite(r) or r > 1e-6 for r in residuos):
            raise ValueError("residuo multizona invalido na troca " + nome)
        residuo = max(residuo, *residuos)
        tempos.append(tempo)
        anterior = tempo
    if not math.isclose(anterior, fim, abs_tol=1e-8):
        raise ValueError("tempo final incorreto")
    for i in range(1, int(math.ceil(fim / periodo))):
        tempo_evento = i * periodo
        if not any(
                math.isclose(t, tempo_evento, abs_tol=1e-8) for t in tempos):
            raise ValueError("etapa ausente em {}".format(tempo_evento))
    for i in range(1, int(round(fim / intervalo)) + 1):
        tempo = i * intervalo
        diretorio = format(tempo, ".12g")
        if not os.path.isfile(os.path.join(caso, diretorio, "T")):
            raise ValueError("campo reconstruido ausente em " + diretorio)
    with open(os.path.join(caso, "termica_concluida.json")) as arquivo:
        concluida = json.load(arquivo)
    if concluida["passos"] != len(arquivos):
        raise ValueError("manifesto final nao corresponde as trocas")
    courant = []
    with open(log) as arquivo:
        for linha in arquivo:
            match = re.search(r"Courant Number mean:\s*\S+\s+max:\s*(\S+)", linha)
            if match:
                courant.append(float(match.group(1)))
    if not courant or not all(math.isfinite(x) for x in courant):
        raise ValueError("Courant ausente ou nao finito")
    print("OK: {} trocas, 20 zonas, tetos respeitados, residuo max {:.3g} W/m2, "
          "Co max {:.6g}".format(len(arquivos), residuo, max(courant)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("caso")
    parser.add_argument("--fim", type=float, required=True)
    parser.add_argument("--periodo", type=float, required=True)
    parser.add_argument("--intervalo", type=float, required=True)
    parser.add_argument("--log", required=True)
    args = parser.parse_args()
    if (not all(math.isfinite(x) and x > 0
                for x in (args.fim, args.periodo, args.intervalo)) or
            not math.isclose(args.fim / args.intervalo,
                             round(args.fim / args.intervalo), abs_tol=1e-9)):
        parser.error("fim, periodo e intervalo devem ser positivos e compativeis")
    confere(args.caso, args.fim, args.periodo, args.intervalo, args.log)


if __name__ == "__main__":
    main()
