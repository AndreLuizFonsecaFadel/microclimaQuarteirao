#!/usr/bin/env python3
"""Le a convergencia e as sondas de uma rodada do simpleFoam (Fase 4, D57).

Python 3.6, so stdlib. Nao escreve nada. Uso:
    python3 modelo/le_sondas.py <diretorio do caso> [--janela=500]

Imprime:
  1. ultimo residuo inicial de cada campo e se o simpleFoam declarou convergencia;
  2. por sonda (pontos em modelo/system/controlDict): |U| final, |U| do perfil nao
     perturbado de fisica/perfil_vento.py na mesma altura, razao entre os dois, e a
     deriva de |U| na ultima janela de iteracoes;
  3. as razoes montante/centro usadas na verificacao de D32.

O "perfil nao perturbado" vale como referencia so onde nao ha obstaculo: no E0a em
qualquer sonda, e nos demais cenarios so nas sondas montante_* e centro_10p5.
"""
import glob
import math
import os
import re
import sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(RAIZ, "fisica"))
import perfil_vento  # noqa: E402

NOMES = ["montante_1p5", "montante_10p5", "rua_centro_1p5", "centro_10p5",
         "rua_oeste_1p5", "rua_leste_1p5"]
ALTURA = [1.5, 10.5, 1.5, 10.5, 1.5, 1.5]
VEC = re.compile(r"\(([^()]*)\)")


def residuos(log):
    ult, conv, n = {}, False, 0
    pad = re.compile(r"Solving for (\w+), Initial residual = ([0-9.eE+-]+)")
    with open(log) as f:
        for linha in f:
            m = pad.search(linha)
            if m:
                ult[m.group(1)] = float(m.group(2))
            if linha.startswith("Time = "):
                n += 1
            if "solution converged" in linha:
                conv = True
    return ult, conv, n


def le_sonda(caso, campo):
    """lista de (tempo, [valor por sonda]); valor e escalar ou |vetor|"""
    arqs = sorted(glob.glob(os.path.join(caso, "postProcessing", "sondas", "*", campo)))
    if not arqs:
        sys.exit("sem {} em {}/postProcessing/sondas".format(campo, caso))
    linhas = []
    with open(arqs[-1]) as f:
        for l in f:
            if l.startswith("#") or not l.strip():
                continue
            t = float(l.split()[0])
            vec = VEC.findall(l)
            if vec:
                v = [math.sqrt(sum(float(x) ** 2 for x in s.split())) for s in vec]
            else:
                v = [float(x) for x in l.split()[1:]]
            linhas.append((t, v))
    return linhas


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    jan = 500
    for a in sys.argv[1:]:
        if a.startswith("--janela="):
            jan = int(a.split("=")[1])
    if len(args) != 1:
        sys.exit(__doc__)
    caso = args[0]
    ult, conv, n = residuos(os.path.join(caso, "log.simpleFoam"))
    print("iteracoes: {}   convergencia declarada pelo solver: {}".format(n, "sim" if conv else "NAO"))
    print("ultimo residuo inicial: " + "  ".join("{} {:.1e}".format(k, v) for k, v in sorted(ult.items())))

    p = perfil_vento.le_parametros()
    ustar = p["kappa"] * p["Uref_m_s"] / math.log((p["Zref_m"] + p["z0_m"]) / p["z0_m"])
    ref = lambda z: ustar / p["kappa"] * math.log((z - p["d_m"] + p["z0_m"]) / p["z0_m"])

    U = le_sonda(caso, "U")
    final = U[-1][1]
    antes = [v for t, v in U if t <= U[-1][0] - jan]
    antes = antes[-1] if antes else None
    print("\n  sonda            z[m]   |U| [m/s]  |U| ref [m/s]  razao   deriva nos ultimos {} it".format(jan))
    for i, nome in enumerate(NOMES):
        dr = "n/a" if antes is None else "{:+.2%}".format(final[i] / antes[i] - 1.0)
        print("  {:15s} {:5.1f}   {:8.4f}   {:10.4f}   {:6.3f}   {}".format(
            nome, ALTURA[i], final[i], ref(ALTURA[i]), final[i] / ref(ALTURA[i]), dr))
    print("\n  D32: centro_10p5 / montante_10p5 = {:.4f}   rua_centro_1p5 / montante_1p5 = {:.4f}".format(
        final[3] / final[1], final[2] / final[0]))


if __name__ == "__main__":
    main()
