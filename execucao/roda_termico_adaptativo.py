#!/usr/bin/env python3
"""Supervisiona ensaio MPI de passo adaptativo, sem retomada."""
import argparse
import fcntl
import json
import math
import os
import re
import shutil
import signal
import subprocess
import sys
import time

import roda_transiente_termico as serial


def caso_cpp(caso):
    """Caso convertido por microclimaQuarteiraoCpp/execucao/converte_caso_para_cpp.py."""
    return os.path.isfile(os.path.join(caso, "constant", "zonasTermicas.contrato"))


def valida_acoplamento_cpp(caso, control):
    frequencia = 1
    manifesto = os.path.join(caso, "vento_congelado.json")
    if os.path.isfile(manifesto):
        with open(manifesto) as arquivo:
            frequencia = json.load(arquivo).get("intervalo_trocas_passos", 1)
    bloco = re.search(r"zonasTermicas\s*\{(.*?)\n    \}", control, re.S)
    if not bloco:
        raise ValueError("bloco zonasTermicas ausente no controlDict")
    config = bloco.group(1)
    if (serial.entrada(config, "type") != "zonasTermicas"
            or "libmicroclimaZonas" not in config
            or re.search(r"(?m)^\s*calcFrequency\s+(?!\s*1\s*;)", config)):
        raise ValueError("configuracao do acoplamento C++ invalida")
    achado = re.search(r"(?m)^\s*intervaloPassos\s+(\d+)\s*;", config)
    if int(achado.group(1) if achado else 1) != frequencia:
        raise ValueError("intervaloPassos diferente do intervalo de trocas do caso")
    for resto in ("acoplamentoCasas", "tempoCfdAdaptativo"):
        if resto in control:
            raise ValueError("caso C++ ainda contem " + resto)


def valida_acoplamento_python(caso, control, congelado):
    frequencia = 1
    if congelado:
        with open(os.path.join(caso, "vento_congelado.json")) as arquivo:
            frequencia = json.load(arquivo).get("intervalo_trocas_passos", 1)
    if not isinstance(frequencia, int) or frequencia < 1:
        raise ValueError("intervalo de trocas invalido")
    bloco_acoplamento = re.search(
        r"acoplamentoCasas\s*\{(.*?)\n    \}", control, re.S)
    if not bloco_acoplamento:
        raise ValueError("configuracao do acoplamento ausente")
    config_acoplamento = bloco_acoplamento.group(1)
    if frequencia == 1:
        if not re.search(r"(?m)^\s*calcFrequency\s+1\s*;", config_acoplamento):
            raise ValueError("requer acoplamento a cada passo")
    elif (serial.entrada(config_acoplamento, "type") != "acoplamentoEsparso" or
          int(serial.entrada(config_acoplamento, "intervaloPassos")) != frequencia or
          "libmicroclimaAcoplamentoEsparso" not in config_acoplamento):
        raise ValueError("configuracao de acoplamento esparso inconsistente")
    if control.index("tempoCfdAdaptativo") >= control.index("acoplamentoCasas"):
        raise ValueError("publicacao de tempo deve preceder o acoplamento")


def valida(caso, retomar=False):
    with open(os.path.join(caso, "system", "controlDict")) as arquivo:
        control = arquivo.read()
    principal = control.split("functions", 1)[0]
    cpp = caso_cpp(caso)
    if retomar and not cpp:
        raise ValueError("retomada so existe no acoplamento C++")
    quadrantes = os.path.isfile(os.path.join(caso, "caso_quadrantes.json"))
    congelado = os.path.isfile(os.path.join(caso, "vento_congelado.json"))
    aplicacao = "chtMultiRegionFoam" if congelado else "buoyantPimpleFoam"
    if congelado:
        with open(os.path.join(caso, "system", "fvSolution")) as arquivo:
            solucao = arquivo.read()
        if not re.search(r"\bfrozenFlow\s+yes\s*;", solucao):
            raise ValueError("caso de vento congelado requer frozenFlow yes")
    entradas = {"application": aplicacao,
                "startFrom": "latestTime" if retomar else "startTime",
                "startTime": "0", "adjustTimeStep": "yes", "maxCo": "0.95",
                "writeControl": "runTime" if quadrantes else "adjustableRunTime",
                "writeFormat": "ascii",
                "writeCompression": "off"}
    for chave, esperado in entradas.items():
        if serial.entrada(principal, chave) != esperado:
            raise ValueError("configuracao adaptativa invalida: " + chave)
    if cpp:
        valida_acoplamento_cpp(caso, control)
    else:
        valida_acoplamento_python(caso, control, congelado)
    fim = float(serial.entrada(principal, "endTime"))
    delta = float(serial.entrada(principal, "deltaT"))
    max_delta = float(serial.entrada(principal, "maxDeltaT"))
    intervalo = float(serial.entrada(principal, "writeInterval"))
    if (not all(math.isfinite(x) for x in (fim, delta, max_delta, intervalo))
            or fim <= 0 or delta <= 0 or max_delta < delta or intervalo <= 0):
        raise ValueError("endTime, deltaT ou intervalo de escrita invalido")
    if quadrantes:
        bloco = re.search(r"limitePassoQuadrantes\s*\{([^{}]*)\}", control)
        if not bloco:
            raise ValueError("limitador de passo de quadrantes ausente")
        config = bloco.group(1)
        if (serial.entrada(config, "type") != "controlePasso" or
                "libmicroclimaControlePasso" not in config):
            raise ValueError("limitador de passo invalido")
        inicial = float(serial.entrada(config, "tetoInicial"))
        periodo = float(serial.entrada(config, "periodo"))
        fator = float(serial.entrada(config, "fator"))
        escrita = float(serial.entrada(config, "intervaloEscrita"))
        if (not all(math.isfinite(x) for x in (inicial, periodo, fator, escrita))
                or inicial <= 0 or periodo <= 0 or fator < 1
                or not math.isclose(escrita, intervalo, rel_tol=1e-12)
                or delta > inicial
                or max_delta < inicial * fator ** max(0, math.ceil(fim / periodo) - 1) - 1e-12):
            raise ValueError("parametros do limitador inconsistentes")
    if retomar:
        valida_retomada(caso, fim)
    else:
        if os.path.exists(os.path.join(caso, "termica_estado.json")):
            raise ValueError("estado anterior presente")
        if any(t > 0 for t, _ in serial.checkpoint.tempos(caso)):
            raise ValueError("caso contem tempos anteriores")
    return fim


