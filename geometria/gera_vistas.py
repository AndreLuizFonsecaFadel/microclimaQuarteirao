#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Vistas isometricas da geometria dos cenarios, no padrao do br79-13 (matplotlib).

LEGADO: as figuras oficiais agora vem do ParaView (gera_vistas_paraview.py), a pedido
do autor. Este script fica como referencia da camera e como alternativa sem ParaView;
grava em geometria/figuras_matplotlib/ para nao sobrescrever as do ParaView.

Padrao seguido (mobo/geometria/desenhoEntrada/gera_duto_pescoco_ganso_stl.py):
matplotlib 3D com Poly3DCollection, view_init(24, -58), uma cor por componente
com legenda, rotulos em vermelho, eixos em metros, PNG para inspecao e PDF
vetorial. Diferencas deliberadas:
  - sem projecoes nas paredes do fundo: a sombra de uma geometria quase
    plana nas paredes degenera em linhas;
  - faces das casas sombreadas pela normal, para ler o volume;
  - proporcao real dos eixos (o dominio nao e um cubo).

Tudo e lido dos STL gravados em constant/triSurface/ (rodar antes
gera_geometria.py); as areas da legenda sao medidas deles, nao digitadas.

Uso (a partir da raiz do projeto):
    python3 geometria/gera_vistas.py E0a E0b E1 E2 E3 E4 casa_A casa_B casa_C casa_D
Gera em geometria/figuras/:
    <E>_dominio_iso.{png,pdf}     dominio inteiro, com patches e vento
    <E>_quarteirao_iso.{png,pdf}  recorte em torno do quarteirao
    casa_<X>_iso.{png,pdf}        uma casa isolada com seu lote
