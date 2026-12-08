"""Gera a geometria CAD SALOME do dominio e dos quatro edificios da D93.

Executar em terminal SALOME com SALOME_BREP apontando para um destino novo.
Esta etapa cria o fluido exterior por subtracao dos volumes A--D e o parte
nas tres caixas de refinamento da D93. As caixas criam somente interfaces
internas conformes: a fronteira externa e a geometria D93 nao sao alteradas.
"""
from __future__ import print_function

import os
import sys

import salome
salome.salome_init()

from salome.geom import geomBuilder


DESTINO = os.environ.get("SALOME_BREP")
PARTICAO = os.environ.get("SALOME_PARTICAO", "snappy")
CUMEEIRA_LARGURA = float(os.environ.get("SALOME_CUMEEIRA_LARGURA", "0"))
if not DESTINO:
    raise RuntimeError("defina SALOME_BREP para o BREP de destino")
if os.path.exists(DESTINO):
    raise RuntimeError("destino BREP ja existe: " + DESTINO)
if PARTICAO not in ("snappy", "envelopes", "envelopes_duplos", "janelas"):
    raise RuntimeError("SALOME_PARTICAO deve ser snappy, envelopes, envelopes_duplos ou janelas")
if CUMEEIRA_LARGURA < 0.0:
    raise RuntimeError("SALOME_CUMEEIRA_LARGURA deve ser nao negativa")

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(RAIZ, "geometria"))
import gera_geometria as referencia
import gera_janelas_piloto as janelas_piloto


def caixa(geompy, x0, x1, y0, y1, z0, z1):
    """Caixa por dois vertices, sem depender da ordem dos limites."""
    a = geompy.MakeVertex(x0, y0, z0)
    b = geompy.MakeVertex(x1, y1, z1)
    return geompy.MakeBoxTwoPnt(a, b)


def prisma_telhado(geompy, casa):
    """Prisma de cobertura, com faixa plana opcional na cumeeira."""
    x0, x1, xm = casa["x0"], casa["x1"], casa["xm"]
    ya, yb, h, r = casa["ya"], casa["yb"], casa["h"], casa["r"]
    p0 = geompy.MakeVertex(x0, ya, h)
    p1 = geompy.MakeVertex(x1, ya, h)
    meia = 0.5 * CUMEEIRA_LARGURA
    if meia and meia >= casa["sv"]:
        raise RuntimeError("cumeeira maior que a largura util do telhado")
    z_corte = h + r * (1.0 - meia / casa["sv"])
    vertices = ([p0, p1, geompy.MakeVertex(xm + meia, ya, z_corte),
                 geompy.MakeVertex(xm - meia, ya, z_corte)] if meia else
                [p0, p1, geompy.MakeVertex(xm, ya, h + r)])
    arestas = [geompy.MakeEdge(vertices[i], vertices[(i + 1) % len(vertices)])
               for i in range(len(vertices))]
    face = geompy.MakeFace(geompy.MakeWire(arestas), True)
    direcao = geompy.MakeVectorDXDYDZ(0.0, 1.0, 0.0)
    return geompy.MakePrismVecH(face, direcao, yb - ya)


def volume_casa(geompy, casa):
    """Volume solido exterior, identico a geometria parametrica D93."""
    corpo = caixa(geompy, casa["x0"], casa["x1"], casa["ya"], casa["yb"], 0.0, casa["h"])
    if casa["cobertura"] == "laje_exposta":
        return corpo
    return geompy.MakeFuseList([corpo, prisma_telhado(geompy, casa)], True, True)


def face_janela(geompy, orientacao, minimo, maximo):
    """Retangulo sem espessura no plano exato de uma janela parametrica."""
    if orientacao in ("oeste", "leste"):
        x = 0.5 * (minimo[0] + maximo[0])
        pontos = [(x, minimo[1], minimo[2]), (x, maximo[1], minimo[2]),
                  (x, maximo[1], maximo[2]), (x, minimo[1], maximo[2])]
    else:
        y = 0.5 * (minimo[1] + maximo[1])
        pontos = [(minimo[0], y, minimo[2]), (maximo[0], y, minimo[2]),
                  (maximo[0], y, maximo[2]), (minimo[0], y, maximo[2])]
    vertices = [geompy.MakeVertex(*ponto) for ponto in pontos]
    arestas = [geompy.MakeEdge(vertices[indice], vertices[(indice + 1) % 4])
               for indice in range(4)]
    return geompy.MakeFace(geompy.MakeWire(arestas), True)


geompy = geomBuilder.New()
parametros = referencia.le_parametros()
dimensoes = referencia.dimensoes(parametros)
casas = referencia.le_casas()
dominio = caixa(geompy, dimensoes["x"][0], dimensoes["x"][1],
                dimensoes["y"][0], dimensoes["y"][1],
                dimensoes["z"][0], dimensoes["z"][1])
obstaculos = []
for nome in referencia.CASAS_POR_CENARIO["E4"]:
    obstaculos.append(volume_casa(geompy, referencia.casa_geometria(nome, casas[nome], parametros, dimensoes)))
