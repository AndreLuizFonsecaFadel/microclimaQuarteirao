#!/usr/bin/env pvpython
# -*- coding: utf-8 -*-
"""Vistas isometricas da geometria dos cenarios, renderizadas no ParaView.

Substitui as figuras de matplotlib (gera_vistas.py, agora so referencia). Mesmos
cenarios, mesmos nomes de arquivo, mesmas janelas de recorte, mesmos angulos de
camera (elevacao 24, azimute -58; casas do lado sul 122) e mesmo conteudo:
cores por material, legenda com as areas medidas dos STL, rotulos vermelhos,
tracado do quarteirao e dos lotes, seta do vento, eixos em metros.

Diferencas inevitaveis em relacao ao matplotlib:
  - o ParaView ilumina por luz de camera (kit de luzes), nao por luz fixa;
  - a perspectiva do ParaView (30 graus) difere da do matplotlib 3.0; a
    distancia e calculada para o recorte caber no quadro, nao copiada de
    ax.dist;
  - eixos em metros pelo DataAxesGrid do ParaView (paredes do fundo e piso).

Tudo e lido dos STL gravados em constant/triSurface/ (rodar antes
gera_geometria.py). Rodar por gera_vistas_paraview.sh, que escolhe o ParaView 6
com OSMesa (CPU) e remove o DISPLAY herdado do SSH:

    ./geometria/gera_vistas_paraview.sh E0a E0b E1 E2 E3 E4 casa_A casa_B casa_C casa_D
"""

import builtins
import math
import os
import subprocess
import sys

from paraview.simple import (Box, Clip, CreateView, ProgrammableSource, Render,
                             SaveScreenshot, Show, STLReader, Text, Transform)
from vtkmodules.vtkRenderingCore import vtkCoordinate

# o pvpython sobrepoe sum/min/max do __main__ pelos de numpy_interface.algorithms,
# que quebram com escalares: usar sempre as versoes de builtins

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
from gera_geometria import (CASAS_POR_CENARIO, RAIZ, area_e_caixa, casa_geometria,  # noqa: E402
                            dimensoes, le_casas, le_parametros, le_stl)

DEST = os.path.join(AQUI, "figuras")
CENARIOS = ("E0a", "E0b", "E1", "E2", "E3", "E4")
LARGURA, ALTURA = 1430, 780

FONTE = "/usr/share/fonts/dejavu/DejaVuSans.ttf"
FONTE_NEGRITO = "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf"

COMPONENTES = {
    "terreno_grama": (u"terreno_grama (vegetacao baixa)", "#7fb069"),
    "rua_asfalto": (u"rua_asfalto", "#4a4a4a"),
    "calcada": (u"calcada", "#e0b27a"),
    "paredes": (u"paredes", "#efe3c8"),
    "telhado": (u"telhado", "#b5523b"),
    "laje": (u"laje de cobertura exposta", "#b8b8b8"),
    "garagem": (u"garagem (pavimento)", "#a8a8a8"),
    "piso": (u"piso (sob a casa, nao desenhado)", "#7a7a7a"),
}
ORDEM = ("terreno_grama", "calcada", "rua_asfalto")
ORDEM_CASA = ("paredes", "telhado", "laje", "garagem", "piso")
SOLO = ORDEM

VERMELHO = [0.85, 0.0, 0.0]
AZUL = [0.0, 0.0, 0.9]
CINZA = [0.25, 0.25, 0.25]
PRETO = [0.0, 0.0, 0.0]


def rgb(hexa):
    return [int(hexa[i:i + 2], 16) / 255.0 for i in (1, 3, 5)]


def tipo(mat):
    if mat.startswith("casa_"):
        return mat.split("_")[2]
    if mat.startswith("garagem_"):
        return "garagem"
    return mat


def letra(mat):
    return mat.split("_")[1]


def pasta_cenario(cenario):
    return os.path.join(RAIZ, "familias", "quarteirao", "cenarios", cenario,
                        "constant", "triSurface")


def le_cenario(cenario):
    """Todos os STL do cenario: {material: (caminho, area)}."""
    pasta = pasta_cenario(cenario)
    saida = {}
    if not os.path.isdir(pasta):
        return saida
    for nome in sorted(os.listdir(pasta)):
        if nome.endswith(".stl"):
            caminho = os.path.join(pasta, nome)
            saida[nome[:-4]] = (caminho, area_e_caixa(le_stl(caminho))[0])
    return saida


