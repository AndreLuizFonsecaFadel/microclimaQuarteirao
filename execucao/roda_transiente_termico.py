#!/usr/bin/env python3
"""Supervisiona solver PIMPLE e callback Python D72 em uma execucao serial."""
import argparse
import fcntl
import hashlib
import json
import math
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time


RAIZ = os.path.normpath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(RAIZ, "termica"))
import external_coupled_python as acoplamento
import checkpoint_transiente as checkpoint

SINAL_INTERRUPCAO = None


def registra_interrupcao(numero, quadro):
    global SINAL_INTERRUPCAO
    SINAL_INTERRUPCAO = numero


def entrada(texto, chave):
    encontrados = re.findall(r"(?m)^\s*" + re.escape(chave) + r"\s+([^;]+);", texto)
    if len(encontrados) != 1:
        raise ValueError("entrada ausente ou ambigua: " + chave)
    return encontrados[0].strip()


def ultimo_tempo(caso):
    tempos = []
    for nome in os.listdir(caso):
        if not os.path.isdir(os.path.join(caso, nome)):
            continue
        try:
            t = float(nome)
        except ValueError:
            continue
        if math.isfinite(t) and t >= 0:
            tempos.append(t)
    if not tempos:
        raise ValueError("nenhum tempo CFD disponivel")
    return max(tempos)


def mesmo_tempo(a, b):
    return math.isfinite(a) and math.isfinite(b) and abs(a - b) <= 1e-8


