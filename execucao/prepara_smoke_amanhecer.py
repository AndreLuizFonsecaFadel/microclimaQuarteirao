#!/usr/bin/env python3
"""Prepara teste de 10 s do amanhecer com vento de 0,25 m/s."""
import argparse
import json
import os
import re
import subprocess

import prepara_amanhecer


def troca(caminho, padrao, novo, quantidade=None):
    with open(caminho) as arquivo:
        texto = arquivo.read()
    texto, encontrados = re.subn(padrao, novo, texto)
    if not encontrados or (quantidade is not None and encontrados != quantidade):
        raise ValueError("{}: {} ocorrencias de {}".format(caminho, encontrados, padrao))
    with open(caminho, "w") as arquivo:
        arquivo.write(texto)


def prepara(base, destino, temperatura_inicial_K=293.15,
            preserva_estado_inicial=False):
    prepara_amanhecer.prepara(base, destino, temperatura_inicial_K,
                              preserva_estado_inicial)
    if not preserva_estado_inicial:
        for campo in ("U", "k", "epsilon"):
            caminho = os.path.join(destino, "0", campo)
            troca(caminho, r"(\bUref\s+)0\.5;", r"\g<1>0.25;", 1)
        caminho = os.path.join(destino, "0", "U")
        troca(caminho, r"(\btau\s*\(\s*0\s+)0\.00083803(\s+0\s*\))",
              r"\g<1>0.0002095075\2", 1)
        troca(os.path.join(destino, "0", "k"),
              r"(?<=uniform )0\.00279344(?=\s*;)", "0.00069836")
        troca(os.path.join(destino, "0", "epsilon"),
              r"(?<=uniform )2\.43e-05(?=\s*;)", "3.0375e-06")
        caminho = os.path.join(destino, "system", "setExprFieldsDict")
        for antigo, novo in (("0.0289487767895", "0.01447438839475"),
                             ("0.00279343892536", "0.00069835973134"),
                             ("2.42599918826e-5", "3.032498985325e-6")):
            troca(caminho, re.escape(antigo), novo, 1)
    caminho = os.path.join(destino, "system", "controlDict")
    troca(caminho, r"(?m)^(\s*endTime\s+)[^;]+;", r"\g<1>10;", 1)
    troca(caminho, r"(?m)^(\s*deltaT\s+)[^;]+;", r"\g<1>0.5;", 1)
    troca(caminho, r"(?m)^(\s*writeInterval\s+)[^;]+;", r"\g<1>2;", 1)
    if not preserva_estado_inicial:
        caminho = os.path.join(destino, "caso_janelas.json")
        with open(caminho) as arquivo:
            contrato = json.load(arquivo)
        if contrato["vento"]["Uref_m_s"] != 0.5:
            raise ValueError("vento de referencia inicial inesperado")
        contrato["vento"]["Uref_m_s"] = 0.25
        with open(caminho, "w") as arquivo:
            json.dump(contrato, arquivo, indent=2, sort_keys=True)
            arquivo.write("\n")
    if not preserva_estado_inicial:
        subprocess.check_call(["setExprFields", "-case", destino])
        print("Smoke: 10 s, deltaT=0,5 s, vento sul 0,25 m/s a 10 m.")
    else:
        print("Smoke: controles adaptativos; estado de vento e turbulencia da base preservado.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base")
    parser.add_argument("destino")
    parser.add_argument("--temperatura-inicial", type=float, default=293.15)
    args = parser.parse_args()
    prepara(os.path.abspath(args.base), os.path.abspath(args.destino),
            args.temperatura_inicial)


if __name__ == "__main__":
    main()