# ---------------------------------------------------------------- primitivas

def mostra_stl(view, caminho, cor, janela=None, elevacao=0.0):
    """STL na cor dada; 'elevacao' sobe a superficie (m) para nao brigar com o solo em z = 0."""
    fonte = STLReader(FileNames=[caminho])
    if janela:
        x0, x1, y0, y1 = janela
        fonte = Clip(Input=fonte)
        fonte.ClipType = "Box"
        fonte.ClipType.Position = [x0, y0, -1.0]
        fonte.ClipType.Length = [x1 - x0, y1 - y0, 2.0]
        fonte.Exact = 1
        fonte.Invert = 1
    if elevacao:
        fonte = Transform(Input=fonte)
        fonte.Transform = "Transform"
        fonte.Transform.Translate = [0.0, 0.0, elevacao]
    d = Show(fonte, view)
    d.Representation = "Surface"
    d.ColorArrayName = [None, ""]
    d.AmbientColor = cor
    d.DiffuseColor = cor
    d.Interpolation = "Flat"
    d.Specular = 0.0
    d.Ambient = 0.5
    d.Diffuse = 0.6
    return d


def tracejar(pontos, traco, vao):
    """Quebra uma poligonal em tracos de comprimento 'traco' separados por 'vao'."""
    segs = []
    for a, b in zip(pontos[:-1], pontos[1:]):
        comp = math.sqrt(builtins.sum((b[k] - a[k]) ** 2 for k in range(3)))
        t = 0.0
        while t < comp:
            t1 = builtins.min(t + traco, comp)
            segs.append((tuple(a[k] + (b[k] - a[k]) * t / comp for k in range(3)),
                         tuple(a[k] + (b[k] - a[k]) * t1 / comp for k in range(3))))
            t += traco + vao
    return segs


SCRIPT_SEGMENTOS = """
from vtkmodules.vtkCommonCore import vtkPoints
from vtkmodules.vtkCommonDataModel import vtkCellArray
pts = vtkPoints()
cel = vtkCellArray()
for a, b in SEGS:
    i = pts.InsertNextPoint(*a)
    j = pts.InsertNextPoint(*b)
    cel.InsertNextCell(2)
    cel.InsertCellPoint(i)
    cel.InsertCellPoint(j)
saida = self.GetPolyDataOutput()
saida.SetPoints(pts)
saida.SetLines(cel)
"""


def segmentos(view, segs, cor, largura):
    fonte = ProgrammableSource()
    fonte.Script = "SEGS = %r\n" % (list(segs),) + SCRIPT_SEGMENTOS
    d = Show(fonte, view)
    d.Representation = "Surface"
    d.ColorArrayName = [None, ""]
    d.AmbientColor = cor
    d.DiffuseColor = cor
    d.Ambient = 1.0
    d.Diffuse = 0.0
    d.LineWidth = largura
    d.RenderLinesAsTubes = 1
    return d


def retangulo(x0, x1, y0, y1, z):
    return [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z), (x0, y0, z)]


def linhas(view, pontos, cor, largura, traco=None, vao=None):
    if traco:
        segs = tracejar(pontos, traco, vao)
    else:
        segs = list(zip(pontos[:-1], pontos[1:]))
    return segmentos(view, segs, cor, largura)


def caixa_dominio(view, lim, cor=CINZA, largura=1.5, eixos=True, titulos=True):
    (x0, x1), (y0, y1), (z0, z1) = lim
    b = Box(XLength=x1 - x0, YLength=y1 - y0, ZLength=z1 - z0,
            Center=[0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1)])
    d = Show(b, view)
    d.Representation = "Outline"
    d.AmbientColor = cor
    d.DiffuseColor = cor
    d.LineWidth = largura
    if eixos:
        g = d.DataAxesGrid
        g.GridAxesVisibility = 1
        g.ShowGrid = 1
        g.ShowEdges = 1
        g.ShowTicks = 1
        g.CullFrontface = 1
        g.LabelUniqueEdgesOnly = 1
        g.GridColor = [0.7, 0.7, 0.7]
        for eixo, tit in (("X", u"x leste [m]"), ("Y", u"y norte [m]"), ("Z", u"z [m]")):
            setattr(g, eixo + "Title", tit)
            for sufixo, cor_t in (("Title", [0.0, 0.0, 0.0]), ("Label", [0.0, 0.0, 0.0])):
                setattr(g, eixo + sufixo + "Color", cor_t)
                setattr(g, eixo + sufixo + "FontFamily", "File")
                setattr(g, eixo + sufixo + "FontFile", FONTE)
                setattr(g, eixo + sufixo + "FontSize", 12 if sufixo == "Title" else 11)
    return d