def valida_retomada(caso, fim):
    """Estado das zonas e ultimo tempo de cada processor tem de coincidir."""
    caminho = os.path.join(caso, "termica_estado.json")
    if not os.path.isfile(caminho):
        raise ValueError("retomada sem termica_estado.json")
    with open(caminho) as arquivo:
        tempo = json.load(arquivo)["tempo_s"]
    if tempo >= fim:
        raise ValueError("endTime nao passa do tempo retomado")
    for i in range(8):
        pasta = os.path.join(caso, "processor{}".format(i))
        tempos = serial.checkpoint.tempos(pasta)
        if not tempos or not math.isclose(tempos[-1][0], tempo, abs_tol=1e-3):
            raise ValueError("ultimo tempo de %s difere do estado (t = %s s)" % (
                pasta, tempo))


def executa(caso, retomar=False):
    fim = valida(caso, retomar)
    cpp = caso_cpp(caso)
    os.makedirs(os.path.join(caso, "comms"), exist_ok=True)
    caminho_lock = os.path.join(caso, "comms", "termica_supervisor.lock")
    with open(caminho_lock, "a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for i in range(8):
            pasta = os.path.join(caso, "processor{}".format(i))
            if (not os.path.isfile(os.path.join(pasta, "0", "T")) or
                    (not retomar and any(
                        t > 0 for t, _ in serial.checkpoint.tempos(pasta)))):
                raise ValueError("decomposicao incompleta ou contaminada: " + pasta)
        aplicacao = ("chtMultiRegionFoam" if os.path.isfile(
            os.path.join(caso, "vento_congelado.json")) else "buoyantPimpleFoam")
        mpi, solver = shutil.which("mpirun"), shutil.which(aplicacao)
        if not mpi or not solver:
            raise RuntimeError("ative OpenFOAM v2606 e MPI")
        callback = solver_proc = None
        try:
            if not cpp:
                callback = subprocess.Popen(
                    [sys.executable, "-u", os.path.join(
                        serial.RAIZ, "termica", "external_coupled_adaptativo.py"),
                     caso],
                    pass_fds=(lock.fileno(),))
            solver_proc = subprocess.Popen(
                [mpi, "--bind-to", "none", "-np", "8", solver,
                 "-case", caso, "-parallel"],
                pass_fds=(lock.fileno(),))
            while True:
                if serial.SINAL_INTERRUPCAO is not None:
                    return 128 + serial.SINAL_INTERRUPCAO
                a = 0 if callback is None else callback.poll()
                b = solver_proc.poll()
                if a not in (None, 0):
                    return a
                if b not in (None, 0):
                    return b
                if a == 0 and b == 0:
                    with open(os.path.join(caso, "termica_estado.json")) as arquivo:
                        estado = json.load(arquivo)
                    if not math.isclose(estado["tempo_s"], fim, abs_tol=1e-8):
                        raise ValueError("tempo final Python diferente do solicitado")
                    for i in range(8):
                        pasta = os.path.join(caso, "processor{}".format(i))
                        tempos = serial.checkpoint.tempos(pasta)
                        if not tempos or not math.isclose(tempos[-1][0], fim, abs_tol=1e-8):
                            raise ValueError("tempo final CFD ausente: " + pasta)
                        if not os.path.isfile(os.path.join(pasta, tempos[-1][1], "T")):
                            raise ValueError("campo final T ausente: " + pasta)
                    serial.acoplamento.grava_json(
                        os.path.join(caso, "termica_concluida.json"),
                        {"tempo_s": estado["tempo_s"], "passos": estado["passos"],
                         "processos": 8,
                         "modo": ("ensaio_mpi_adaptativo_cpp" if cpp
                                  else "ensaio_mpi_adaptativo"),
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
    parser.add_argument("--validar", action="store_true")
    parser.add_argument("--retomar", action="store_true",
                        help="continua do ultimo tempo escrito (so acoplamento C++)")
    args = parser.parse_args()
    caso = os.path.abspath(args.caso)
    for sinal in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sinal, serial.registra_interrupcao)
    try:
        if args.validar:
            valida(caso, args.retomar)
            return 0
        return executa(caso, args.retomar)
    except (OSError, ValueError, RuntimeError) as erro:
        print("ERRO: {}".format(erro), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
