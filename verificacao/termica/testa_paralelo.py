#!/usr/bin/env python3
"""Teste da supervisao do ensaio transiente paralelo."""
import json
import os
import sys
import tempfile
from unittest import mock

ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), "../.."))
sys.path.insert(0, os.path.join(ROOT, "execucao"))
import roda_transiente_termico_paralelo as paralelo


class Processo:
    def __init__(self, status):
        self.status = status
        self.encerrado = False

    def poll(self):
        return self.status if not self.encerrado else 0

    def terminate(self):
        self.encerrado = True

    def wait(self, timeout=None):
        return 0


def escreve(caminho, texto):
    with open(caminho, "w") as f:
        f.write(texto)


def main():
    with tempfile.TemporaryDirectory() as caso:
        for pasta in ("system", "comms", "processor0/0", "processor1/0",
                      "processor0/0.2", "processor1/0.2"):
            os.makedirs(os.path.join(caso, pasta))
        escreve(os.path.join(caso, "caso_janelas.json"),
                json.dumps({"temperatura_ceu_K": 293.15}))
        escreve(os.path.join(caso, "system", "controlDict"), "endTime 0.2;\n")
        escreve(os.path.join(caso, "termica_estado.json"),
                json.dumps({"tempo_s": 0.2, "passos": 2}))
        for i in range(2):
            for t in ("0", "0.2"):
                escreve(os.path.join(caso, "processor{}".format(i), t, "T"), "T")
        processos = [Processo(0), Processo(0)]
        comandos = []

        def inicia(comando, **kwargs):
            comandos.append(comando)
            return processos[len(comandos) - 1]

        with mock.patch.object(paralelo.serial, "valida_caso"), \
                mock.patch.object(paralelo.serial.checkpoint, "tempos",
                                  return_value=[(0.0, "0"), (0.2, "0.2")]), \
                mock.patch.object(paralelo.shutil, "which", side_effect=lambda nome: nome), \
                mock.patch.object(paralelo.subprocess, "Popen", side_effect=inicia):
            # A decomposicao deve estar limpa antes de iniciar.
            try:
                paralelo.executa(caso, 0.1, 2)
            except ValueError as erro:
                if "tempos anteriores" not in str(erro):
                    raise
            else:
                raise AssertionError("decomposicao contaminada foi aceita")
        chamadas = 0

        def tempos(pasta):
            nonlocal chamadas
            chamadas += 1
            return [(0.0, "0")] if chamadas <= 2 else [(0.0, "0"), (0.2, "0.2")]

        with mock.patch.object(paralelo.serial, "valida_caso"), \
                mock.patch.object(paralelo.serial.checkpoint, "tempos", side_effect=tempos), \
                mock.patch.object(paralelo.shutil, "which", side_effect=lambda nome: nome), \
                mock.patch.object(paralelo.subprocess, "Popen", side_effect=inicia):
            if paralelo.executa(caso, 0.1, 2) != 0:
                raise AssertionError("execucao paralela nao terminou")
        if "--checkpoints" in comandos[0] or comandos[1][-1] != "-parallel":
            raise AssertionError("contrato paralelo incorreto")
        i = comandos[0].index("--temperatura-ceu-K")
        if float(comandos[0][i + 1]) != 293.15:
            raise AssertionError("temperatura do ceu nao chegou ao callback")
        with open(os.path.join(caso, "termica_concluida.json")) as f:
            resultado = json.load(f)
        if resultado["processos"] != 2 or resultado["ultimo_checkpoint"] is not None:
            raise AssertionError("marcador omite limitacao de checkpoint")
        escreve(os.path.join(caso, "caso_janelas.json"),
                json.dumps({"temperatura_ceu_K": -1}))
        try:
            paralelo.executa(caso, 0.1, 2)
        except ValueError as erro:
            if "temperatura_ceu_K" not in str(erro):
                raise
        else:
            raise AssertionError("temperatura do ceu invalida foi aceita")
    print("OK: decomposicao limpa, comando MPI e limites de checkpoint")


if __name__ == "__main__":
    main()