# ------------------------------------------------------------------- camera

def camera(view, lim, vista, area, angulo=30.0):
    """Camera isometrica (elevacao, azimute) com o recorte inteiro dentro de 'area'.

    area = (x_min, x_max, y_min, y_max) em coordenadas normalizadas do quadro
    (-1 a 1). A distancia e a maior que ainda cabe; o centro do recorte e levado
    ao centro da area pela janela de projecao da camera.
    """
    elev, azim = [math.radians(v) for v in vista]
    centro = [0.5 * (a + b) for a, b in lim]
    d = (math.cos(elev) * math.cos(azim), math.cos(elev) * math.sin(azim), math.sin(elev))
    frente = (-d[0], -d[1], -d[2])
    # direita = frente x z; cima = direita x frente
    dir_ = (frente[1], -frente[0], 0.0)
    n = math.sqrt(dir_[0] ** 2 + dir_[1] ** 2)
    dir_ = (dir_[0] / n, dir_[1] / n, 0.0)
    cima = (dir_[1] * frente[2] - dir_[2] * frente[1],
            dir_[2] * frente[0] - dir_[0] * frente[2],
            dir_[0] * frente[1] - dir_[1] * frente[0])
    cantos = [[x - centro[0], y - centro[1], z - centro[2]]
              for x in lim[0] for y in lim[1] for z in lim[2]]
    tg = math.tan(math.radians(angulo) / 2.0)
    razao = float(LARGURA) / ALTURA

    def ndc(dist):
        pts = []
        for c in cantos:
            px = builtins.sum(c[k] * dir_[k] for k in range(3))
            py = builtins.sum(c[k] * cima[k] for k in range(3))
            pz = builtins.sum(c[k] * frente[k] for k in range(3))
            prof = dist + pz
            pts.append((px / prof / (tg * razao), py / prof / tg))
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        return builtins.min(xs), builtins.max(xs), builtins.min(ys), builtins.max(ys)

    a0, a1, b0, b1 = area
    lo, hi = 1.0, 1.0e5
    for _ in range(80):
        meio = math.sqrt(lo * hi)
        xa, xb, ya, yb = ndc(meio)
        if (xb - xa) <= (a1 - a0) and (yb - ya) <= (b1 - b0):
            hi = meio
        else:
            lo = meio
    dist = hi
    xa, xb, ya, yb = ndc(dist)
    desloc = (0.5 * (a0 + a1) - 0.5 * (xa + xb), 0.5 * (b0 + b1) - 0.5 * (ya + yb))
    view.CameraFocalPoint = centro
    view.CameraPosition = [centro[k] + dist * d[k] for k in range(3)]
    view.CameraViewUp = [0.0, 0.0, 1.0]
    view.CameraViewAngle = angulo
    view.CameraParallelProjection = 0
    cam = view.GetActiveCamera()
    cam.SetWindowCenter(-desloc[0], -desloc[1])
    view.GetRenderer().ResetCameraClippingRange()
    return desloc


def projeta(view, x, y, z):
    """Pixel (x, y) do ponto do mundo na janela atual."""
    c = vtkCoordinate()
    c.SetCoordinateSystemToWorld()
    c.SetValue(x, y, z)
    v = c.GetComputedDoubleDisplayValue(view.GetRenderer())
    return v[0], v[1]


# ------------------------------------------------------------------- textos

TEXTOS = []


def texto(view, conteudo, x_px, y_px, cor=PRETO, tamanho=12, negrito=False, centro=False):
    """Texto 2D ancorado em pixel (origem embaixo a esquerda)."""
    t = Text(Text=conteudo)
    d = Show(t, view)
    d.WindowLocation = "Any Location"
    d.FontFamily = "File"
    d.FontFile = FONTE_NEGRITO if negrito else FONTE
    d.FontSize = tamanho
    d.Color = cor
    d.Shadow = 0
    d.Justification = "Left"
    if centro:
        x_px -= 0.30 * tamanho * len(conteudo)
    d.Position = [x_px / float(LARGURA), y_px / float(ALTURA)]
    TEXTOS.append(d)
    return d


