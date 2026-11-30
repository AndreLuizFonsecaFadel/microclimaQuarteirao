#!/usr/bin/env python3
"""Plota U, k, p e a dissipacao nas sondas marcadas na vista de z = 1,5 m."""
import math
import os
import re
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

SONDAS = ((0, "S0 montante"), (2, "S2 centro"), (4, "S4 oeste"), (5, "S5 leste"))
VETOR = re.compile(r"\(([^()]*)\)")
INICIO_DETALHE_PRESSAO = 0.01


def le_campo(caminho, campo):
    tempos = []
    valores_por_sonda = dict((indice, []) for indice, _ in SONDAS)
    with open(caminho) as arquivo:
        for linha in arquivo:
            if linha.startswith("#") or not linha.strip():
                continue
            partes = linha.split()
            tempo = float(partes[0])
            vetores = VETOR.findall(linha)
            if campo == "U":
                valores = [
                    math.sqrt(sum(float(componente) ** 2 for componente in vetor.split()))
                    for vetor in vetores
                ]
            else:
                valores = [float(valor) for valor in partes[1:]]
            if len(valores) != 6:
                raise ValueError(
                    "{}: esperado valores para 6 sondas no tempo {}".format(caminho, tempo)
                )
            tempos.append(tempo)
            for indice, _ in SONDAS:
                valores_por_sonda[indice].append(valores[indice])
    if not tempos:
        raise ValueError("nenhuma amostra em {}".format(caminho))
    return tempos, valores_por_sonda


def principal(caso):
    pasta = os.path.join(caso, "postProcessing", "sondas", "0")
    if os.path.isfile(os.path.join(pasta, "omega")):
        dissipacao = ("omega", "omega [1/s]")
    elif os.path.isfile(os.path.join(pasta, "epsilon")):
        dissipacao = ("epsilon", "epsilon [m^2/s^3]")
    else:
        raise ValueError("sondas sem omega ou epsilon em {}".format(pasta))
    campos = (
        ("U", "|U| [m/s]"),
        ("k", "k [m^2/s^2]"),
        ("p", "p [m^2/s^2]"),
        dissipacao,
    )
    dados = {}
    tempos_referencia = None
    for campo, rotulo in campos:
        caminho = os.path.join(pasta, campo)
        tempos, valores = le_campo(caminho, campo)
        if tempos_referencia is not None and tempos != tempos_referencia:
            raise ValueError("os arquivos de sondas nao compartilham os mesmos tempos")
        tempos_referencia = tempos
        dados[campo] = (rotulo, valores)

    saida = os.path.join(caso, "postProcessing", "sondas", "graficos")
    os.makedirs(saida, exist_ok=True)
    figura, eixos = plt.subplots(4, 1, figsize=(12, 14), sharex=True)
    cores = ("tab:blue", "tab:orange", "tab:green", "tab:red")
    for eixo, (campo, _) in zip(eixos, campos):
        rotulo, valores = dados[campo]
        for (indice, nome), cor in zip(SONDAS, cores):
            eixo.plot(
                tempos_referencia,
                valores[indice],
                color=cor,
                linewidth=1.2,
                label=nome,
            )
        eixo.set_ylabel(rotulo)
        eixo.grid(True, alpha=0.3)
    eixos[0].legend(ncol=2, loc="best")
    eixos[-1].set_xlabel("Tempo fisico [s]")
    figura.suptitle("Sondas do plano z = 1,5 m")
    figura.tight_layout(rect=(0, 0, 1, 0.98))

    png = os.path.join(saida, "sondas_transiente.png")
    pdf = os.path.join(saida, "sondas_transiente.pdf")
    figura.savefig(png, dpi=180)
    figura.savefig(pdf)
    plt.close(figura)

    tempos, pressoes = le_campo(os.path.join(pasta, "p"), "p")
    indices_detalhe = [
        indice for indice, tempo in enumerate(tempos)
        if tempo >= INICIO_DETALHE_PRESSAO
    ]
    figura, eixo = plt.subplots(figsize=(12, 6))
    for (indice, nome), cor in zip(SONDAS, cores):
        eixo.plot(
            [tempos[i] for i in indices_detalhe],
            [pressoes[indice][i] for i in indices_detalhe],
            color=cor,
            linewidth=1.2,
            label=nome,
        )
    eixo.set_title("Pressao nas sondas (t >= {:.2f} s; arranque omitido)".format(
        INICIO_DETALHE_PRESSAO))
    eixo.set_xlabel("Tempo fisico [s]")
    eixo.set_ylabel("p [m^2/s^2]")
    eixo.grid(True, alpha=0.3)
    eixo.legend(ncol=2, loc="best")
    figura.tight_layout()
    pressao_png = os.path.join(saida, "pressao_sondas_pos_arranque.png")
    pressao_pdf = os.path.join(saida, "pressao_sondas_pos_arranque.pdf")
    figura.savefig(pressao_png, dpi=180)
    figura.savefig(pressao_pdf)
    plt.close(figura)

    print("amostras={}".format(len(tempos_referencia)))
    print("png={}".format(png))
    print("pdf={}".format(pdf))
    print("pressao_png={}".format(pressao_png))
    print("pressao_pdf={}".format(pressao_pdf))


def main():
    if len(sys.argv) != 2:
        sys.exit("uso: python3 execucao/graficar_sondas_transiente.py <caso>")
    try:
        principal(os.path.abspath(sys.argv[1]))
    except (IOError, OSError, ValueError) as erro:
        sys.exit("ERRO: {}".format(erro))


if __name__ == "__main__":
    main()
