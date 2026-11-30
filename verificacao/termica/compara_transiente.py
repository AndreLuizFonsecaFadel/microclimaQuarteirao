#!/usr/bin/env python3
"""Compara dois estados CFD e termicos no mesmo instante."""
import hashlib
import json
import math
import os
import re
import sys


def digest(caminho):
    with open(caminho, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def le_campo(caminho):
    with open(caminho) as f:
        texto = f.read()
    m = re.search(r"\binternalField\s+nonuniform\s+List<(scalar|vector)>\s+"
                  r"(\d+)\s*\((.*?)\)\s*;", texto, re.S)
    if not m:
        raise ValueError("campo interno nao suportado: " + caminho)
    n = int(m.group(2))
    if m.group(1) == "scalar":
        valores = [float(x) for x in m.group(3).split()]
    else:
        vetores = re.findall(r"\(([^()]*)\)", m.group(3))
        valores = [float(x) for v in vetores for x in v.split()]
        if len(valores) != 3*n:
            raise ValueError("numero de componentes incorreto: " + caminho)
    if len(valores) != n*(3 if m.group(1) == "vector" else 1):
        raise ValueError("numero de valores incorreto: " + caminho)
    if any(not math.isfinite(x) for x in valores):
        raise ValueError("campo nao finito: " + caminho)
    return valores


def folhas(dado, prefixo=""):
    if isinstance(dado, dict):
        resultado = {}
        for chave, valor in dado.items():
            resultado.update(folhas(valor, prefixo + "/" + chave))
        return resultado
    if isinstance(dado, (int, float)):
        if not math.isfinite(dado):
            raise ValueError("estado nao finito: " + prefixo)
        return {prefixo: float(dado)}
    raise ValueError("valor inesperado no estado: " + prefixo)


def metricas(a, b):
    if len(a) != len(b) or not a:
        raise ValueError("dados de tamanhos distintos ou vazios")
    diferencas = [x-y for x, y in zip(a, b)]
    return {"max_abs": max(abs(x) for x in diferencas),
            "rms": math.sqrt(sum(x*x for x in diferencas) / len(a))}


def compara(a, b, tempo):
    mesmos = ("constant/polyMesh/points", "constant/polyMesh/faces",
              "constant/polyMesh/owner", "constant/polyMesh/neighbour",
              "constant/polyMesh/boundary", "constant/boundaryRadiationProperties",
              "constant/radiationProperties", "constant/thermophysicalProperties",
              "constant/turbulenceProperties", "constant/g", "system/fvSchemes",
              "system/fvSolution", "caso_janelas.json", "0/T", "0/U", "0/p",
              "0/p_rgh", "0/k", "0/epsilon", "0/nut", "0/alphat")
    for arquivo in mesmos:
        if digest(os.path.join(a, arquivo)) != digest(os.path.join(b, arquivo)):
            raise ValueError("entrada diferente: " + arquivo)
    estados = []
    for caso in (a, b):
        with open(os.path.join(caso, "termica_estado.json")) as f:
            estado = json.load(f)
        if abs(estado["tempo_s"] - float(tempo)) > 1e-8:
            raise ValueError("tempo termico diferente em " + caso)
        estados.append(folhas(estado["estado_termico"]))
    if set(estados[0]) != set(estados[1]):
        raise ValueError("componentes termicos diferentes")
    zonas = sorted(k for k in estados[0] if k.endswith("/temperatura_ar_interno_K"))
    todos = sorted(estados[0])
    saida = {
        "tempo_s": float(tempo),
        "temperaturas_ar_K": metricas([estados[0][k] for k in zonas],
                                      [estados[1][k] for k in zonas]),
        "todas_temperaturas_termicas_K": metricas([estados[0][k] for k in todos],
                                                  [estados[1][k] for k in todos]),
        "zonas": {k: [estados[0][k], estados[1][k]] for k in zonas},
    }
    for campo in ("T", "U", "p_rgh"):
        valores = [le_campo(os.path.join(caso, tempo, campo)) for caso in (a, b)]
        saida["campo_" + campo] = metricas(*valores)
    return saida


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit("uso: compara_transiente.py CASO_A CASO_B TEMPO")
    print(json.dumps(compara(*sys.argv[1:]), indent=2, sort_keys=True))