"""

import os
import sys

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
from gera_geometria import (CASAS_POR_CENARIO, RAIZ, area_e_caixa, casa_geometria,  # noqa: E402
                            dimensoes, le_casas, le_parametros, le_stl, normal)

DEST = os.path.join(AQUI, "figuras_matplotlib")
CENARIOS = ("E0a", "E0b", "E1", "E2", "E3", "E4")

# tipo de material -> (rotulo, cor). Os materiais das casas chamam-se
# casa_<X>_paredes, cobertura (telhado ou laje), casa_<X>_piso e garagem_<X>.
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
LUZ = np.array([0.35, -0.5, 0.8])
LUZ = LUZ / np.linalg.norm(LUZ)


def tipo(mat):
    if mat.startswith("casa_"):
        return mat.split("_")[2]
    if mat.startswith("garagem_"):
        return "garagem"
    return mat


def letra(mat):
    return mat.split("_")[1]


def sombreia(cor, tri):
    """Escurece a cor conforme a normal da face em relacao a luz."""
    n = np.array(normal(tri))
    f = 0.62 + 0.38 * max(0.0, float(np.dot(n, LUZ)))
    rgb = np.array(matplotlib.colors.to_rgb(cor)) * f
    return tuple(np.clip(rgb, 0, 1))


def proporcao_real(ax, lim):
    """Eixos na proporcao real: matplotlib 3.0 so desenha caixa cubica."""
    ext = np.array([b - a for a, b in lim], dtype=float)
    s = ext / ext.max()
    ax.get_proj = lambda: np.dot(Axes3D.get_proj(ax), np.diag([s[0], s[1], s[2], 1.0]))


def recorta(poli, x0, x1, y0, y1):
    """Sutherland-Hodgman de um poligono no plano xy contra um retangulo."""
    def corta(pts, dentro, inter):
        if not pts:
            return pts
        out = []
        for i, p in enumerate(pts):
            q = pts[i - 1]
            if dentro(p):
                if not dentro(q):
                    out.append(inter(q, p))
                out.append(p)
            elif dentro(q):
                out.append(inter(q, p))
        return out

    def em_x(c):
        return lambda q, p: (c, q[1] + (p[1] - q[1]) * (c - q[0]) / (p[0] - q[0]))

    def em_y(c):
        return lambda q, p: (q[0] + (p[0] - q[0]) * (c - q[1]) / (p[1] - q[1]), c)

    pts = [(p[0], p[1]) for p in poli]
    pts = corta(pts, lambda p: p[0] >= x0, em_x(x0))
    pts = corta(pts, lambda p: p[0] <= x1, em_x(x1))
    pts = corta(pts, lambda p: p[1] >= y0, em_y(y0))
    pts = corta(pts, lambda p: p[1] <= y1, em_y(y1))
    return pts


def le_cenario(cenario):
    """Todos os STL do cenario: {material: (triangulos, area)}."""
    pasta = os.path.join(RAIZ, "familias", "quarteirao", "cenarios", cenario,
                         "constant", "triSurface")
    saida = {}
    if not os.path.isdir(pasta):
        return saida
    for nome in sorted(os.listdir(pasta)):
        if nome.endswith(".stl"):
            tri = le_stl(os.path.join(pasta, nome))
            saida[nome[:-4]] = (tri, area_e_caixa(tri)[0])
    return saida


class Fundo(Poly3DCollection):
    """Solo: no matplotlib 3.0 a ordem entre colecoes vem da profundidade minima,
    e uma folha grande acabaria desenhada por cima das casas."""

    def do_3d_projection(self, renderer):
        super(Fundo, self).do_3d_projection(renderer)
        return 1e9


def desenha_superficies(ax, sup, janela=None, letras=None):
    """Solo (recortado pela janela) por baixo; casas e garagens por cima.

    letras: so desenha as casas dessas letras (None = todas). O piso das casas
    nao e desenhado: fica sob as paredes e so dispararia disputa de profundidade.
    """
    for mat in sorted(sup):
        t = tipo(mat)
        if t in SOLO:
            polis = []
            for tri in sup[mat][0]:
                pts = [(v[0], v[1]) for v in tri]
                if janela:
                    pts = recorta(pts, *janela)
                if len(pts) >= 3:
                    polis.append([(x, y, 0.0) for x, y in pts])
            cor = COMPONENTES[t][1]
            # borda da mesma cor esconde as emendas entre triangulos
            ax.add_collection3d(Fundo(polis, facecolor=cor, edgecolor=cor, linewidth=0.3))
    polis, cores = [], []
    for mat in sorted(sup):
        t = tipo(mat)
        if t in SOLO or t == "piso":
            continue
        if letras is not None and letra(mat) not in letras:
            continue
        for tri in sup[mat][0]:
            polis.append([list(v) for v in tri])
            cores.append(sombreia(COMPONENTES[t][1], tri))
    if polis:
        ax.add_collection3d(Poly3DCollection(polis, facecolors=cores, edgecolors=cores,
                                             linewidth=0.3))


def areas_por_tipo(sup, letras=None):
    """Soma das areas por tipo de material, medidas dos STL lidos."""
    soma, n = {}, {}
    for mat, (tri, area) in sup.items():
        t = tipo(mat)
        if letras is not None and t not in SOLO and letra(mat) not in letras:
            continue
        soma[t] = soma.get(t, 0.0) + area
        n[t] = n.get(t, 0) + 1
    return soma, n


def legenda(ax, sup, extra=None, letras=None):
    soma, n = areas_por_tipo(sup, letras)
    for t in ORDEM + ORDEM_CASA:
        if t in soma:
            rot, cor = COMPONENTES[t]
            if t not in SOLO and n[t] > 1:
                rot += u" (%d casas)" % n[t] if t != "garagem" else u" (%d)" % n[t]
            ax.plot([], [], color=cor, lw=6, label=u"%s: %.0f m2" % (rot, soma[t]))
    for rot, kw in (extra or []):
        ax.plot([], [], lw=1.4, label=rot, **kw)
    ax.legend(loc="upper left", fontsize=9, bbox_to_anchor=(0.01, 0.9),
              bbox_transform=ax.figure.transFigure)


def rotulos_casas(ax, p, dim, cenario, letras=None):
    todas = le_casas()
    for n in CASAS_POR_CENARIO[cenario]:
        if letras is not None and n not in letras:
            continue
        c = casa_geometria(n, todas[n], p, dim)
        rotulo(ax, c["xm"], 0.5 * (c["ya"] + c["yb"]), c["h"] + c["r"] + 1.0,
               n, color="r", fontsize=11, ha="center", fontweight="bold")


# linhas por cima das superficies (as Poly3DCollection reordenam por profundidade)
TOPO = 1000


def retangulo(ax, x0, x1, y0, y1, z, lw=1.2, **kw):
    ax.plot([x0, x1, x1, x0, x0], [y0, y0, y1, y1, y0], [z] * 5, lw=lw, zorder=TOPO, **kw)


def caixa(ax, dx, dy, dz, lw=0.8, **kw):
    (x0, x1), (y0, y1), (z0, z1) = dx, dy, dz
    for z in (z0, z1):
        retangulo(ax, x0, x1, y0, y1, z, lw, **kw)
    for x in (x0, x1):
        for y in (y0, y1):
            ax.plot([x, x], [y, y], [z0, z1], lw=lw, zorder=TOPO, **kw)


def rotulo(ax, x, y, z, texto, **kw):
    ax.text(x, y, z, texto, zorder=TOPO, **kw)


def seta_y(ax, x, y0, y1, z, cor="b"):
    """Seta no plano xy apontando para +y, feita de linhas (quiver some sob as superficies)."""
    ax.plot([x, x], [y0, y1], [z, z], color=cor, lw=2.5, zorder=TOPO)
    ax.plot([x - 3, x, x + 3], [y1 - 6, y1, y1 - 6], [z, z, z], color=cor, lw=2.5, zorder=TOPO)


def fecha(fig, ax, lim, caminho_base, titulo, subtitulo, vista=(24, -58)):
    ax.set_xlim(*lim[0]); ax.set_ylim(*lim[1]); ax.set_zlim(*lim[2])
    ax.set_xlabel("x leste [m]"); ax.set_ylabel("y norte [m]"); ax.set_zlabel("z [m]")
    ax.view_init(*vista)
    fig.suptitle(titulo + "\n" + subtitulo, fontsize=11, y=0.985)
    if not os.path.isdir(DEST):
        os.makedirs(DEST)
    for ext in ("png", "pdf"):
        alvo = os.path.join(DEST, caminho_base + "." + ext)
        fig.savefig(alvo, dpi=130)
        print("gerado: " + os.path.relpath(alvo, RAIZ))
    plt.close(fig)


def vista_dominio(cenario, sup, p, dim):
    lim = [dim["x"], dim["y"], dim["z"]]
    fig = plt.figure(figsize=(11, 6))
    ax = fig.add_axes([0.0, 0.16, 1.0, 1.0], projection="3d")
    ax.dist = 3.9
    proporcao_real(ax, lim)
    desenha_superficies(ax, sup)
    caixa(ax, *lim, color="0.25")
    qx, qy = dim["quarteirao_x"], dim["quarteirao_y"]
    retangulo(ax, qx[0], qx[1], qy[0], qy[1], 0.05, lw=1.6, color="r", linestyle="--")

    (x0, x1), (y0, y1), (z0, z1) = lim
    xm, ym = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
    rot = [(xm, y0, 0.5 * z1, u"sul"), (xm, y1, 0.5 * z1, u"norte"),
           (x1, ym, 0.5 * z1, u"leste"), (x0, ym, 0.5 * z1, u"oeste"),
           (xm, ym, z1, u"topo"), (x1 - 36, ym + 10, 0.0, u"solo (wall)")]
    for x, y, z, t in rot:
        rotulo(ax, x, y, z, t, color="r", fontsize=9)
    # vento: de sul para norte (D45); a direcao real sai da Fase 3
    seta_y(ax, 0, y0 + 4, y0 + 44, 2.0)
    rotulo(ax, 6, y0 + 10, 12.0, u"vento (+y, previsto)", color="b", fontsize=9)

    rotulos_casas(ax, p, dim, cenario)
    legenda(ax, sup, [(u"quarteirao (24 x 72 m)", dict(color="r", linestyle="--")),
                      (u"caixa do dominio", dict(color="0.25"))])
    L = (x1 - x0, y1 - y0, z1 - z0)
    ncasas = len(CASAS_POR_CENARIO[cenario])
    fecha(fig, ax, lim, "%s_dominio_iso" % cenario,
          u"%s: dominio inteiro, %.0f x %.0f x %.0f m, %d casa(s)" % ((cenario,) + L + (ncasas,)),
          u"STL em constant/triSurface/ do cenario; origem no centro do quarteirao, "
          u"ao nivel do solo; so superficies (sem bloco de solo)")


def vista_quarteirao(cenario, sup, p, dim, folga=8.0):
    qx, qy = dim["quarteirao_x"], dim["quarteirao_y"]
    jan = (qx[0] - folga, qx[1] + folga, qy[0] - folga, qy[1] + folga)
    lim = [(jan[0], jan[1]), (jan[2], jan[3]), (0.0, 12.0)]
    fig = plt.figure(figsize=(11, 6))
    ax = fig.add_axes([0.0, 0.16, 1.0, 1.0], projection="3d")
    ax.dist = 3.9
    proporcao_real(ax, lim)
    desenha_superficies(ax, sup, janela=jan)
    retangulo(ax, qx[0], qx[1], qy[0], qy[1], 0.05, lw=1.6, color="r", linestyle="--")

    # lotes previstos (D10 a D13); nao fazem parte da superficie do caso
    meia = p["rua_pista_m"] / 2.0 + p["calcada_m"]
    frente = p["lote_frente_m"]
    prof = p["lote_profundidade_m"]
    for lado in (1, -1):
        ya, yb = sorted((lado * meia, lado * (meia + prof)))
        for k in range(int(p["lotes_ao_longo_da_rua"])):
            xa = qx[0] + k * frente
            retangulo(ax, xa, xa + frente, ya, yb, 0.05, lw=1.2, color="k", linestyle=":")

    if "rua_asfalto" in sup:
        rotulo(ax, qx[0] - 1, 0, 0.4, u"rua", color="r", fontsize=9, ha="right")
        rotulo(ax, qx[1] + 1, 0.5 * (p["rua_pista_m"] / 2.0 + meia), 0.4, u"calcadas",
               color="r", fontsize=9)
    rotulos_casas(ax, p, dim, cenario)
    rotulo(ax, jan[0] + 1, jan[3] - 3, 0.4, u"grama em volta", color="r", fontsize=9)
    ax.set_zticks([0, 4, 8, 12])

    legenda(ax, sup, [(u"quarteirao 24 x 72 m (D42)", dict(color="r", linestyle="--")),
                      (u"lotes 12 x 30 m, 2 por lado (D10-D13; so tracado)",
                       dict(color="k", linestyle=":"))])
    fecha(fig, ax, lim, "%s_quarteirao_iso" % cenario,
          u"%s: recorte em torno do quarteirao (x %.0f a %.0f, y %.0f a %.0f m)"
          % ((cenario,) + jan[:2] + jan[2:]),
          u"mesma geometria do dominio; areas da legenda sao do dominio inteiro, "
          u"nao do recorte")


def vista_casa(n, cenario, p, dim):
    """Uma casa sozinha, com seu lote: solo de E0b + STL da casa no cenario onde ela nasce."""
    todas = le_casas()
    info = todas[n]
    c = casa_geometria(n, info, p, dim)
    sup = dict(le_cenario("E0b"))
    sup.update((m, v) for m, v in le_cenario(cenario).items()
               if tipo(m) not in SOLO and letra(m) == n)
    meia = p["rua_pista_m"] / 2.0 + p["calcada_m"]
    sinal = 1.0 if info["lado"] == "norte" else -1.0
    xl = dim["quarteirao_x"][0] + info["lote"] * p["lote_frente_m"]
    jan = (xl - 2.0, xl + p["lote_frente_m"] + 2.0)
    ya, yb = sorted((sinal * (meia - 1.0), sinal * (meia + p["recuo_frontal_m"] + p["casa_profundidade_m"] + 3.0)))
    janela = (jan[0], jan[1], ya, yb)
    lim = [jan, (ya, yb), (0.0, 8.0)]
    fig = plt.figure(figsize=(11, 6))
    ax = fig.add_axes([0.0, 0.16, 1.0, 1.0], projection="3d")
    ax.dist = 2.7
    proporcao_real(ax, lim)
    desenha_superficies(ax, sup, janela=janela, letras=(n,))
    lote_ya, lote_yb = sorted((sinal * meia, sinal * (meia + p["lote_profundidade_m"])))
    lote_ya, lote_yb = max(lote_ya, ya), min(lote_yb, yb)
    retangulo(ax, xl, xl + p["lote_frente_m"], lote_ya, lote_yb, 0.05, lw=1.2, color="k", linestyle=":")
    rotulo(ax, c["xm"], 0.5 * (c["ya"] + c["yb"]), c["h"] + c["r"] + 0.8, u"casa " + n,
           color="r", fontsize=10, ha="center", fontweight="bold")
    rotulo(ax, c["gx0"] - 0.3, 0.5 * (c["gya"] + c["gyb"]), 0.3, u"garagem", color="r", fontsize=9, ha="right")
    rotulo(ax, jan[0], sinal * meia * 0.5, 0.4, u"rua", color="r", fontsize=9)
    ax.set_zticks([0, 2, 4, 6, 8])
    legenda(ax, sup, [(u"lote 12 x 30 m (D10-D13; so tracado, cortado na janela)", dict(color="k", linestyle=":"))],
            letras=(n,))
    pav = info["pavimentos"]
    if c["cobertura"] == "laje_exposta":
        altura = u"laje exposta em %.2f m" % c["h"]
        cobertura = u"laje de cobertura diretamente exposta, sem telhado (D75)"
    else:
        altura = u"beiral %.2f m, cumeeira %.2f m" % (c["h"], c["h"] + c["r"])
        cobertura = u"telhado 2 aguas, 30 %"
    # casas do lado sul: camera espelhada, senao a vista mostra o fundo e esconde a garagem
    vista = (24, -58) if sinal > 0 else (24, 122)
    fecha(fig, ax, lim, "casa_%s_iso" % n,
          u"casa %s (%s, lote %d, %s): pegada %.0f x %.0f m, %s"
          % (n, info["lado"], info["lote"], u"sobrado" if pav == 2 else u"terrea",
             c["x1"] - c["x0"], c["yb"] - c["ya"], altura),
          u"STL de %s; casa isolada sobre o solo de E0b; %s; "
          u"valores sem fonte (D46)%s" % (cenario, cobertura,
                                           u"" if sinal > 0 else u"; camera espelhada"),
          vista=vista)


def main(argv):
    cenarios = argv or list(CENARIOS)
    p = le_parametros()
    dim = dimensoes(p)
    casas = le_casas()
    for c in cenarios:
        if c.startswith("casa_"):
            n = c.split("_")[1]
            primeiro = [e for e in CENARIOS if n in CASAS_POR_CENARIO[e]][0]
            vista_casa(n, primeiro, p, dim)
            continue
        sup = le_cenario(c)
        if not sup:
            print("pulando %s: sem STL (rodar gera_geometria.py antes)" % c)
            continue
        vista_dominio(c, sup, p, dim)
        vista_quarteirao(c, sup, p, dim)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
