#!/usr/bin/env python3
"""Desenha campos de superficie das casas a partir de uma rodada decomposta."""
import argparse
import datetime
import json
import math
import os
import re
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import colors
from matplotlib.cm import ScalarMappable
from matplotlib.ticker import FormatStrFormatter
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(RAIZ, "malha"))
import confere_malha
import gera_vistas_sol_sombra


def le_superficies(caso, tempo):
    with open(os.path.join(caso, "system", "decomposeParDict")) as arquivo:
        texto = arquivo.read()
    m = re.search(r"\bnumberOfSubdomains\s+(\d+)\s*;", texto)
    if not m or int(m.group(1)) < 1:
        raise ValueError("numero de subdominios ausente")
    superficies = []
    for i in range(int(m.group(1))):
        processador = os.path.join(caso, "processor{}".format(i))
        pm = os.path.join(processador, "constant", "polyMesh")
        pontos = confere_malha.le_pontos(pm)
        faces = confere_malha.le_todas_as_faces(pm)
        campos = {
            nome: gera_vistas_sol_sombra.campo_patches(
                os.path.join(processador, tempo, nome))
            for nome in ("T", "qprimaryRad_0")
        }
        for nome, inicio, quantidade in confere_malha.le_boundary(pm):
            if not nome.startswith("casa_") or not quantidade:
                continue
            valores = []
            for campo in ("T", "qprimaryRad_0"):
                if nome not in campos[campo]:
                    raise ValueError("{} ausente em {}".format(campo, nome))
                v = campos[campo][nome]
                if isinstance(v, float):
                    v = [v] * quantidade
                if len(v) != quantidade or not all(math.isfinite(x) for x in v):
                    raise ValueError("valores invalidos em {}: {}".format(nome, campo))
                valores.append(v)
            if inicio < 0 or inicio + quantidade > len(faces):
                raise ValueError("intervalo de faces invalido em " + nome)
            for face, temperatura, solar in zip(
                    faces[inicio:inicio + quantidade], *valores):
                if solar > 1e-6:
                    raise ValueError("sinal solar inesperado em " + nome)
                superficies.append((nome, [pontos[j] for j in face],
                                    temperatura - 273.15, max(0.0, -solar)))
    if not superficies:
        raise ValueError("nenhuma superficie de casa encontrada")
    return superficies


def desenha(superficies, grandeza, horario, destino, escala_fixa=None):
    indice = 2 if grandeza == "temperatura" else 3
    valores = [face[indice] for face in superficies]
    minimo, maximo = min(valores), max(valores)
    if grandeza == "temperatura":
        vmin = math.floor(minimo * 10) / 10.0
        vmax = math.ceil(maximo * 10) / 10.0
        if vmin == vmax:
            vmin, vmax = vmin - 0.1, vmax + 0.1
        titulo = "Temperatura das superficies das casas"
        unidade = "Temperatura da face externa (°C)"
        detalhe = "Min {:.4f} °C | max {:.4f} °C | amplitude {:.4f} °C".format(
            minimo, maximo, maximo - minimo)
        cmap = plt.get_cmap("coolwarm")
    else:
        vmin, vmax = 0.0, max(1.0, maximo)
        titulo = "Fluxo solar direto absorvido pelas casas"
        unidade = "Fluxo solar direto absorvido (W/m²)"
        detalhe = "Max {:.2e} W/m²; nao inclui radiacao difusa".format(maximo)
        cmap = plt.get_cmap("inferno")
    if escala_fixa is not None:
        vmin, vmax = escala_fixa
        if not (math.isfinite(vmin) and math.isfinite(vmax) and vmin < vmax
                and vmin <= minimo and maximo <= vmax):
            raise ValueError("escala fixa nao cobre os valores")
    norma = colors.Normalize(vmin=vmin, vmax=vmax)
    figura = plt.figure(figsize=(16, 8))
    vertices = [face[1] for face in superficies]
    limites = [[p[i] for face in vertices for p in face] for i in range(3)]
    for posicao, angulo in ((121, -58), (122, 122)):
        eixo = figura.add_subplot(posicao, projection="3d")
        colecao = Poly3DCollection(
            vertices, facecolors=[cmap(norma(x)) for x in valores],
            edgecolors=[((0.8, 0.8, 0.8, 0.8) if grandeza == "solar"
                         else (0.05, 0.05, 0.05, 0.5))
                        if "_janela_" in f[0] else (0, 0, 0, 0.08)
                        for f in superficies],
            linewidths=0.25)
        eixo.add_collection3d(colecao)
        eixo.set_xlim(min(limites[0]) - 1, max(limites[0]) + 1)
        eixo.set_ylim(min(limites[1]) - 1, max(limites[1]) + 1)
        eixo.set_zlim(0, max(12, max(limites[2]) + 1))
        eixo.view_init(elev=25, azim=angulo)
        eixo.dist = 8
        eixo.set_axis_off()
    figura.suptitle("{} — {} BRT".format(titulo, horario), fontsize=18)
    figura.text(0.5, 0.89, detalhe, ha="center", fontsize=12)
    figura.text(0.5, 0.035, "Teste experimental; nao e previsao fisica validada",
                ha="center", fontsize=11)
    escala = ScalarMappable(norm=norma, cmap=cmap)
    escala.set_array(valores)
    barra = figura.colorbar(escala, ax=figura.axes, fraction=0.028, pad=0.04)
    barra.set_label(unidade)
    figura.savefig(destino, dpi=120)
    plt.close(figura)


