#!/usr/bin/env python3
"""Videos de U e temperatura do ar em dois planos horizontais da rodada."""
import argparse
import copy
import datetime
import json
import math
import os
import subprocess
import tempfile

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import gera_videos_termicos_paralelos as videos
import gera_vistas_termicas_paralelas as vistas
import rosa_dos_ventos


ALTURAS = (1.5, 4.5)
X = np.linspace(-30.0, 30.0, 121)
Y = np.linspace(-40.0, 70.0, 221)


def prepara_amostragem(caso):
    from paraview.simple import OpenFOAMReader, CellDatatoPointData, Slice, MergeBlocks
    from vtkmodules.vtkCommonDataModel import vtkImageData
    from vtkmodules.vtkFiltersCore import vtkResampleWithDataSet

    leitor = OpenFOAMReader(FileName=os.path.join(caso, "case.foam"))
    leitor.UpdatePipelineInformation()
    if "internalMesh" not in leitor.MeshRegions.Available:
        raise ValueError("malha interna ausente")
    if not {"U", "T"}.issubset(set(leitor.CellArrays.Available)):
        raise ValueError("campos U e T nao disponiveis")
    leitor.MeshRegions = ["internalMesh"]
    leitor.CellArrays = ["U", "T"]
    pontos = CellDatatoPointData(Input=leitor)
    cortes = []
    for altura in ALTURAS:
        corte = Slice(Input=pontos)
        corte.SliceType = "Plane"
        corte.SliceType.Normal = [0, 0, 1]
        corte.SliceType.Origin = [0, 0, altura]
        mesclado = MergeBlocks(Input=corte)
        grade = vtkImageData()
        grade.SetDimensions(len(X), len(Y), 1)
        grade.SetOrigin(float(X[0]), float(Y[0]), altura)
        grade.SetSpacing(float(X[1] - X[0]), float(Y[1] - Y[0]), 1)
        amostrador = vtkResampleWithDataSet()
        amostrador.SetInputData(grade)
        cortes.append((mesclado, amostrador))
    return leitor, cortes


def amostra(corte, tempo):
    from paraview import servermanager
    from vtkmodules.util.numpy_support import vtk_to_numpy

    mesclado, amostrador = corte
    mesclado.UpdatePipeline(tempo)
    fonte = servermanager.Fetch(mesclado)
    if not fonte or fonte.GetNumberOfCells() == 0:
        raise ValueError("corte vazio em t={}".format(tempo))
    amostrador.SetSourceData(fonte)
    amostrador.Update()
    dados = amostrador.GetOutput().GetPointData()
    campos = {}
    for nome in ("U", "T", "vtkValidPointMask"):
        arranjo = dados.GetArray(nome)
        if arranjo is None:
            raise ValueError("{} ausente em t={}".format(nome, tempo))
        valores = vtk_to_numpy(arranjo).copy()
        campos[nome] = valores.reshape((len(Y), len(X), -1))
    mascara = campos["vtkValidPointMask"][:, :, 0] != 0
    u = campos["U"]
    temperatura = campos["T"][:, :, 0] - 273.15
    if (u.shape[2] != 3 or not mascara.any() or
            not np.isfinite(u[mascara]).all() or
            not np.isfinite(temperatura[mascara]).all()):
        raise ValueError("valores amostrados invalidos em t={}".format(tempo))
    return u, temperatura, mascara


def desenha(u, temperatura, mascara, altura, horario, vento, escalas, destino):
    velocidade = np.sqrt(np.sum(u * u, axis=2))
    figura, eixos = plt.subplots(1, 2, figsize=(16, 9), sharex=True, sharey=True)
    for eixo, valores, titulo, unidade, nome_cor, escala in (
            (eixos[0], velocidade, "Velocidade do ar", "|U| (m/s)", "viridis", escalas[0]),
            (eixos[1], temperatura, "Temperatura do ar", "Temperatura (°C)", "coolwarm", escalas[1])):
        mapa = copy.copy(plt.get_cmap(nome_cor))
        mapa.set_bad("0.75")
        campo = eixo.pcolormesh(X, Y, np.ma.masked_where(~mascara, valores),
                                shading="nearest", cmap=mapa, vmin=escala[0], vmax=escala[1])
        eixo.streamplot(X, Y, np.ma.masked_where(~mascara, u[:, :, 0]),
                        np.ma.masked_where(~mascara, u[:, :, 1]),
                        color=(0, 0, 0, 0.7), density=1.5, linewidth=0.55,
                        arrowsize=0.65)
        rosa_dos_ventos.desenha_2d(eixo, (22, -32), 3.5)
        eixo.set_title(titulo)
        eixo.set_aspect("equal")
        eixo.set_xlabel("x: leste (m)")
        figura.colorbar(campo, ax=eixo, fraction=0.045, pad=0.025, label=unidade)
    eixos[0].set_ylabel("y: norte (m)")
    figura.suptitle("Vento e temperatura do ar — z = {:g} m — {} BRT\n{}".format(
        altura, horario, vento), fontsize=16)
    figura.text(0.5, 0.025,
                "Linhas: velocidade horizontal instantanea, nao trajetorias; "
                "cinza: sem ar amostrado. Piloto experimental nao validado.",
                ha="center", fontsize=10)
    figura.tight_layout(rect=(0, 0.05, 1, 0.91))
    figura.savefig(destino, dpi=120)
    plt.close(figura)


