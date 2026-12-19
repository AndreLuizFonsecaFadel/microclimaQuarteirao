#!/usr/bin/env python3
"""Testa verificacao da sincronizacao entre CFD e callback."""
import os
import math
import re
import sys
import tempfile
from unittest import mock

RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), "../.."))
sys.path.insert(0, os.path.join(RAIZ, "termica"))
import tempo_adaptativo
import external_coupled_adaptativo
sys.path.insert(0, os.path.join(RAIZ, "execucao"))
import prepara_smoke_adaptativo
import prepara_quadrantes_adaptativo


def main():
    with tempfile.TemporaryDirectory() as pasta:
        caminho = os.path.join(pasta, "tempo")
        lock = os.path.join(pasta, "OpenFOAM.lock")
        le_status = external_coupled_adaptativo.status_lock
        if le_status(lock) is not None:
            raise AssertionError("lock ausente nao sinalizou troca")
        with open(lock, "w") as arquivo:
            arquivo.write("status=done\n")
        if le_status(lock) != "status=done":
            raise AssertionError("estado do lock nao foi lido")
        with mock.patch("builtins.open", side_effect=FileNotFoundError(lock)):
            if le_status(lock) is not None:
                raise AssertionError("lock removido durante leitura nao sinalizou troca")
        with mock.patch("builtins.open", side_effect=PermissionError(lock)):
            try:
                le_status(lock)
            except PermissionError:
                pass
            else:
                raise AssertionError("erro de permissao foi ocultado")
        try:
            le_status(os.path.join(pasta, "comms-ausente", "OpenFOAM.lock"))
        except FileNotFoundError:
            pass
        else:
            raise AssertionError("diretorio de comunicacao ausente foi ocultado")
        for texto, indice, anterior, valido in (
                ("1 0.5 0.5", 0, 0.0, True),
                ("2 0.8 0.3", 1, 0.5, True),
                ("1 0.5 0.5", 1, 0.5, False),
                ("3 0.8 0.3", 1, 0.5, False),
                ("2 0.8 0.5", 1, 0.5, False),
                ("2 nan 0.3", 1, 0.5, False),
                ("2 0.8", 1, 0.5, False)):
            with open(caminho, "w") as arquivo:
                arquivo.write(texto)
            try:
                tempo_adaptativo.le_passo(caminho, indice, anterior)
            except ValueError:
                if valido:
                    raise
            else:
                if not valido:
                    raise AssertionError("aceitou tempo invalido: " + texto)
        for texto, indice, anterior, valido, esperado in (
                ("1 0.1 0.1", 0, 0.0, True, 0.1),
                ("101 20.1 0.2", 1, 0.1, True, 20.0),
                ("151 30.1 0.2", 101, 20.1, True, 10.0),
                ("202 40.1 0.2", 101, 20.1, False, None),
                ("101 20.1 30", 1, 0.1, False, None)):
            with open(caminho, "w") as arquivo:
                arquivo.write(texto)
            try:
                _, _, delta = tempo_adaptativo.le_troca_esparsa(
                    caminho, indice, anterior, 100)
            except ValueError:
                if valido:
                    raise
            else:
                if not valido or not math.isclose(delta, esperado):
                    raise AssertionError("delta esparso incorreto: " + texto)
        destino = os.path.join(pasta, "caso")
        def prepara_base(base, caso, temperatura_inicial, preserva_estado=False):
            os.makedirs(os.path.join(caso, "system"))
            with open(os.path.join(caso, "system", "controlDict"), "w") as f:
                f.write("endTime 10;\ndeltaT 0.5;\nwriteControl timeStep;\n"
                        "writeInterval 2;\nfunctions\n{\n}\n")
        with mock.patch.object(prepara_smoke_adaptativo.prepara_smoke_amanhecer,
                               "prepara", side_effect=prepara_base):
            prepara_smoke_adaptativo.prepara("base", destino, 0.1, 0.2, 14400, 50)
        with open(os.path.join(destino, "system", "controlDict")) as f:
            controle = f.read()
        for campo in ("endTime 14400;", "writeControl adjustableRunTime;",
                      "writeInterval 288;", "deltaT 0.1;", "maxDeltaT 0.2;"):
            if campo not in controle:
                raise AssertionError("configuracao ausente: " + campo)
        os.makedirs(os.path.join(destino, "0"))
        os.makedirs(os.path.join(destino, "constant"))
        for nome, texto in (
                ("constant/g", "value (0 0 -9.81);"),
                ("constant/thermophysicalProperties",
                 "equationOfState perfectGas; molWeight 28.966; pRef 101325;"),
                ("0/T", "internalField uniform 293.15;"),
                ("0/p", "internalField uniform 101325;"),
                ("0/p_rgh", "norte { type prghPressure; p uniform 101325;"
                 " value uniform 101325; }")):
            with open(os.path.join(destino, nome), "w") as f:
                f.write(texto)
        with mock.patch.object(prepara_smoke_adaptativo.subprocess, "check_call") as chamada:
            prepara_smoke_adaptativo.prepara_pressao_hidrostatica(destino)
            if chamada.call_count != 2:
                raise AssertionError("nao preparou pressao inicial e contorno")
            inicial, contorno = [c[0][0] for c in chamada.call_args_list]
            if inicial[0] != "setExprFields" or "-field" not in inicial:
                raise AssertionError("pressao inicial nao foi preparada")
            if contorno[0] != "foamDictionary" or "exprFixedValue" not in contorno[-1]:
                raise AssertionError("contorno hidrostatico nao foi preparado")
        with open(os.path.join(destino, "0", "T"), "w") as f:
            f.write("internalField uniform 300;")
        try:
            prepara_smoke_adaptativo.prepara_pressao_hidrostatica(destino)
        except ValueError:
            pass
        else:
            raise AssertionError("aceitou temperatura inicial incompativel")
        destino_quadrantes = os.path.join(pasta, "quadrantes")

        def prepara_quadrantes_base(base, caso, delta, maximo, duracao,
                                    gravacoes, hidrostatico, temperatura_inicial,
                                    preserva_estado=False):
            os.makedirs(os.path.join(caso, "system"))
            with open(os.path.join(caso, "system", "controlDict"), "w") as f:
                f.write("endTime {};\ndeltaT {};\nmaxDeltaT {:.17g};\n"
                        "writeControl adjustableRunTime;\nwriteInterval {};\n"
                        "functions\n{{\n}}\n".format(
                            duracao, delta, maximo, duracao / gravacoes))

        with mock.patch.object(prepara_quadrantes_adaptativo.prepara_smoke_adaptativo,
                               "prepara", side_effect=prepara_quadrantes_base), \
             mock.patch.object(prepara_quadrantes_adaptativo.gera_quadrantes,
                               "gera", return_value={"quadrantes": {}}), \
             mock.patch.object(sys, "argv",
                               ["prepara_quadrantes_adaptativo.py", "base",
                                destino_quadrantes]):
            prepara_quadrantes_adaptativo.main()
        with open(os.path.join(destino_quadrantes, "system", "controlDict")) as f:
            controle = f.read()
        for campo, esperado in (("endTime", 86400), ("periodo", 1800),
                                ("tetoInicial", 0.2), ("fator", 1.1),
                                ("maxDeltaT", 0.2 * 1.1 ** 47),
                                ("writeInterval", 288),
                                ("intervaloEscrita", 288)):
            match = re.search(r"(?m)^\s*" + campo + r"\s+([^;]+);", controle)
            if not match or not math.isclose(float(match.group(1)), esperado,
                                             rel_tol=1e-14):
                raise AssertionError("configuracao incorreta: " + campo)
        if "writeControl runTime;" not in controle:
            raise AssertionError("gravacao nao usa runTime")
        destino_sem_hidro = os.path.join(pasta, "quadrantes-sem-hidro")
        with mock.patch.object(prepara_quadrantes_adaptativo.prepara_smoke_adaptativo,
                               "prepara", side_effect=prepara_quadrantes_base) as chamada, \
             mock.patch.object(prepara_quadrantes_adaptativo.gera_quadrantes,
                               "gera", return_value={"quadrantes": {}}), \
             mock.patch.object(sys, "argv",
                               ["prepara_quadrantes_adaptativo.py", "base",
                                destino_sem_hidro, "--sem-hidrostatico"]):
            prepara_quadrantes_adaptativo.main()
        if chamada.call_args[0][-3] is not False:
            raise AssertionError("--sem-hidrostatico nao chegou ao preparador")
    print("OK: tempo adaptativo monotono, sequencial e consistente com deltaT")


if __name__ == "__main__":
    main()