def desenha_temperaturas_internas(caso, fim, horario, destino):
    pasta = os.path.join(caso, "termica_trocas")
    arquivos = []
    for nome in os.listdir(pasta):
        m = re.fullmatch(r"troca_(\d+)\.json", nome)
        if m:
            arquivos.append((int(m.group(1)), nome))
    arquivos.sort()
    tempos, series = [], {}
    for indice, nome in arquivos:
        with open(os.path.join(pasta, nome)) as arquivo:
            dados = json.load(arquivo)
        tempo = dados["tempo_transiente_s"]
        if not math.isfinite(tempo) or (tempos and tempo <= tempos[-1] * 60):
            raise ValueError("sequencia termica invalida em " + nome)
        if tempo > fim + 1e-8:
            break
        if indice != len(tempos) + 1:
            raise ValueError("troca termica ausente antes de " + nome)
        temperaturas = {}
        for casa in dados["casas"]:
            for zona in casa.get("zonas", [casa]):
                nome_zona = casa["nome"]
                if "zonas" in casa:
                    nome_zona += " " + zona["nome"]
                valor = zona["temperatura_ar_interno_K"] - 273.15
                if not math.isfinite(valor) or nome_zona in temperaturas:
                    raise ValueError("temperatura de zona invalida em " + nome)
                temperaturas[nome_zona] = valor
        if series and set(temperaturas) != set(series):
            raise ValueError("zonas inconsistentes em " + nome)
        for nome_zona, valor in temperaturas.items():
            series.setdefault(nome_zona, []).append(valor)
        tempos.append(tempo / 60.0)
    if not tempos or not series:
        raise ValueError("nenhuma troca termica disponivel")
    if not math.isclose(tempos[-1] * 60, fim, rel_tol=0.0, abs_tol=1e-6):
        raise ValueError("troca termica final ausente para {} s".format(fim))
    if len(series) > 5:
        grupos = {}
        for nome, valores in sorted(series.items()):
            grupo = nome.rsplit("_q", 1)[0]
            grupos.setdefault(grupo, []).append((nome, valores))
        figura, eixos = plt.subplots(len(grupos), 1, figsize=(12, 12),
                                     sharex=True, squeeze=False)
        for eixo, (grupo, curvas) in zip(eixos[:, 0], sorted(grupos.items())):
            for nome, valores in curvas:
                eixo.plot(tempos, valores, label=nome.rsplit("_", 1)[-1])
            eixo.set_ylabel(grupo + "\n°C")
            eixo.grid(True, alpha=0.3)
            eixo.legend(ncol=4, loc="best")
        eixos[-1, 0].set_xlabel("Tempo de simulacao (min)")
        figura.suptitle("Temperaturas internas ate {} BRT\n"
                       "Escalas verticais independentes; teste experimental".format(horario))
        figura.tight_layout(rect=(0, 0, 1, 0.96))
    else:
        figura, eixo = plt.subplots(figsize=(12, 6))
        for nome, valores in sorted(series.items()):
            eixo.plot(tempos, valores, label=nome)
        eixo.set_xlabel("Tempo de simulacao (min)")
        eixo.set_ylabel("Temperatura interna do ar (°C)")
        eixo.yaxis.set_major_formatter(FormatStrFormatter("%.8f"))
        eixo.grid(True, alpha=0.3)
        eixo.legend(title="Casa / zona")
        eixo.set_title("Temperaturas internas ate {} BRT\n"
                       "Escala vertical ampliada; teste experimental".format(horario))
        figura.tight_layout()
    figura.savefig(destino, dpi=120)
    plt.close(figura)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("caso")
    parser.add_argument("tempo", help="diretorio de tempo salvo em todos os ranks")
    parser.add_argument("destino")
    args = parser.parse_args()
    tempo = float(args.tempo)
    if not math.isfinite(tempo) or tempo < 0:
        raise ValueError("tempo invalido")
    with open(os.path.join(args.caso, "caso_janelas.json")) as arquivo:
        instante = json.load(arquivo)["instante"]
    inicio = datetime.datetime.strptime(
        instante["data"] + " " + instante["hora_local"], "%Y-%m-%d %H:%M:%S")
    horario = (inicio + datetime.timedelta(seconds=tempo)).strftime("%d/%m/%Y %H:%M:%S")
    superficies = le_superficies(args.caso, args.tempo)
    os.makedirs(args.destino, exist_ok=True)
    for grandeza in ("temperatura", "solar"):
        caminho = os.path.join(args.destino, "{}_{}.png".format(grandeza, args.tempo))
        desenha(superficies, grandeza, horario, caminho)
        print("gerado: " + caminho)
    caminho = os.path.join(args.destino, "temperaturas_internas_{}.png".format(args.tempo))
    desenha_temperaturas_internas(args.caso, tempo, horario, caminho)
    print("gerado: " + caminho)


if __name__ == "__main__":
    main()
