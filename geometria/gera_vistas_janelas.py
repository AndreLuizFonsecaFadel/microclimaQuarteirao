#!/usr/bin/env pvpython
"""Renderiza duas vistas por casa dos patches exportados da malha E4."""
import os
import sys

from paraview.simple import CreateView, Delete, Render, SaveScreenshot, Show, STLReader, Text

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import gera_geometria as gg


def texto(view, conteudo, posicao, tamanho):
    fonte = Text(Text=conteudo)
    rep = Show(fonte, view)
    rep.FontFamily = "File"
    rep.FontFile = "/usr/share/fonts/dejavu/DejaVuSans.ttf"
    rep.FontSize = tamanho
    rep.Color = [0.08, 0.08, 0.08]
    rep.WindowLocation = "Any Location"
    rep.Position = posicao
    return fonte


def renderiza(superficies, destino, nome, casa, lado):
    view = CreateView("RenderView")
    view.ViewSize = [1400, 900]
    view.Background = [1.0, 1.0, 1.0]
    view.UseColorPaletteForBackground = 0
    view.OrientationAxesVisibility = 1
    fontes = []
    prefixo = "casa_{}_".format(nome)
    for arquivo in sorted(os.listdir(superficies)):
        if not arquivo.startswith(prefixo) or not arquivo.endswith(".stl"):
            continue
        fonte = STLReader(FileNames=[os.path.join(superficies, arquivo)])
        fontes.append(fonte)
        rep = Show(fonte, view)
        rep.Representation = "Surface With Edges" if "_janela_" in arquivo else "Surface"
        rep.ColorArrayName = [None, ""]
        cor = ([0.10, 0.48, 0.78] if "_janela_" in arquivo else
               [0.70, 0.27, 0.15] if "_telhado" in arquivo else
               [0.66, 0.66, 0.66] if "_laje_cobertura" in arquivo else
               [0.86, 0.82, 0.74])
        rep.DiffuseColor = cor
        rep.AmbientColor = cor
        rep.EdgeColor = [0.02, 0.13, 0.25]
        rep.LineWidth = 2.0
        rep.Ambient = 0.45
        rep.Diffuse = 0.65
    fontes.append(texto(view, "Casa {} - janelas: patches da malha E4 (1 m)".format(nome),
                        [0.035, 0.94], 22))
    fontes.append(texto(view, "Azul: janelas | Bege: paredes | duas vistas opostas",
                        [0.035, 0.895], 16))
    fontes.append(texto(view, "Proposta sem fonte: 2,0 x 1,0 m; peitoril 1,0 m por pavimento",
                        [0.035, 0.045], 15))
    centro = [(casa["x0"] + casa["x1"]) / 2.0,
              (casa["ya"] + casa["yb"]) / 2.0, casa["h"] / 2.0]
    view.CameraParallelProjection = 1
    Render(view)
    view.CameraFocalPoint = centro
    view.CameraPosition = [centro[0] + lado * 35, centro[1] + lado * 45,
                           centro[2] + 28]
    view.CameraViewUp = [0, 0, 1]
    view.CameraParallelScale = 10.0 if nome != "C" else 11.0
    Render(view)
    caminho = os.path.join(destino, "casa_{}_janelas_{}.png".format(
        nome, "nordeste" if lado > 0 else "sudoeste"))
    SaveScreenshot(caminho, view, ImageResolution=[1400, 900])
    print("gerado: " + caminho)
    Delete(view)
    for fonte in fontes:
        Delete(fonte)


def main():
    if len(sys.argv) != 3:
        raise ValueError("uso: gera_vistas_janelas.py CASO DESTINO_PNG")
    superficies = os.path.join(os.path.abspath(sys.argv[1]), "superficies")
    destino = os.path.abspath(sys.argv[2])
    os.makedirs(destino, exist_ok=True)
    p = gg.le_parametros()
    dim = gg.dimensoes(p)
    casas = gg.le_casas()
    for nome in "ABCD":
        casa = gg.casa_geometria(nome, casas[nome], p, dim)
        for lado in (1, -1):
            renderiza(superficies, destino, nome, casa, lado)


if __name__ == "__main__":
    main()
    sys.stdout.flush()
    os._exit(0)