fluido = geompy.MakeCutList(dominio, obstaculos, True)

if PARTICAO == "janelas":
    # As faces sem espessura imprimem no contorno fluido--edificio os limites
    # exatos das duas janelas por fachada/pavimento. Nao criam caixas internas
    # nem mudam o volume de ar; servem exclusivamente para obter grupos CAD
    # conformes antes da malhagem Gmsh/OpenFOAM.
    ferramentas = []
    for dado in janelas_piloto.janelas(janelas_piloto.configura()).values():
        for minimo, maximo in dado["caixas_m"]:
            ferramentas.append(face_janela(geompy, dado["orientacao"], minimo, maximo))
    # A casa C possui dois pavimentos. Imprimir as quatro fachadas inferiores
    # transforma a linha da laje em aresta CAD do fluido, para que terreo e
    # superior tenham patches independentes tanto no Gmsh quanto no snappy.
    casa_c = referencia.casa_geometria("C", casas["C"], parametros, dimensoes)
    z_laje = parametros["pe_direito_m"] + parametros["espessura_laje_m"]
    ferramentas.extend([
        face_janela(geompy, "oeste", (casa_c["x0"], casa_c["ya"], 0.0),
                     (casa_c["x0"], casa_c["yb"], z_laje)),
        face_janela(geompy, "leste", (casa_c["x1"], casa_c["ya"], 0.0),
                     (casa_c["x1"], casa_c["yb"], z_laje)),
        face_janela(geompy, "sul", (casa_c["x0"], casa_c["ya"], 0.0),
                     (casa_c["x1"], casa_c["ya"], z_laje)),
        face_janela(geompy, "norte", (casa_c["x0"], casa_c["yb"], 0.0),
                     (casa_c["x1"], casa_c["yb"], z_laje)),
    ])
    nome_fluido = "fluido_exterior_d93_janelas_particionadas"
elif PARTICAO == "snappy":
    # Mesmas caixas espaciais dos niveis 1--3 de snappyHexMeshDict. No SMESH
    # elas recebem 4, 2 e 1 m, respectivamente; fora delas, 8 m.
    ferramentas = [
        caixa(geompy, -52.0, 52.0, -76.0, 76.0, 0.0, 44.0),
        caixa(geompy, -37.0, 37.0, -61.0, 61.0, 0.0, 30.0),
        caixa(geompy, -22.0, 22.0, -46.0, 46.0, 0.0, 16.0),
    ]
    nome_fluido = "fluido_exterior_d93_niveis_snappy"
elif PARTICAO == "envelopes":
    # Envelopes locais: uma faixa de 1 m em torno de cada obstaculo e 1 m
    # acima da cobertura. Eles nao alcancam o limite externo e nao mudam o
    # solido fluido; apenas materializam a zona de transicao 1 -> 6 m.
    ferramentas = []
    for nome in referencia.CASAS_POR_CENARIO["E4"]:
        casa = referencia.casa_geometria(nome, casas[nome], parametros, dimensoes)
        ferramentas.append(caixa(geompy, casa["x0"] - 1.0, casa["x1"] + 1.0,
                                  casa["ya"] - 1.0, casa["yb"] + 1.0,
                                  0.0, casa["h"] + casa["r"] + 1.0))
    nome_fluido = "fluido_exterior_d93_envelopes_locais"
else:
    # Duas faixas locais concentricas: 1 m junto aos obstaculos e 4 m na
    # camada intermediaria. As caixas de uma mesma faixa sao fundidas antes
    # da particao para evitar sobreposicoes entre casas vizinhas.
    internos = []
    externos = []
    for nome in referencia.CASAS_POR_CENARIO["E4"]:
        casa = referencia.casa_geometria(nome, casas[nome], parametros, dimensoes)
        internos.append(caixa(geompy, casa["x0"] - 1.0, casa["x1"] + 1.0,
                              casa["ya"] - 1.0, casa["yb"] + 1.0,
                              0.0, casa["h"] + casa["r"] + 1.0))
        externos.append(caixa(geompy, casa["x0"] - 4.0, casa["x1"] + 4.0,
                              casa["ya"] - 4.0, casa["yb"] + 4.0,
                              0.0, casa["h"] + casa["r"] + 4.0))
    ferramentas = [geompy.MakeFuseList(externos, True, True),
                    geompy.MakeFuseList(internos, True, True)]
    nome_fluido = "fluido_exterior_d93_envelopes_duplos"
fluido = geompy.MakePartition([fluido], ferramentas, [], [],
                               geompy.ShapeType["SOLID"], 0, [], 0)

geompy.addToStudy(dominio, "dominio_d93")
geompy.addToStudy(fluido, nome_fluido)
# A API Python do SALOME 9.14 retorna ``None`` tambem quando a exportacao
# funciona; a existencia do artefato e a evidencia portavel de sucesso.
geompy.ExportBREP(fluido, DESTINO)
if not os.path.isfile(DESTINO):
    raise RuntimeError("SALOME nao exportou BREP: " + DESTINO)
print("BREP gerado: " + DESTINO)