def rotulo(view, x, y, z, conteudo, cor=VERMELHO, tamanho=12, negrito=False, centro=False):
    px, py = projeta(view, x, y, z)
    return texto(view, conteudo, px, py, cor, tamanho, negrito, centro)


def legenda(view, sup, extra=None, letras=None):
    soma, n = {}, {}
    for mat, (caminho, area) in sup.items():
        t = tipo(mat)
        if letras is not None and t not in SOLO and letra(mat) not in letras:
            continue
        soma[t] = soma.get(t, 0.0) + area
        n[t] = n.get(t, 0) + 1
    itens = []
    for t in ORDEM + ORDEM_CASA:
        if t in soma:
            rot, cor = COMPONENTES[t]
            if t not in SOLO and n[t] > 1:
                rot += u" (%d casas)" % n[t] if t != "garagem" else u" (%d)" % n[t]
            itens.append((u"\u2588\u2588", rgb(cor), u"%s: %.0f m2" % (rot, soma[t])))
    for marca, cor, rot in (extra or []):
        itens.append((marca, cor, rot))
    x0, y0, passo = 14, ALTURA - 82, 21
    for i, (marca, cor, rot) in enumerate(itens):
        y = y0 - i * passo
        texto(view, marca, x0, y, cor, 13, negrito=True)
        texto(view, rot, x0 + 40, y, PRETO, 12)


def titulo(view, linha1, linha2):
    texto(view, linha1, 0.5 * LARGURA, ALTURA - 24, PRETO, 15, negrito=False, centro=True)
    texto(view, linha2, 0.5 * LARGURA, ALTURA - 46, PRETO, 15, negrito=False, centro=True)


# ------------------------------------------------------------------- saida

def nova_vista():
    v = CreateView("RenderView")
    v.ViewSize = [LARGURA, ALTURA]
    v.OrientationAxesVisibility = 0
    v.UseColorPaletteForBackground = 0
    v.Background = [1.0, 1.0, 1.0]
    v.UseLight = 1
    return v


def salva(view, base):
    """PNG pelo ParaView; PDF e a mesma imagem embrulhada (ExportView gerava 4 MB por figura)."""
    if not os.path.isdir(DEST):
        os.makedirs(DEST)
    png = os.path.join(DEST, base + ".png")
    pdf = os.path.join(DEST, base + ".pdf")
    SaveScreenshot(png, view, ImageResolution=[LARGURA, ALTURA])
    print("gerado: " + os.path.relpath(png, RAIZ))
    if subprocess.call(["convert", png, "-density", "130", pdf]) == 0:
        print("gerado: " + os.path.relpath(pdf, RAIZ))
    else:
        print("AVISO: convert falhou; sem PDF de " + base)


def limpa():
    """Descarta fontes e vista da figura anterior."""
    from paraview.simple import Delete, GetSources, GetViews
    del TEXTOS[:]
    for fonte in list(GetSources().values()):
        Delete(fonte)
    for v in list(GetViews()):
        Delete(v)


# ------------------------------------------------------------------- vistas

def desenha_superficies(view, sup, janela=None, letras=None):
    for mat in sorted(sup):
        t = tipo(mat)
        if t in SOLO:
            mostra_stl(view, sup[mat][0], rgb(COMPONENTES[t][1]), janela)
    for mat in sorted(sup):
        t = tipo(mat)
        if t in SOLO or t == "piso":
            continue
        if letras is not None and letra(mat) not in letras:
            continue
        mostra_stl(view, sup[mat][0], rgb(COMPONENTES[t][1]),
                   elevacao=0.03 if t == "garagem" else 0.0)


def rotulos_casas(view, p, dim, cenario, letras=None):
    todas = le_casas()
    for n in CASAS_POR_CENARIO[cenario]:
        if letras is not None and n not in letras:
            continue
        c = casa_geometria(n, todas[n], p, dim)
        rotulo(view, c["xm"], 0.5 * (c["ya"] + c["yb"]), c["h"] + c["r"] + 1.0, n,
               VERMELHO, 15, negrito=True, centro=True)


