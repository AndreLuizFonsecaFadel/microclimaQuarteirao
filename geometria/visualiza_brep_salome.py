#!/usr/bin/env python3
"""Captura CAD, diretamente pelo visualizador GEOM do SALOME.

Uso (a partir da raiz do repositorio)::

  QT_QPA_PLATFORM=offscreen LIBGL_ALWAYS_SOFTWARE=1 \\
  /caminho/para/salome start -g geometria/visualiza_brep_salome.py

As variaveis ``SALOME_BREP`` e ``SALOME_PNG`` podem substituir, nesta ordem,
o BREP e o PNG padrao.  O script somente le o BREP: nao altera a geometria,
os grupos fisicos ou qualquer caso CFD.
"""

from __future__ import print_function

import os

import salome


RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))
BREP_PADRAO = os.path.join(
    RAIZ,
    "workspace",
    "alternativa_salome_tetra_D93",
    "geometria_d93_janelas_v2.brep",
)
PNG_PADRAO = os.path.join(
    RAIZ,
    "geometria",
    "figuras_salome",
    "E4_brep_cumeeira1m_isometrica_50.png",
)


def _salvar_vista(png):
    """Captura a area central do SALOME, que contem a vista CAD ativa."""
    from PyQt5.QtWidgets import QApplication
    import SalomePyQt

    desktop = SalomePyQt.SalomePyQt().getDesktop()
    QApplication.processEvents()

    # A area central exclui menus, arvore de estudo e console. Ela preserva
    # fundo, sombreamento e arestas do visualizador OCC do SALOME.
    alvo = desktop.centralWidget()
    if alvo is None:
        alvo = desktop
    imagem = alvo.grab()
    if imagem.isNull() or not imagem.save(png, "PNG"):
        raise RuntimeError("SALOME nao conseguiu gravar o PNG: " + png)


def main():
    brep = os.environ.get("SALOME_BREP", BREP_PADRAO)
    png = os.environ.get("SALOME_PNG", PNG_PADRAO)
    if not os.path.isfile(brep):
        raise RuntimeError("BREP inexistente: " + brep)

    salome.salome_init()
    import GEOM
    from salome.geom import geomBuilder

    geompy = geomBuilder.New()
    forma = geompy.ImportBREP(brep)
    numero_faces = geompy.NumberOfSubShapes(forma, geompy.ShapeType["FACE"])
    numero_solidos = geompy.NumberOfSubShapes(forma, geompy.ShapeType["SOLID"])
    print("BREP lido: {0}; solidos={1}; faces={2}".format(
        brep, numero_solidos, numero_faces
    ))

    if os.environ.get("SALOME_VALIDAR_APENAS") == "1":
        return

    if not salome.sg.hasDesktop():
        raise RuntimeError(
            "A importacao BREP foi validada, mas a captura PNG requer "
            "'salome start -g' com um backend Qt/OpenGL disponivel."
        )

    identificador = geompy.addToStudy(forma, "BREP D93 - cumeeira plana")
    gui = salome.ImportComponentGUI("GEOM")
    gui.createAndDisplayGO(identificador)
    gui.setDisplayMode(identificador, 1)  # sombreado; arestas CAD visiveis
    gui.setTransparency(identificador, 0.5)
    gui.setColor(identificador, 100, 145, 190)

    salome.sg.updateObjBrowser()
    salome.sg.FitAll()
    # Isometrica explicita: a camera fica fora da caixa envolvente, olhando
    # para sua origem. O zoom e ajustado antes por FitAll().
    caixa = geompy.BoundingBox(forma, True)
    centro_x = 0.5 * (caixa[0] + caixa[1])
    centro_y = 0.5 * (caixa[2] + caixa[3])
    centro_z = 0.5 * (caixa[4] + caixa[5])
    alcance = max(caixa[1] - caixa[0], caixa[3] - caixa[2], caixa[5] - caixa[4])
    distancia = 2.5 * alcance
    salome.sg.setCameraPosition(
        centro_x + distancia, centro_y - distancia, centro_z + distancia
    )
    salome.sg.setCameraFocalPoint(centro_x, centro_y, centro_z)
    salome.sg.setCameraViewUp(0.0, 0.0, 1.0)
    salome.sg.UpdateView()

    diretorio = os.path.dirname(png)
    if not os.path.isdir(diretorio):
        os.makedirs(diretorio)
    _salvar_vista(png)
    print("PNG SALOME gravado: " + png)


if __name__ == "__main__":
    main()