def executa(caso, destino, intervalo, quadros):
    if intervalo <= 0 or quadros <= 0:
        raise ValueError("intervalo e numero de quadros devem ser positivos")
    if os.path.exists(destino):
        raise ValueError("destino ja existe: " + destino)
    with open(os.path.join(caso, "caso_janelas.json")) as arquivo:
        instante = json.load(arquivo)["instante"]
    inicio = datetime.datetime.strptime(
        instante["data"] + " " + instante["hora_local"], "%Y-%m-%d %H:%M:%S")
    vento = vistas.vento_referencia(caso)
    leitor, cortes = prepara_amostragem(caso)
    disponiveis = set(float(t) for t in leitor.TimestepValues)
    faltantes = [i * intervalo for i in range(1, quadros + 1)
                 if float(i * intervalo) not in disponiveis]
    if faltantes:
        raise ValueError("tempos de campo ausentes: " + str(faltantes))
    os.makedirs(destino)
    with tempfile.TemporaryDirectory(prefix="planos_", dir=destino) as temporario:
        velocidade_maxima = 0.0
        temperatura_minima = float("inf")
        temperatura_maxima = float("-inf")
        for indice in range(1, quadros + 1):
            tempo = indice * intervalo
            for altura, corte in zip(ALTURAS, cortes):
                u, temperatura, mascara = amostra(corte, tempo)
                velocidade = np.sqrt(np.sum(u[mascara] * u[mascara], axis=1))
                velocidade_maxima = max(velocidade_maxima, float(velocidade.max()))
                temperatura_minima = min(temperatura_minima, float(temperatura[mascara].min()))
                temperatura_maxima = max(temperatura_maxima, float(temperatura[mascara].max()))
                np.savez(os.path.join(temporario, "{}_{:03d}.npz".format(altura, indice)),
                         u=u, temperatura=temperatura, mascara=mascara)
            print("Amostragem {}/{}".format(indice, quadros), flush=True)
        vmax = max(0.1, math.ceil(velocidade_maxima * 10) / 10.0)
        tmin = math.floor(temperatura_minima * 10) / 10.0
        tmax = math.ceil(temperatura_maxima * 10) / 10.0
        if tmin == tmax:
            tmin, tmax = tmin - 0.1, tmax + 0.1
        escalas = ((0.0, vmax), (tmin, tmax))
        print("Escalas fixas: velocidade {}, temperatura {}".format(*escalas), flush=True)
        for altura in ALTURAS:
            pasta = os.path.join(temporario, "quadros_{}".format(altura))
            os.makedirs(pasta)
            for indice in range(1, quadros + 1):
                caminho = os.path.join(temporario, "{}_{:03d}.npz".format(altura, indice))
                with np.load(caminho) as dados:
                    horario = (inicio + datetime.timedelta(seconds=indice * intervalo)).strftime(
                        "%d/%m/%Y %H:%M:%S")
                    desenha(dados["u"], dados["temperatura"], dados["mascara"], altura,
                            horario, vento, escalas,
                            os.path.join(pasta, "quadro_{:03d}.png".format(indice)))
                print("Plano {} m {}/{}".format(altura, indice, quadros), flush=True)
            nome = "vento_temperatura_z{}.mp4".format(str(altura).replace(".", "p"))
            videos.codifica(pasta, os.path.join(destino, nome), quadros)
    print("Videos de cortes gerados em " + destino, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("caso")
    parser.add_argument("destino")
    parser.add_argument("--intervalo", type=int, default=288)
    parser.add_argument("--quadros", type=int, default=300)
    args = parser.parse_args()
    executa(os.path.abspath(args.caso), os.path.abspath(args.destino),
            args.intervalo, args.quadros)


if __name__ == "__main__":
    main()
