#!/usr/bin/env python3
"""Exercita checkpoints conjuntos, falhas parciais e supervisor serial."""
import fcntl
import json
import os
import signal
import subprocess
import sys
import tempfile
from argparse import Namespace
from unittest import mock

ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), "../.."))
sys.path.insert(0, os.path.join(ROOT, "execucao"))
import roda_transiente_termico as supervisor
import checkpoint_transiente as cp


def escreve(caminho, texto):
    with open(caminho, "w") as f:
        f.write(texto)


def rejeita(funcao):
    try:
        funcao()
    except (ValueError, OSError):
        return
    raise AssertionError("operacao insegura foi aceita")


class ProcessoSimulado:
    def __init__(self):
        self.terminado = False

    def poll(self):
        return 0 if self.terminado else None

    def terminate(self):
        self.terminado = True

    def wait(self, timeout=None):
        return 0


def cria_tempo(caso, nome):
    pasta = os.path.join(caso, nome)
    os.makedirs(os.path.join(pasta, "uniform"))
    for campo in cp.CAMPOS:
        conteudo = "campo\n"
        if campo == "uniform/time":
            conteudo = "value {};\nindex {};\n".format(nome, round(float(nome) / 0.1))
        if campo == "T":
            conteudo = ("boundaryField\n{\n    casa_A\n    {\n"
                        "        type externalCoupledTemperature;\n"
                        "        refValue uniform 300;\n"
                        "        refGradient uniform 0;\n"
                        "        valueFraction uniform 1;\n"
                        "        value uniform 300;\n    }\n}\n")
        escreve(os.path.join(pasta, campo), conteudo)


def estado(passo):
    return {"versao": 1, "tempo_s": passo * 0.1, "passos": passo,
            "estado_termico": {"A": {"temperatura_ar_interno_K": 300.0 + passo}}}