def hash_entrada(caminho):
    with open(caminho, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def valida_caso(caso, delta_t_s, caminho_entrada, retomar, relaxacao=0.2):
    if not math.isfinite(relaxacao) or not 0.0 < relaxacao <= 1.0:
        raise ValueError("relaxacao deve estar em (0, 1]")
    caminho = os.path.join(caso, "system", "controlDict")
    with open(caminho) as f:
        control = f.read()
    principal = re.split(r"(?m)^\s*functions\s*\{", control, maxsplit=1)[0]
    if not re.search(r"(?m)^\s*application\s+buoyantPimpleFoam\s*;", control):
        raise ValueError("controlDict nao usa buoyantPimpleFoam")
    if not re.search(r"(?m)^\s*calcFrequency\s+1\s*;", control):
        raise ValueError("externalCoupled deve trocar a cada passo")
    with open(os.path.join(caso, "constant", "radiationProperties")) as f:
        radiation = f.read()
    if not re.search(r"(?m)^\s*sunDirectionModel\s+tracking\s*;", radiation):
        raise ValueError("radiationProperties nao usa Sol tracking")
    entrada_dt = re.search(r"(?m)^\s*deltaT\s+([^;]+);", principal)
    if entrada_dt is None or abs(float(entrada_dt.group(1)) - delta_t_s) > 1e-12:
        raise ValueError("delta-t-s difere do deltaT de controlDict")
    controle = entrada(principal, "writeControl")
    intervalo = float(entrada(principal, "writeInterval"))
    if (controle not in ("timeStep", "runTime", "adjustableRunTime") or
            not math.isfinite(intervalo) or intervalo <= 0 or
            (controle == "timeStep" and not intervalo.is_integer())):
        raise ValueError("writeControl/writeInterval nao suportado")
    if controle == "adjustableRunTime":
        multiplo = intervalo / delta_t_s
        if abs(multiplo - round(multiplo)) > 1e-9:
            raise ValueError("adjustableRunTime requer intervalo multiplo de deltaT fixo")
    if entrada(principal, "writeFormat") != "ascii" or entrada(principal, "writeCompression") != "off":
        raise ValueError("checkpoint requer writeFormat ascii e writeCompression off")
    purge = re.findall(r"(?m)^\s*purgeWrite\s+([^;]+);", principal)
    if purge and (len(purge) != 1 or float(purge[0]) != 0):
        raise ValueError("checkpoint requer purgeWrite 0")
    if re.search(r"(?m)^\s*adjustTimeStep\s+(yes|true|on|1)\s*;", principal):
        raise ValueError("piloto requer deltaT fixo")
    estado_path = os.path.join(caso, "termica_estado.json")
    marcador = os.path.join(caso, "termica_concluida.json")
    if not retomar:
        if entrada(principal, "startFrom") != "startTime" or float(entrada(principal, "startTime")) != 0:
            raise ValueError("nova rodada requer startFrom startTime e startTime 0")
        if os.path.exists(estado_path) or os.path.exists(marcador):
            raise ValueError("caso ja possui estado termico; use --retomar ou um caso novo")
        if any(t > 0 for t, nome in checkpoint.tempos(caso)):
            raise ValueError("caso novo contem tempos CFD anteriores")
        return
    if entrada(principal, "startFrom") not in ("startTime", "latestTime"):
        raise ValueError("--retomar requer startFrom startTime ou latestTime")
    identidade = checkpoint.identidade(caso, caminho_entrada, delta_t_s, relaxacao)
    nome, dados, rejeitados = checkpoint.seleciona(caso, identidade)
    t = float(nome)
    intervalo_solar = float(entrada(radiation, "sunTrackingUpdateInterval"))
    fim = float(entrada(principal, "endTime"))
    if (entrada(radiation, "solverFreq") != "1" or
            not 0 < intervalo_solar <= delta_t_s / 2 or
            not math.isfinite(fim) or fim <= t):
        raise ValueError("retomada recusada: checkpoint, entrada, tempo ou intervalo solar inconsistentes")
    return nome, dados, rejeitados


def termina(processo):
    if processo.poll() is None:
        processo.terminate()
        try:
            processo.wait(timeout=10)
        except subprocess.TimeoutExpired:
            processo.kill()
            processo.wait()


def ajusta_inicio(caso, arquivo):
    caminho = os.path.join(caso, "system", "controlDict")
    with open(caminho) as f:
        texto = f.read()
    principal = re.split(r"(?m)^\s*functions\s*\{", texto, maxsplit=1)[0]
    sufixo = texto[len(principal):]
    if entrada(principal, "startFrom") == "latestTime":
        return arquivo
    principal, numero = re.subn(
        r"(?m)^([ \t]*startFrom[ \t]+)[^;]+;",
        r"\g<1>latestTime;", principal)
    if numero != 1:
        raise ValueError("startFrom ambiguo no controlDict")
    if arquivo is None:
        arquivo = tempfile.mkdtemp(prefix="termica_retomada_arquivo_", dir=caso)
    checkpoint.grava_atomico(
        os.path.join(arquivo, "controlDict.antes_retomada"), texto.encode("utf-8"))
    acoplamento.grava_atomico(caminho, principal + sufixo)
    return arquivo


def executa_com_lock(args, arquivo_lock):
    caso = os.path.abspath(args.caso)
    entrada_local = os.path.join(caso, "caso_janelas.json")
    caminho_entrada = os.path.abspath(args.entrada or (
        entrada_local if os.path.isfile(entrada_local) else os.path.join(
            RAIZ, "termica", "caso_permanente_15h.json")))
    retomada = valida_caso(caso, args.delta_t_s, caminho_entrada, args.retomar,
                          args.relaxacao)
    if SINAL_INTERRUPCAO is not None:
        return 128 + SINAL_INTERRUPCAO
    solver = shutil.which("buoyantPimpleFoam")
    if solver is None:
        raise RuntimeError("buoyantPimpleFoam nao encontrado; ative o v2606")
    python = os.path.join(RAIZ, "termica", "external_coupled_python.py")
    if args.retomar:
        sys.stderr.write(
            "AVISO: retomada experimental; continuidade CFD nao validada. "
            "Nao usar para producao.\n")
        nome, dados, rejeitados = retomada
        for rejeitado in rejeitados:
            sys.stderr.write("AVISO: tempo posterior nao aproveitado: " + rejeitado + "\n")
        arquivo = checkpoint.prepara_retomada(caso, nome, dados)
        arquivo = ajusta_inicio(caso, arquivo)
        if arquivo:
            sys.stderr.write("Tempos e estados posteriores arquivados em " + arquivo + "\n")
        print("Retomando checkpoint conjunto em t={} s".format(nome))
        acoplamento.grava_atomico(os.path.join(caso, "comms", "OpenFOAM.lock"),
                                  "status=openfoam\n")
    callback = None
    solver_proc = None
    try:
        callback = subprocess.Popen([
            sys.executable, "-u", python, caso,
            "--entrada-base", caminho_entrada,
            "--diretorio-resultados", os.path.join(caso, "termica_trocas"),
            "--estado-transiente", os.path.join(caso, "termica_estado.json"),
            "--transiente", "--delta-t-s", str(args.delta_t_s),
            "--relaxacao", str(args.relaxacao),
            "--timeout", "250", "--checkpoints"
        ], pass_fds=(arquivo_lock.fileno(),))
        solver_proc = subprocess.Popen([solver, "-case", caso],
                                      pass_fds=(arquivo_lock.fileno(),))
        while True:
            if SINAL_INTERRUPCAO is not None:
                sys.stderr.write(
                    "ERRO: execucao interrompida pelo sinal {}; "
                    "checkpoint anterior permanece disponivel.\n".format(SINAL_INTERRUPCAO))
                return 128 + SINAL_INTERRUPCAO
            status_callback = callback.poll()
            status_solver = solver_proc.poll()
            if status_callback not in (None, 0):
                return status_callback
            if status_solver not in (None, 0):
                return status_solver
            if status_callback == 0 and status_solver == 0:
                with open(os.path.join(caso, "termica_estado.json")) as f:
                    estado = json.load(f)
                tempos_com_checkpoint = [
                    nome for t, nome in checkpoint.tempos(caso)
                    if os.path.isfile(os.path.join(caso, nome, checkpoint.MARCADOR))]
                ultimo_checkpoint = None
                if tempos_com_checkpoint:
                    identidade = checkpoint.identidade(
                        caso, caminho_entrada, args.delta_t_s, args.relaxacao)
                    ultimo_checkpoint, dados, rejeitados = checkpoint.seleciona(
                        caso, identidade)
                    if rejeitados:
                        raise ValueError("tempo posterior sem checkpoint valido: " +
                                         "; ".join(rejeitados))
                else:
                    sys.stderr.write("AVISO: rodada terminou sem checkpoint conjunto.\n")
                acoplamento.grava_json(os.path.join(caso, "termica_concluida.json"), {
                    "tempo_s": estado["tempo_s"], "passos": estado["passos"],
                    "ultimo_checkpoint": ultimo_checkpoint,
                    "delta_t_s": args.delta_t_s,
                    "relaxacao": args.relaxacao,
                    "entrada_sha256": hash_entrada(caminho_entrada),
                    "radiacao_sha256": hash_entrada(
                        os.path.join(caso, "constant", "radiationProperties"))})
                return 0
            time.sleep(0.1)
    finally:
        if solver_proc is not None:
            termina(solver_proc)
        if callback is not None:
            termina(callback)


def executa(args):
    caminho = os.path.join(os.path.abspath(args.caso), "comms",
                           "termica_supervisor.lock")
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, "a+") as arquivo_lock:
        try:
            fcntl.flock(arquivo_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError("caso ainda esta em uso por supervisor, solver ou callback")
        return executa_com_lock(args, arquivo_lock)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("caso")
    parser.add_argument("delta_t_s", type=float)
    parser.add_argument("entrada", nargs="?")
    parser.add_argument("--retomar", action="store_true")
    parser.add_argument("--relaxacao", type=float, default=0.2)
    args = parser.parse_args()
    if not math.isfinite(args.delta_t_s) or args.delta_t_s <= 0.0:
        parser.error("delta_t_s deve ser finito e positivo")
    if not math.isfinite(args.relaxacao) or not 0.0 < args.relaxacao <= 1.0:
        parser.error("--relaxacao deve estar em (0, 1]")
    anteriores = {}
    for sinal in (signal.SIGINT, signal.SIGTERM):
        anteriores[sinal] = signal.signal(sinal, registra_interrupcao)
    try:
        return executa(args)
    except (IOError, OSError, RuntimeError, ValueError) as erro:
        sys.stderr.write("ERRO: {}\n".format(erro))
        return 1
    finally:
        for sinal, anterior in anteriores.items():
            signal.signal(sinal, anterior)


if __name__ == "__main__":
    sys.exit(main())