def vista_dominio(cenario, sup, p, dim):
    lim = [dim["x"], dim["y"], dim["z"]]
    v = nova_vista()
    desenha_superficies(v, sup)
    caixa_dominio(v, lim)
    qx, qy = dim["quarteirao_x"], dim["quarteirao_y"]
    linhas(v, retangulo(qx[0], qx[1], qy[0], qy[1], 0.1), VERMELHO, 3, 1.6, 1.0)
    (x0, x1), (y0, y1), (z0, z1) = lim
    xm, ym = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
    # vento: de sul para norte (D45); a direcao real sai da Fase 3
    ys, ye = y0 + 4, y0 + 44
    linhas(v, [(0, ys, 2.0), (0, ye, 2.0)], AZUL, 5)
    linhas(v, [(-3, ye - 6, 2.0), (0, ye, 2.0), (3, ye - 6, 2.0)], AZUL, 5)
    camera(v, lim, (24, -58), (-0.80, 0.92, -0.92, 0.70))
    Render(v)
    for x, y, z, t in [(xm, y0, 0.5 * z1, u"sul"), (xm, y1, 0.5 * z1, u"norte"),
                       (x1, ym, 0.5 * z1, u"leste"), (x0, ym, 0.5 * z1, u"oeste"),
                       (xm, ym, z1, u"topo"), (x1 - 36, ym + 10, 0.0, u"solo (wall)")]:
        rotulo(v, x, y, z, t, VERMELHO, 12, centro=True)
    rotulo(v, 6, y0 + 10, 12.0, u"vento (+y, previsto)", AZUL, 12)
    rotulos_casas(v, p, dim, cenario)
    legenda(v, sup, [(u"- -", VERMELHO, u"quarteirao (24 x 72 m)"),
                     (u"\u2501\u2501", CINZA, u"caixa do dominio")])
    L = (x1 - x0, y1 - y0, z1 - z0)
    titulo(v, u"%s: dominio inteiro, %.0f x %.0f x %.0f m, %d casa(s)"
           % ((cenario,) + L + (len(CASAS_POR_CENARIO[cenario]),)),
           u"STL em constant/triSurface/ do cenario; origem no centro do quarteirao, "
           u"ao nivel do solo; so superficies (sem bloco de solo)")
    Render(v)
    salva(v, "%s_dominio_iso" % cenario)
    return v


def vista_quarteirao(cenario, sup, p, dim, folga=8.0):
    qx, qy = dim["quarteirao_x"], dim["quarteirao_y"]
    jan = (qx[0] - folga, qx[1] + folga, qy[0] - folga, qy[1] + folga)
    lim = [(jan[0], jan[1]), (jan[2], jan[3]), (0.0, 12.0)]
    v = nova_vista()
    desenha_superficies(v, sup, janela=jan)
    caixa_dominio(v, lim)
    linhas(v, retangulo(qx[0], qx[1], qy[0], qy[1], 0.05), VERMELHO, 3, 1.2, 0.8)
    meia = p["rua_pista_m"] / 2.0 + p["calcada_m"]
    frente = p["lote_frente_m"]
    prof = p["lote_profundidade_m"]
    for lado in (1, -1):
        ya, yb = sorted((lado * meia, lado * (meia + prof)))
        for k in range(int(p["lotes_ao_longo_da_rua"])):
            xa = qx[0] + k * frente
            linhas(v, retangulo(xa, xa + frente, ya, yb, 0.05), PRETO, 2, 0.3, 0.5)
    camera(v, lim, (24, -58), (-0.45, 0.90, -0.90, 0.70))
    Render(v)
    if "rua_asfalto" in sup:
        rotulo(v, qx[0] - 1, 0, 0.4, u"rua", VERMELHO, 12)
        rotulo(v, qx[1] + 1, 0.5 * (p["rua_pista_m"] / 2.0 + meia), 0.4, u"calcadas",
               VERMELHO, 12)
    rotulos_casas(v, p, dim, cenario)
    rotulo(v, jan[0] + 1, jan[3] - 3, 0.4, u"grama em volta", VERMELHO, 12)
    legenda(v, sup, [(u"- -", VERMELHO, u"quarteirao 24 x 72 m (D42)"),
                     (u"\u00b7 \u00b7 \u00b7", PRETO,
                      u"lotes 12 x 30 m, 2 por lado (D10-D13; so tracado)")])
    titulo(v, u"%s: recorte em torno do quarteirao (x %.0f a %.0f, y %.0f a %.0f m)"
           % ((cenario,) + jan[:2] + jan[2:]),
           u"mesma geometria do dominio; areas da legenda sao do dominio inteiro, "
           u"nao do recorte")
    Render(v)
    salva(v, "%s_quarteirao_iso" % cenario)
    return v


