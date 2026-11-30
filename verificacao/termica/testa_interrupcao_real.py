#!/usr/bin/env python3
"""Interrompe e retoma um caso descartavel, entre checkpoints CFD."""
import argparse
import json
import os
import re
import signal
import subprocess
import sys
import time


RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), "../.."))
SUPERVISOR = os.path.join(RAIZ, "execucao", "roda_transiente_termico.py")


def filhos(pid):
    caminho = "/proc/{}/task/{}/children".format(pid, pid)
    with open(caminho) as f:
        return [int(p) for p in f.read().split()]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("caso", help="caso transiente novo e descartavel")
    parser.add_argument("delta_t_s", type=float)
    args = parser.parse_args()
    if abs(args.delta_t_s - 0.1) > 1e-12:
        raise ValueError("teste requer delta_t_s 0.1")
    caso = os.path.abspath(args.caso)
    estado = os.path.join(caso, "termica_estado.json")
    marcador = os.path.join(caso, "termica_concluida.json")
    if os.path.exists(estado) or os.path.exists(marcador):
        raise ValueError("use um caso novo, sem estado ou marcador")
    sys.path.insert(0, os.path.join(RAIZ, "termica"))
    import checkpoint_transiente as cp
    with open(os.path.join(caso, "system", "controlDict")) as f:
        control = f.read()
    if not re.search(r"(?m)^\s*writeControl\s+timeStep\s*;", control) or not re.search(
            r"(?m)^\s*writeInterval\s+2(?:\.0)?\s*;", control):
        raise ValueError("teste requer writeControl timeStep e writeInterval 2")

    log = os.path.join(caso, "log_teste_interrupcao")
    with open(log, "w") as saida:
        processo = subprocess.Popen(
            [sys.executable, SUPERVISOR, caso, str(args.delta_t_s)],
            stdout=saida, stderr=subprocess.STDOUT)
        pids = []
        try:
            limite = time.monotonic() + 180
            while time.monotonic() < limite:
                if processo.poll() is not None:
                    raise RuntimeError("supervisor terminou antes da interrupcao")
                if os.path.isfile(estado):
                    with open(estado) as f:
                        dados = json.load(f)
                    if dados["passos"] >= 3:
                        pids = filhos(processo.pid)
                        if len(pids) != 2:
                            raise RuntimeError("esperados solver e callback ativos")
                        os.kill(processo.pid, signal.SIGTERM)
                        break
                time.sleep(0.05)
            else:
                raise RuntimeError("timeout esperando tres trocas")
            retorno = processo.wait(timeout=30)
            if retorno != 128 + signal.SIGTERM:
                raise AssertionError("codigo inesperado: {}".format(retorno))
            if any(os.path.exists("/proc/{}".format(pid)) for pid in pids):
                raise AssertionError("processos filhos sobreviveram")
            if os.path.exists(marcador):
                raise AssertionError("interrupcao produziu marcador de conclusao")
        finally:
            if processo.poll() is None:
                os.kill(processo.pid, signal.SIGTERM)
                processo.wait(timeout=30)

    checkpoint_path = os.path.join(caso, "0.2", cp.MARCADOR)
    if not os.path.isfile(checkpoint_path):
        raise AssertionError("checkpoint de 0.2 s nao publicado")
    if os.path.exists(os.path.join(caso, "0.1", cp.MARCADOR)) or os.path.exists(
            os.path.join(caso, "0.3", cp.MARCADOR)):
        raise AssertionError("checkpoint em passo nao gravado")
    tentativa = subprocess.run(
        [sys.executable, SUPERVISOR, caso, str(args.delta_t_s), "--retomar"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
    if tentativa.returncode != 0:
        raise AssertionError("retomada falhou:\n" + tentativa.stdout + tentativa.stderr)
    if "Retomando checkpoint conjunto em t=0.2" not in tentativa.stdout:
        raise AssertionError("checkpoint inesperado na retomada: " + tentativa.stdout)
    if not os.path.isfile(marcador):
        raise AssertionError("conclusao nao registrada apos retomada")
    with open(estado) as f:
        final = json.load(f)
    if final["passos"] <= dados["passos"]:
        raise AssertionError("estado termico nao avancou apos retomada")
    print("OK: SIGTERM apos {} trocas; filhos encerrados e retomada em 0.2 s".format(
        dados["passos"]))
    print("Estado final: {} passos, t={} s".format(final["passos"], final["tempo_s"]))
    print(tentativa.stderr, end="")
    print("log: " + log)
    return 0


if __name__ == "__main__":
    sys.exit(main())
