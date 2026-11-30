#!/usr/bin/env python3
"""Supervisiona um ensaio transiente MPI e o callback termico serial."""
import argparse
import fcntl
import json
import math
import os
import shutil
import signal
import subprocess
import sys
import time

import roda_transiente_termico as serial


def executa(caso, delta_t, processos):
    caso = os.path.abspath(caso)
    if processos < 2 or not math.isfinite(delta_t) or delta_t <= 0:
        raise ValueError("use ao menos dois processos e deltaT positivo")
    entrada = os.path.join(caso, "caso_janelas.json")
    if not os.path.isfile(entrada):
        raise ValueError("caso paralelo requer contrato de janelas reais")
    with open(entrada) as arquivo:
        contrato = json.load(arquivo)
    temperatura_ceu = contrato.get("temperatura_ceu_K")
    if temperatura_ceu is not None and (
            isinstance(temperatura_ceu, bool) or
            not isinstance(temperatura_ceu, (int, float)) or
            not math.isfinite(temperatura_ceu) or temperatura_ceu <= 0):
        raise ValueError("temperatura_ceu_K deve ser positiva e finita")
    caminho_lock = os.path.join(caso, "comms", "termica_supervisor.lock")
    with open(caminho_lock, "a+") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError("caso ainda esta em uso")
        serial.valida_caso(caso, delta_t, entrada, False)
        for i in range(processos):
            pasta = os.path.join(caso, "processor{}".format(i))
            if not os.path.isfile(os.path.join(pasta, "0", "T")):
                raise ValueError("decomposicao incompleta: " + pasta)
            if any(t > 0 for t, nome in serial.checkpoint.tempos(pasta)):
                raise ValueError("processador contem tempos anteriores: " + pasta)
        if os.path.exists(os.path.join(caso, "processor{}".format(processos))):
            raise ValueError("numero de processadores excede o solicitado")
        solver = shutil.which("buoyantPimpleFoam")
        mpi = shutil.which("mpirun")
        if solver is None or mpi is None:
            raise RuntimeError("ative OpenFOAM v2606 e MPI antes de executar")
        print("AVISO: ensaio MPI sem checkpoint conjunto nem retomada paralela.",
              file=sys.stderr)
        callback = None
        solver_proc = None
        try:
            comando_callback = [
                sys.executable, "-u",
                os.path.join(serial.RAIZ, "termica", "external_coupled_python.py"),
                caso, "--entrada-base", entrada,
                "--diretorio-resultados", os.path.join(caso, "termica_trocas"),
                "--estado-transiente", os.path.join(caso, "termica_estado.json"),
                "--transiente", "--delta-t-s", str(delta_t), "--timeout", "300"
            ]
            if temperatura_ceu is not None:
                comando_callback += ["--temperatura-ceu-K", str(temperatura_ceu)]
            callback = subprocess.Popen(comando_callback, pass_fds=(lock.fileno(),))
            solver_proc = subprocess.Popen(
                [mpi, "-np", str(processos), solver, "-case", caso, "-parallel"],
                pass_fds=(lock.fileno(),))
            while True:
                if serial.SINAL_INTERRUPCAO is not None:
                    print("ERRO: ensaio interrompido; retomada paralela indisponivel.",
                          file=sys.stderr)
                    return 128 + serial.SINAL_INTERRUPCAO
                status_python = callback.poll()
                status_solver = solver_proc.poll()
                if status_python not in (None, 0):
                    return status_python
                if status_solver not in (None, 0):
                    return status_solver
                if status_python == 0 and status_solver == 0:
                    with open(os.path.join(caso, "termica_estado.json")) as f:
                        estado = json.load(f)
                    with open(os.path.join(caso, "system", "controlDict")) as f:
                        control = f.read()
                    principal = control.split("functions", 1)[0]
                    fim = float(serial.entrada(principal, "endTime"))
                    if (not math.isfinite(fim) or
                            abs(estado["tempo_s"] - fim) > delta_t * 1e-6 or
                            estado["passos"] != round(fim / delta_t)):
                        raise ValueError("estado final Python nao coincide com endTime")
                    for i in range(processos):
                        pasta = os.path.join(caso, "processor{}".format(i))
                        tempos = serial.checkpoint.tempos(pasta)
                        if not tempos or abs(tempos[-1][0] - fim) > delta_t * 1e-6:
                            raise ValueError("tempo final CFD ausente em " + pasta)
                        if not os.path.isfile(os.path.join(pasta, tempos[-1][1], "T")):
                            raise ValueError("temperatura final CFD ausente em " + pasta)
                    serial.acoplamento.grava_json(
                        os.path.join(caso, "termica_concluida.json"), {
                            "tempo_s": estado["tempo_s"], "passos": estado["passos"],
                            "delta_t_s": delta_t, "processos": processos,
                            "modo": "ensaio_mpi", "ultimo_checkpoint": None,
                            "retomada_paralela": "nao_suportada"})
                    return 0
                time.sleep(0.1)
        finally:
            if solver_proc is not None:
                serial.termina(solver_proc)
            if callback is not None:
                serial.termina(callback)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("caso")
    parser.add_argument("delta_t_s", type=float)
    parser.add_argument("processos", type=int)
    args = parser.parse_args()
    anteriores = {}
    for sinal in (signal.SIGINT, signal.SIGTERM):
        anteriores[sinal] = signal.signal(sinal, serial.registra_interrupcao)
    try:
        return executa(args.caso, args.delta_t_s, args.processos)
    except (OSError, RuntimeError, ValueError) as erro:
        print("ERRO: {}".format(erro), file=sys.stderr)
        return 1
    finally:
        for sinal, anterior in anteriores.items():
            signal.signal(sinal, anterior)


if __name__ == "__main__":
    sys.exit(main())