def vista_casa(n, cenario, p, dim):
    """Uma casa sozinha, com seu lote: solo de E0b + STL da casa no cenario onde ela nasce."""
    todas = le_casas()
    info = todas[n]
    c = casa_geometria(n, info, p, dim)
    sup = dict(le_cenario("E0b"))
    sup.update((m, val) for m, val in le_cenario(cenario).items()
               if tipo(m) not in SOLO and letra(m) == n)
    meia = p["rua_pista_m"] / 2.0 + p["calcada_m"]
    sinal = 1.0 if info["lado"] == "norte" else -1.0
    xl = dim["quarteirao_x"][0] + info["lote"] * p["lote_frente_m"]
    jan = (xl - 2.0, xl + p["lote_frente_m"] + 2.0)
    ya, yb = sorted((sinal * (meia - 1.0),
                     sinal * (meia + p["recuo_frontal_m"] + p["casa_profundidade_m"] + 3.0)))
    janela = (jan[0], jan[1], ya, yb)
    lim = [jan, (ya, yb), (0.0, 8.0)]
    v = nova_vista()
    desenha_superficies(v, sup, janela=janela, letras=(n,))
    caixa_dominio(v, lim)
    lote_ya, lote_yb = sorted((sinal * meia, sinal * (meia + p["lote_profundidade_m"])))
    lote_ya, lote_yb = builtins.max(lote_ya, ya), builtins.min(lote_yb, yb)
    linhas(v, retangulo(xl, xl + p["lote_frente_m"], lote_ya, lote_yb, 0.05), PRETO, 2, 0.25, 0.4)
    # casas do lado sul: camera espelhada, senao a vista mostra o fundo e esconde a garagem
    vista = (24, -58) if sinal > 0 else (24, 122)
    camera(v, lim, vista, (-0.45, 0.90, -0.90, 0.70))
    Render(v)
    rotulo(v, c["xm"], 0.5 * (c["ya"] + c["yb"]), c["h"] + c["r"] + 0.8, u"casa " + n,
           VERMELHO, 14, negrito=True, centro=True)
    rotulo(v, c["gx0"] - 0.3, 0.5 * (c["gya"] + c["gyb"]), 0.3, u"garagem", VERMELHO, 12)
    rotulo(v, jan[0], sinal * meia * 0.5, 0.4, u"rua", VERMELHO, 12)
    legenda(v, sup, [(u"\u00b7 \u00b7 \u00b7", PRETO,
                      u"lote 12 x 30 m (D10-D13; so tracado, cortado na janela)")],
            letras=(n,))
    pav = info["pavimentos"]
    if c["cobertura"] == "laje_exposta":
        altura = u"laje exposta em %.2f m" % c["h"]
        cobertura = u"laje de cobertura diretamente exposta, sem telhado (D75)"
    else:
        altura = u"beiral %.2f m, cumeeira %.2f m" % (c["h"], c["h"] + c["r"])
        cobertura = u"telhado 2 aguas, 30 %"
    titulo(v, u"casa %s (%s, lote %d, %s): pegada %.0f x %.0f m, %s"
           % (n, info["lado"], info["lote"], u"sobrado" if pav == 2 else u"terrea",
              c["x1"] - c["x0"], c["yb"] - c["ya"], altura),
           u"STL de %s; casa isolada sobre o solo de E0b; %s; "
           u"valores sem fonte (D46)%s" % (cenario, cobertura,
                                            u"" if sinal > 0 else u"; camera espelhada"))
    Render(v)
    salva(v, "casa_%s_iso" % n)
    return v


def main(argv):
    cenarios = argv or list(CENARIOS)
    p = le_parametros()
    dim = dimensoes(p)
    for c in cenarios:
        if c.startswith("casa_"):
            n = c.split("_")[1]
            primeiro = [e for e in CENARIOS if n in CASAS_POR_CENARIO[e]][0]
            limpa()
            vista_casa(n, primeiro, p, dim)
            continue
        sup = le_cenario(c)
        if not sup:
            print("pulando %s: sem STL (rodar gera_geometria.py antes)" % c)
            continue
        limpa()
        vista_dominio(c, sup, p, dim)
        limpa()
        vista_quarteirao(c, sup, p, dim)
    return 0


if __name__ == "__main__":
    codigo = main(sys.argv[1:])
    # o desmonte do ParaView 6 em modo OSMesa termina em segfault apos gravar tudo
    sys.stdout.flush()
    os._exit(codigo)