def main():
    with tempfile.TemporaryDirectory() as caso:
        for pasta in ("system", "constant", "comms/casasCoupled", "termica_trocas"):
            os.makedirs(os.path.join(caso, pasta))
        control = os.path.join(caso, "system", "controlDict")
        rad = os.path.join(caso, "constant", "radiationProperties")
        entrada = os.path.join(caso, "entrada.json")
        retorno = os.path.join(caso, "comms", "casasCoupled", "T.in")
        escreve(control, "application buoyantPimpleFoam;\n"
                "deltaT 0.1;\nwriteControl timeStep;\nwriteInterval 2;\n"
                "writeFormat ascii;\nwriteCompression off;\n"
                "startFrom startTime;\nendTime 1;\nfunctions\n{\n"
                "  calcFrequency 1;\n  writeControl writeTime;\n}\n")
        escreve(rad, "sunDirectionModel tracking;\nsunTrackingUpdateInterval 0.05;\n"
                "solverFreq 1;\n")
        escreve(entrada, "{}")
        escreve(retorno, "# Values: refValue refGrad valueFraction\n"
                "# Patch: casa_A\n301 0 1\n")
        identidade = cp.identidade(caso, entrada, 0.1, 0.2)
        blocos = [("casa_A", 1)]
        if cp.publica(caso, estado(1), retorno, blocos, {"casa_A": 301}, identidade):
            raise AssertionError("checkpoint sem tempo CFD")
        for nome, passo in (("0.2", 2), ("0.4", 4)):
            cria_tempo(caso, nome)
            if not cp.publica(caso, estado(passo), retorno, blocos,
                              {"casa_A": 301}, identidade):
                raise AssertionError("checkpoint nao publicado")
        cria_tempo(caso, "0.5")
        escreve(os.path.join(caso, "termica_trocas", "troca_0005.json"), "{}")
        escreve(os.path.join(caso, "termica_estado.json"), json.dumps(estado(5)))
        nome, dados, rejeitados = supervisor.valida_caso(caso, 0.1, entrada, True)
        if nome != "0.4" or len(rejeitados) != 1:
            raise AssertionError("nao selecionou ultimo checkpoint completo")
        rejeita(lambda: supervisor.valida_caso(caso, 0.1, entrada, True, 0.7))
        checkpoint_path = os.path.join(caso, "0.4", cp.MARCADOR)
        with open(checkpoint_path) as f:
            original = f.read()
        alterado = json.loads(original)
        alterado["estado"]["estado_termico"]["A"]["temperatura_ar_interno_K"] += 1
        escreve(checkpoint_path, json.dumps(alterado))
        if cp.seleciona(caso, identidade)[0] != "0.2":
            raise AssertionError("estado termico alterado nao foi rejeitado")
        escreve(checkpoint_path, original)
        arquivo = cp.prepara_retomada(caso, nome, dados)
        arquivo = supervisor.ajusta_inicio(caso, arquivo)
        with open(control) as f:
            if "startFrom latestTime;" not in f.read():
                raise AssertionError("startFrom nao seleciona o checkpoint")
        if cp.identidade(caso, entrada, 0.1, 0.2) != identidade:
            raise AssertionError("ajuste de startFrom mudou identidade do caso")
        if not os.path.isdir(os.path.join(arquivo, "0.5")) or not os.path.isfile(
                os.path.join(arquivo, "termica_trocas", "troca_0005.json")):
            raise AssertionError("dados posteriores nao foram preservados")
        with open(os.path.join(caso, "0.4", "T")) as f:
            campo = f.read()
        if "refValue uniform 301;" not in campo or "value uniform 300;" not in campo:
            raise AssertionError("retorno nao foi restaurado corretamente")
        cp.valida(caso, "0.4", identidade)
        with open(os.path.join(caso, "termica_estado.json")) as f:
            if json.load(f) != estado(4):
                raise AssertionError("estado do checkpoint nao foi restaurado")
        escreve(os.path.join(caso, "0.4", "termica_T.in"), "corrompido")
        if cp.seleciona(caso, identidade)[0] != "0.2":
            raise AssertionError("checkpoint corrupto nao foi ignorado")
        os.remove(os.path.join(caso, "0.2", "termica_T.retomada"))
        rejeita(lambda: cp.seleciona(caso, identidade))
        rejeita(lambda: cp.campo_retomada(campo, {"casa_inexistente": 300}))

        # Os filhos herdam o lock e devem ser encerrados apos o sinal.
        processos = [ProcessoSimulado(), ProcessoSimulado()]
        args = Namespace(caso=caso, delta_t_s=0.1, entrada=entrada,
                         retomar=True, relaxacao=0.2)

        def inicia(*args, **kwargs):
            processo = processos[inicia.contagem]
            inicia.contagem += 1
            if inicia.contagem == 2:
                supervisor.registra_interrupcao(signal.SIGTERM, None)
            return processo

        inicia.contagem = 0
        try:
            with mock.patch.object(supervisor, "valida_caso", return_value=None), \
                    mock.patch.object(supervisor.checkpoint, "prepara_retomada"), \
                    mock.patch.object(supervisor.shutil, "which", return_value="/solver"), \
                    mock.patch.object(supervisor.subprocess, "Popen", side_effect=inicia):
                args.retomar = False
                if supervisor.executa(args) != 128 + signal.SIGTERM:
                    raise AssertionError("interrupcao nao retornou erro")
            if not all(p.terminado for p in processos):
                raise AssertionError("processos filhos ficaram ativos")
        finally:
            supervisor.SINAL_INTERRUPCAO = None
        with open(os.path.join(caso, "comms", "termica_supervisor.lock"), "a+") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            rejeita(lambda: supervisor.executa(args))
        caminho_lock = os.path.join(caso, "comms", "termica_supervisor.lock")
        with open(caminho_lock, "a+") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            filho = subprocess.Popen(
                [sys.executable, "-c", "import time; time.sleep(30)"],
                pass_fds=(lock.fileno(),))
        try:
            rejeita(lambda: supervisor.executa(args))
        finally:
            filho.terminate()
            filho.wait(timeout=5)
        with open(caminho_lock, "a+") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        escreve(rad, "sunDirectionModel tracking;\nsunTrackingUpdateInterval 300;\n"
                "solverFreq 1;\n")
        identidade = cp.identidade(caso, entrada, 0.1, 0.2)
        cria_tempo(caso, "0.6")
        os.remove(os.path.join(caso, "0.6", "phi"))
        rejeita(lambda: cp.publica(caso, estado(6), retorno, blocos,
                                   {"casa_A": 301}, identidade))
        if os.path.exists(os.path.join(caso, "0.6", cp.MARCADOR)):
            raise AssertionError("checkpoint parcial foi publicado")
        escreve(os.path.join(caso, "0.6", "phi"), "campo\n")
        cp.publica(caso, estado(6), retorno, blocos, {"casa_A": 301}, identidade)
        rejeita(lambda: supervisor.valida_caso(caso, 0.1, entrada, True))
        cria_tempo(caso, "86400.1")
        escreve(os.path.join(caso, "86400.1", "uniform", "time"),
                "value 86400.100001;\nindex 864001;\n")
        if not cp.publica(caso, estado(864001), retorno, blocos,
                          {"casa_A": 301}, identidade):
            raise AssertionError("checkpoint de rodada longa nao publicado")
        cp.valida(caso, "86400.1", identidade)
    print("OK: checkpoints, corrupcao, retorno, arquivamento, lock e sinais")


if __name__ == "__main__":
    main()
