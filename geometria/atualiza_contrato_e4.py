#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pipeline obrigatorio para alterar o contrato parametrico E4.

Executa validacao, regenera o manifesto comum, roda os testes estruturais e
materializa a vista isometrica ParaView/OSMesa. Use este comando apos qualquer
mudanca em ``arquitetura_e4.json`` ou nos validadores do contrato; ele falha se
a imagem nao puder ser atualizada.
"""
from __future__ import print_function

import os
import subprocess
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
PVPYTHON_PADRAO = os.path.normpath(os.path.join(
    RAIZ, "..", "..", "paraview6", "bin", "pvpython"))


def executa(comando, ambiente=None):
    print("+ " + " ".join(comando))
    subprocess.check_call(comando, cwd=RAIZ, env=ambiente)


def main():
    pvpython = os.environ.get("PVPYTHON", PVPYTHON_PADRAO)
    if not os.path.isfile(pvpython) or not os.access(pvpython, os.X_OK):
        sys.exit("pvpython indisponivel: defina PVPYTHON ou instale o ParaView")
    executa([sys.executable, os.path.join(AQUI, "valida_arquitetura_e4.py")])
    executa([sys.executable, os.path.join(AQUI, "gera_manifesto_canonico.py")])
    executa([sys.executable, os.path.join(AQUI, "testa_arquitetura_e4.py")])
    ambiente = os.environ.copy()
    ambiente.pop("DISPLAY", None)
    executa([pvpython, "--opengl-window-backend=OSMesa",
             os.path.join(AQUI, "paraview_vista_arquitetura_e4.py")], ambiente)
    print("ok: contrato E4 e vista isometrica atualizados")


if __name__ == "__main__":
    main()
