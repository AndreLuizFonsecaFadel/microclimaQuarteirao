#!/usr/bin/env python3
"""Gera videos de superficies e grafico interno de uma rodada decomposta."""
import argparse
import datetime
import json
import math
import os
import subprocess
import tempfile

import gera_vistas_termicas_paralelas as vistas


def codifica(pasta, destino, quadros):
    subprocess.check_call([
        "ffmpeg", "-nostdin", "-v", "warning", "-n", "-framerate", "2",
        "-start_number", "1", "-i", os.path.join(pasta, "quadro_%03d.png"),
        "-frames:v", str(quadros), "-c:v", "libx264", "-threads", "1",
        "-pix_fmt", "yuv420p",
        destino])
    saida = subprocess.check_output([
        "ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0",
        "-show_entries", "stream=nb_read_frames", "-of", "json", destino])
    streams = json.loads(saida.decode("utf-8"))["streams"]
    if len(streams) != 1 or int(streams[0]["nb_read_frames"]) != quadros:
        raise ValueError("numero incorreto de quadros em " + destino)


def executa(caso, destino, intervalo, quadros):
    if intervalo <= 0 or quadros <= 0:
        raise ValueError("intervalo e numero de quadros devem ser positivos")
    if os.path.exists(destino):
        raise ValueError("destino ja existe: " + destino)
    with open(os.path.join(caso, "caso_janelas.json")) as arquivo:
        instante = json.load(arquivo)["instante"]
    vento = vistas.vento_referencia(caso)
    inicio = datetime.datetime.strptime(
        instante["data"] + " " + instante["hora_local"], "%Y-%m-%d %H:%M:%S")
    minimo, maximo, solar = float("inf"), float("-inf"), 0.0
    for indice in range(1, quadros + 1):
        faces = vistas.le_superficies(caso, str(indice * intervalo))
        minimo = min(minimo, *(f[2] for f in faces))
        maximo = max(maximo, *(f[2] for f in faces))
        solar = max(solar, *(f[3] for f in faces))
    vmin = math.floor(minimo * 10) / 10.0
    vmax = math.ceil(maximo * 10) / 10.0
    if vmin == vmax:
        vmin, vmax = vmin - 0.1, vmax + 0.1
    escalas = {"temperatura": (vmin, vmax), "solar": (0.0, max(1.0, solar))}
    os.makedirs(destino)
    with tempfile.TemporaryDirectory(prefix="quadros_", dir=destino) as temporario:
        for grandeza in ("temperatura", "solar"):
            pasta = os.path.join(temporario, grandeza)
            os.makedirs(pasta)
            for indice in range(1, quadros + 1):
                tempo = indice * intervalo
                faces = vistas.le_superficies(caso, str(tempo))
                horario = (inicio + datetime.timedelta(seconds=tempo)).strftime(
                    "%d/%m/%Y %H:%M:%S")
                vistas.desenha(faces, grandeza, horario,
                               os.path.join(pasta, "quadro_{:03d}.png".format(indice)),
                               escalas[grandeza], vento)
                print("{} {}/{}".format(grandeza, indice, quadros), flush=True)
            codifica(pasta, os.path.join(destino, grandeza + ".mp4"), quadros)
    fim = intervalo * quadros
    horario = (inicio + datetime.timedelta(seconds=fim)).strftime("%d/%m/%Y %H:%M:%S")
    vistas.desenha_temperaturas_internas(
        caso, fim, horario, os.path.join(destino, "temperaturas_internas.png"), faces)
    print("Videos e grafico gerados em " + destino)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("caso")
    parser.add_argument("destino")
    parser.add_argument("--intervalo", type=int, default=288)
    parser.add_argument("--quadros", type=int, default=50)
    args = parser.parse_args()
    executa(os.path.abspath(args.caso), os.path.abspath(args.destino),
            args.intervalo, args.quadros)


if __name__ == "__main__":
    main()
