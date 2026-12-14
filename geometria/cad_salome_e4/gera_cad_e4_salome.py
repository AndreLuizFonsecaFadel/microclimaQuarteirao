"""Materializa no SALOME as quatro casas do cenario E4 e extrai o inventario.

Executar em terminal SALOME, com SALOME_CAD_SAIDA apontando para um diretorio
NOVO (ou vazio):

    SALOME_CAD_SAIDA=<dir> salome start -t gera_cad_e4_salome.py

Fonte: geometria/arquitetura_e4.json (zonas, paredes internas, portas, lajes e
escada), geometria/parametros.json (envelope, domino, solo) e
geometria/janelas_piloto.json (janelas). Nenhuma malha OpenFOAM e lida.

Contrato de identidade:  ID estavel -> grupo fisico SALOME -> patch OpenFOAM.
Toda face e atribuida por GEOMETRIA (plano, posicao, retangulo da entidade) e
pelos ROTULOS dos solidos vizinhos, nunca por indice de face, ponto ou ordem de
exportacao. IDs de sub-shape existem so durante a sessao, para montar os
grupos GEOM.

Saidas em SALOME_CAD_SAIDA:
    e4_casas_cad.brep              geometria (compound de solidos conformes)
    e4_casas_cad.hdf               estudo SALOME com os grupos fisicos
    inventario_estrutural.json     inventario medido no BREP
Nao gera malha.
"""
from __future__ import print_function

import hashlib
import json
import math
import os
import sys

import salome
salome.salome_init()

from salome.geom import geomBuilder

SAIDA = os.environ.get("SALOME_CAD_SAIDA")
CUMEEIRA_LARGURA = float(os.environ.get("SALOME_CUMEEIRA_LARGURA", "1"))
if not SAIDA:
    raise RuntimeError("defina SALOME_CAD_SAIDA para um diretorio de destino novo")
os.makedirs(SAIDA, exist_ok=True)
ARQ_BREP = os.path.join(SAIDA, "e4_casas_cad.brep")
ARQ_HDF = os.path.join(SAIDA, "e4_casas_cad.hdf")
ARQ_INV = os.path.join(SAIDA, "inventario_estrutural.json")
ARQ_VIZ = os.path.join(SAIDA, "faces_vizinhos.json")
for caminho in (ARQ_BREP, ARQ_HDF, ARQ_INV, ARQ_VIZ):
    if os.path.exists(caminho):
        raise RuntimeError("destino ja existe: " + caminho)

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.normpath(os.path.join(AQUI, "..", ".."))
sys.path.insert(0, os.path.join(RAIZ, "geometria"))
import gera_geometria as referencia
import gera_janelas_piloto as janelas_piloto

TOL = 1.0e-6
ARQ_ARQUITETURA = os.path.join(RAIZ, "geometria", "arquitetura_e4.json")
ARQ_MANIFESTO = os.path.join(RAIZ, "geometria", "manifestos", "E4_salome_cumeeira1m.json")


def sha256_arquivo(caminho):
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def arred(v, n=9):
    return round(float(v) + 0.0, n)


# --------------------------------------------------------------------------
# Construcao GEOM
# --------------------------------------------------------------------------
geompy = geomBuilder.New()
FACE = geompy.ShapeType["FACE"]
SOLID = geompy.ShapeType["SOLID"]


def caixa(x0, x1, y0, y1, z0, z1):
    return geompy.MakeBoxTwoPnt(geompy.MakeVertex(x0, y0, z0),
                                geompy.MakeVertex(x1, y1, z1))


def poligono_face(pontos):
    vs = [geompy.MakeVertex(*p) for p in pontos]
    arestas = [geompy.MakeEdge(vs[i], vs[(i + 1) % len(vs)]) for i in range(len(vs))]
    return geompy.MakeFace(geompy.MakeWire(arestas), True)


def face_vertical(eixo, coord, a0, a1, z0, z1):
    """Retangulo sem espessura no plano x=coord (eixo 'x') ou y=coord ('y')."""
    if eixo == "x":
        return poligono_face([(coord, a0, z0), (coord, a1, z0), (coord, a1, z1), (coord, a0, z1)])
    return poligono_face([(a0, coord, z0), (a1, coord, z0), (a1, coord, z1), (a0, coord, z1)])


def face_horizontal(x0, x1, y0, y1, z):
    return poligono_face([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)])


def prisma_telhado(c):
    """Prisma de cobertura com faixa plana na cumeeira (mesma construcao da D93)."""
    x0, x1, xm = c["x0"], c["x1"], c["xm"]
    ya, yb, h, r = c["ya"], c["yb"], c["h"], c["r"]
    meia = 0.5 * CUMEEIRA_LARGURA
    if meia >= c["sv"]:
        raise RuntimeError("cumeeira maior que a largura util do telhado")
    z_corte = h + r * (1.0 - meia / c["sv"])
    secao = [(x0, ya, h), (x1, ya, h), (xm + meia, ya, z_corte), (xm - meia, ya, z_corte)]
    vs = [geompy.MakeVertex(*p) for p in secao]
    arestas = [geompy.MakeEdge(vs[i], vs[(i + 1) % 4]) for i in range(4)]
    face = geompy.MakeFace(geompy.MakeWire(arestas), True)
    return geompy.MakePrismVecH(face, geompy.MakeVectorDXDYDZ(0.0, 1.0, 0.0), yb - ya)


parametros = referencia.le_parametros()
dimensoes = referencia.dimensoes(parametros)
casas_param = referencia.le_casas()
with open(ARQ_ARQUITETURA) as f:
    arquitetura = json.load(f)
with open(ARQ_MANIFESTO) as f:
    manifesto = json.load(f)
manifesto_por_id = {e["id"]: e for e in manifesto["entidades"]}
janelas = janelas_piloto.janelas(janelas_piloto.configura())

CASAS = {}
for nome in referencia.CASAS_POR_CENARIO["E4"]:
    CASAS[nome] = referencia.casa_geometria(nome, casas_param[nome], parametros, dimensoes)
if sorted(CASAS) != ["A", "B", "C", "D"]:
    raise RuntimeError("E4 deve conter as casas A--D")

# ---- metadados semanticos dos solidos (rotulo -> dados) -------------------
meta = {}          # rotulo -> dict
nominais = []      # (rotulo, shape)
zonas_def = {}     # id da zona -> dict
portas_def = []
paredes_def = []
lajes_def = []
escadas_def = []
pisos_por_casa = {}


def local(c, x, y):
    return c["x0"] + x, c["ya"] + y


for ed in arquitetura["edificios"]:
    nome = ed["referencia_envelope"].split(":")[1]
    c = CASAS[nome]
    apto = ed["apartamentos"][0]
    pisos = sorted(apto["pisos"], key=lambda p: p["cota_piso_m"])
    pisos_por_casa[nome] = [{"id": p["id"], "nome": p["id"].split("/")[-1],
                             "cota": p["cota_piso_m"], "altura": p["altura_livre_m"]} for p in pisos]
    escada_por_zona = {}
    for comp in apto["componentes_verticais"]:
        if comp["tipo"] == "escada":
            escada_por_zona[comp["zona_inferior"]] = comp
    for piso in pisos:
        z0 = piso["cota_piso_m"]
        z1 = z0 + piso["altura_livre_m"]
        for zona in piso["zonas"]:
            rx0, ry0, rx1, ry1 = zona["retangulo_local_m"]
            gx0, gy0 = local(c, rx0, ry0)
            gx1, gy1 = local(c, rx1, ry1)
            shape = caixa(gx0, gx1, gy0, gy1, z0, z1)
            extra = None
            if zona["id"] in escada_por_zona:
                esc = escada_por_zona[zona["id"]]
                sup = [z for p in pisos for z in [p] if esc["zona_superior"] in
                       [zz["id"] for zz in p["zonas"]]][0]
                ex0, ey0, ex1, ey1 = esc["caixa_local_m"]
                a0, b0 = local(c, ex0, ey0)
                a1, b1 = local(c, ex1, ey1)
                coluna = caixa(a0, a1, b0, b1, z1, sup["cota_piso_m"])
                shape = geompy.MakeFuseList([shape, coluna], True, True)
                extra = {"escada": esc["id"], "coluna": (a0, a1, b0, b1, z1, sup["cota_piso_m"])}
                escadas_def.append({"id": esc["id"], "casa": nome, "caixa_global": (a0, a1, b0, b1),
                                    "z": sup["cota_piso_m"], "zona_inferior": esc["zona_inferior"],
                                    "zona_superior": esc["zona_superior"],
                                    "largura_nominal": esc["largura_m"], "desnivel_nominal": esc["desnivel_m"],
                                    "coluna_shape": coluna})
            meta[zona["id"]] = {"tipo": "zona", "casa": nome, "piso": piso["id"].split("/")[-1],
                                "retangulo_global": (gx0, gy0, gx1, gy1), "z0": z0, "z1": z1,
                                "volume_nominal": (gx1 - gx0) * (gy1 - gy0) * piso["altura_livre_m"]}
            zonas_def[zona["id"]] = meta[zona["id"]]
            nominais.append((zona["id"], shape))
        for par in piso["paredes_internas"]:
            sx0, sy0, sx1, sy1 = par["segmento_local_m"]
            a, b = local(c, sx0, sy0)
            d, e = local(c, sx1, sy1)
            paredes_def.append({"id": par["id"], "casa": nome, "piso": piso["id"].split("/")[-1],
                                "segmento": (a, b, d, e), "z0": z0, "z1": z1,
                                "zonas_declaradas": par["zonas_conectadas"]})
        for por in piso["portas_internas"]:
            cx, cy = local(c, *por["centro_local_m"])
            portas_def.append({"id": por["id"], "casa": nome, "piso": piso["id"].split("/")[-1],
                               "centro": (cx, cy), "largura": por["largura_m"], "altura": por["altura_m"],
                               "z0": z0, "zonas_declaradas": por["zonas_conectadas"]})
    for comp in apto["componentes_verticais"]:
        if comp["tipo"] != "laje":
            continue
        rx0, ry0, rx1, ry1 = comp["retangulo_local_m"]
        a0, b0 = local(c, rx0, ry0)
        a1, b1 = local(c, rx1, ry1)
        zi = comp["cota_inferior_m"]
        shape = caixa(a0, a1, b0, b1, zi, zi + comp["espessura_m"])
        for esc in escadas_def:
            if esc["casa"] == nome and esc["zona_inferior"] == comp["zona_inferior"]:
                shape = geompy.MakeCutList(shape, [esc["coluna_shape"]], True)
        meta[comp["id"]] = {"tipo": "laje", "casa": nome, "z0": zi, "z1": zi + comp["espessura_m"],
                            "retangulo_global": (a0, b0, a1, b1)}
        lajes_def.append({"id": comp["id"], "casa": nome, "retangulo_global": (a0, b0, a1, b1),
                          "z0": zi, "z1": zi + comp["espessura_m"],
                          "zona_inferior": comp["zona_inferior"], "zona_superior": comp["zona_superior"],
                          "espessura": comp["espessura_m"]})
        nominais.append((comp["id"], shape))
    # cobertura: banda de laje (z_topo_dos_pisos .. h) mais prisma de telhado
    z_topo = pisos[-1]["cota_piso_m"] + pisos[-1]["altura_livre_m"]
    if z_topo > c["h"] + TOL:
        raise RuntimeError("piso acima do beiral na casa " + nome)
    banda = caixa(c["x0"], c["x1"], c["ya"], c["yb"], z_topo, c["h"])
    if c["cobertura"] == "laje_exposta":
        cobertura = banda
    else:
        cobertura = geompy.MakeFuseList([banda, prisma_telhado(c)], True, True)
    rot = "cobertura:" + nome
    meta[rot] = {"tipo": "cobertura", "casa": nome, "z0": z_topo, "z1": c["h"]}
    nominais.append((rot, cobertura))

dominio = caixa(dimensoes["x"][0], dimensoes["x"][1], dimensoes["y"][0], dimensoes["y"][1],
                dimensoes["z"][0], dimensoes["z"][1])
fluido = geompy.MakeCutList(dominio, [s for _, s in nominais], True)
meta["fluido"] = {"tipo": "fluido"}

# ---- ferramentas de face: janelas, portas e retangulos de solo ------------
ferramentas = []
for dado in janelas.values():
    for minimo, maximo in dado["caixas_m"]:
        if dado["orientacao"] in ("oeste", "leste"):
            ferramentas.append(face_vertical("x", 0.5 * (minimo[0] + maximo[0]),
                                             minimo[1], maximo[1], minimo[2], maximo[2]))
        else:
            ferramentas.append(face_vertical("y", 0.5 * (minimo[1] + maximo[1]),
                                             minimo[0], maximo[0], minimo[2], maximo[2]))


def retangulo_porta(p):
    """(eixo_constante, coordenada, a0, a1, z0, z1) no sistema global."""
    seg = [pa for pa in paredes_def if pa["casa"] == p["casa"] and pa["piso"] == p["piso"]
           and abs(pa["segmento"][0] - pa["segmento"][2]) < TOL and abs(p["centro"][0] - pa["segmento"][0]) < TOL
           and min(pa["segmento"][1], pa["segmento"][3]) - TOL <= p["centro"][1] <= max(pa["segmento"][1], pa["segmento"][3]) + TOL]
    if seg:
        return ("x", p["centro"][0], p["centro"][1] - 0.5 * p["largura"], p["centro"][1] + 0.5 * p["largura"],
                p["z0"], p["z0"] + p["altura"])
    return ("y", p["centro"][1], p["centro"][0] - 0.5 * p["largura"], p["centro"][0] + 0.5 * p["largura"],
            p["z0"], p["z0"] + p["altura"])


for p in portas_def:
    p["retangulo"] = retangulo_porta(p)
    ferramentas.append(face_vertical(*p["retangulo"]))

meia_rua = parametros["rua_pista_m"] / 2.0
meia_larg = meia_rua + parametros["calcada_m"]
qx0, qx1 = dimensoes["quarteirao_x"]
solo_rects = {
    "rua_asfalto": (qx0, qx1, -meia_rua, meia_rua),
    "calcada_sul": (qx0, qx1, -meia_larg, -meia_rua),
    "calcada_norte": (qx0, qx1, meia_rua, meia_larg),
}
for nome, c in CASAS.items():
    solo_rects["garagem_" + nome] = (c["gx0"], c["gx1"], c["gya"], c["gyb"])
for r in solo_rects.values():
    ferramentas.append(face_horizontal(r[0], r[1], r[2], r[3], 0.0))

# ---- particao conforme -----------------------------------------------------
objetos = [fluido] + [s for _, s in nominais]
particao = geompy.MakePartition(objetos, ferramentas, [], [], SOLID, 0, [], 0)
geompy.addToStudy(dominio, "dominio_e4")
geompy.addToStudy(particao, "e4_casas_cad")
geompy.ExportBREP(particao, ARQ_BREP)
if not os.path.isfile(ARQ_BREP):
    raise RuntimeError("SALOME nao exportou o BREP: " + ARQ_BREP)
brep_sha = sha256_arquivo(ARQ_BREP)
valido = bool(geompy.CheckShape(particao))

# --------------------------------------------------------------------------
# Rotulagem dos solidos por assinatura geometrica (volume + centroide)
# --------------------------------------------------------------------------
def props(shape):
    p = geompy.BasicProperties(shape)
    cdg = geompy.PointCoordinates(geompy.MakeCDG(shape))
    return {"area": p[1], "volume": p[2], "cdg": cdg}


assinaturas = []
volume_dominio = props(dominio)["volume"]
volume_nominais = 0.0
for rot, shape in nominais:
    pr = props(shape)
    volume_nominais += pr["volume"]
    assinaturas.append((rot, pr["volume"], pr["cdg"]))
assinaturas.append(("fluido", volume_dominio - volume_nominais, None))

solidos = geompy.SubShapeAll(particao, SOLID)
if len(solidos) != len(assinaturas):
    raise RuntimeError("numero de solidos apos particao: {} (esperado {})".format(len(solidos), len(assinaturas)))
solido_rot = {}   # id transitorio do solido -> rotulo
solido_obj = {}   # rotulo -> objeto GEOM
for s in solidos:
    pr = props(s)
    achados = []
    for rot, vol, cdg in assinaturas:
        if cdg is None:
            continue
        if (abs(vol - pr["volume"]) <= 1.0e-6 * max(1.0, vol) and
                all(abs(a - b) <= 1.0e-6 for a, b in zip(cdg, pr["cdg"]))):
            achados.append(rot)
    if not achados:
        if abs(pr["volume"] - assinaturas[-1][1]) <= 1.0e-6 * assinaturas[-1][1]:
            achados = ["fluido"]
    if len(achados) != 1:
        raise RuntimeError("solido sem rotulo unico: {} {}".format(pr, achados))
    solido_rot[geompy.GetSubShapeID(particao, s)] = achados[0]
    solido_obj[achados[0]] = s
if sorted(solido_obj) != sorted(r for r, _, _ in assinaturas):
    raise RuntimeError("rotulos de solido duplicados ou ausentes")

# --------------------------------------------------------------------------
# Faces: assinatura, adjacencia por rotulo de solido
# --------------------------------------------------------------------------
vizinhos = {}      # id transitorio da face -> [rotulos]
face_obj = {}
for rot, s in solido_obj.items():
    for f in geompy.SubShapeAll(s, FACE):
        fid = geompy.GetSubShapeID(particao, f)
        vizinhos.setdefault(fid, []).append(rot)
        face_obj[fid] = f

faces = {}
for fid, f in face_obj.items():
    bb = geompy.BoundingBox(f, True)
    pr = props(f)
    ext = (bb[1] - bb[0], bb[3] - bb[2], bb[5] - bb[4])
    eixo = [e for e, v in zip("xyz", ext) if v < 1.0e-7]
    faces[fid] = {"bbox": [arred(v) for v in bb], "area": pr["area"], "cdg": pr["cdg"],
                  "eixo": eixo[0] if len(eixo) == 1 else None,
                  "viz": sorted(vizinhos[fid])}

corpos_de_zonas = {}   # corpo (laje/cobertura) -> zonas que o tocam
for fid, d in faces.items():
    zs = [r for r in d["viz"] if meta[r]["tipo"] == "zona"]
    for r in d["viz"]:
        if meta[r]["tipo"] in ("laje", "cobertura"):
            corpos_de_zonas.setdefault(r, set()).update(zs)


def dentro(v, a, b, tol=TOL):
    return min(a, b) - tol <= v <= max(a, b) + tol


def perto(a, b, tol=TOL):
    return abs(a - b) <= tol


def piso_da_cota(c_nome, z):
    ps = pisos_por_casa[c_nome]
    escolhido = ps[0]
    for p in ps:
        if z >= p["cota"] - TOL:
            escolhido = p
    return escolhido["nome"]


def sufixo_piso(c_nome, z):
    return ("_" + piso_da_cota(c_nome, z)) if len(pisos_por_casa[c_nome]) > 1 else ""


def orientacao(c, d):
    """Orientacao de uma face vertical da casa, pelo plano onde ela esta."""
    bb = d["bbox"]
    if d["eixo"] == "x":
        if perto(bb[0], c["x0"]):
            return "oeste"
        if perto(bb[0], c["x1"]):
            return "leste"
    if d["eixo"] == "y":
        if perto(bb[2], c["ya"]):
            return "sul"
        if perto(bb[2], c["yb"]):
            return "norte"
    return None


# --------------------------------------------------------------------------
# Entidades: definicao do ID estavel e do nome do grupo fisico
# --------------------------------------------------------------------------
entidades = {}     # id -> dict
auxiliares = {}    # nome -> dict
faces_sem_grupo = []

PAPEIS = {
    "parede_externa": ("parede", "envoltoria_externa", "nenhum"),
    "parede_interna": ("parede", "interface_interna", "nenhum"),
    "janela": ("janela", "envoltoria_externa", "exterior"),
    "porta": ("porta", "interface_interna", "nenhum"),
    "telhado": ("telhado", "envoltoria_externa", "nenhum"),
    "laje_cobertura": ("laje_cobertura", "envoltoria_externa", "nenhum"),
    "piso": ("piso", "envoltoria_externa", "nenhum"),
    "laje": ("laje", "interface_interna", "nenhum"),
    "escada": ("escada", "interface_interna", "nenhum"),
    "garagem": ("garagem", "dominio_externo", "nenhum"),
    "calcada": ("calcada", "dominio_externo", "nenhum"),
    "rua": ("rua", "dominio_externo", "nenhum"),
    "terreno": ("terreno", "dominio_externo", "nenhum"),
    "fronteira_dominio": ("fronteira_dominio", "dominio_externo", "nenhum"),
}


def registra(ent_id, grupo, tipo_chave, fid, lado=None, origem_nome="convencao-D93", piso=None):
    e = entidades.setdefault(ent_id, {"id": ent_id, "grupo": grupo, "origem_nome_grupo": origem_nome,
                                      "chave": tipo_chave, "faces": [], "lados": {}})
    if e["grupo"] != grupo:
        raise RuntimeError("grupo inconsistente em " + ent_id)
    if piso is not None:
        e["piso"] = piso
    e["faces"].append(fid)
    if lado:
        e["lados"].setdefault(lado, []).append(fid)


def nome_proposto(ent_id):
    return "ent__" + ent_id[len("entidade:"):].replace("/", "__")


def aux(nome, fid, motivo):
    a = auxiliares.setdefault(nome, {"grupo": nome, "motivo": motivo, "faces": [], "lados": {}})
    a["faces"].append(fid)


def janela_da_face(c_nome, d):
    """Janela cujo retangulo contem a caixa da face (nao o centroide: uma
    parede com vao teria o centroide dentro do vao)."""
    bb = d["bbox"]
    for patch, dado in janelas.items():
        if dado["casa"] != c_nome:
            continue
        for mn, mx in dado["caixas_m"]:
            if (bb[0] >= mn[0] - TOL and bb[1] <= mx[0] + TOL and bb[2] >= mn[1] - TOL
                    and bb[3] <= mx[1] + TOL and bb[4] >= mn[2] - TOL and bb[5] <= mx[2] + TOL):
                return patch, dado
    return None, None


for fid, d in sorted(faces.items(), key=lambda kv: kv[1]["cdg"]):
    viz = d["viz"]
    tipos = [meta[r]["tipo"] for r in viz]
    cx, cy, cz = d["cdg"]
    atribuida = False

    if len(viz) == 1:
        r = viz[0]
        t = meta[r]["tipo"]
        if t == "zona" and d["eixo"] == "z" and perto(d["bbox"][4], 0.0):
            c_nome = meta[r]["casa"]
            registra("entidade:{}/terreo/piso/piso-solo".format(c_nome.lower()),
                     None, "piso", fid, origem_nome="id-estavel-normalizado")
            atribuida = True
        elif t == "fluido":
            bb = d["bbox"]
            if d["eixo"] == "z" and perto(bb[4], 0.0):
                achou = None
                for nome_r, rect in solo_rects.items():
                    if (perto(bb[0], rect[0]) and perto(bb[1], rect[1]) and
                            perto(bb[2], rect[2]) and perto(bb[3], rect[3])):
                        achou = nome_r
                if achou is None:
                    registra("entidade:dominio/terreno-grama", "terreno_grama", "terreno", fid)
                elif achou == "rua_asfalto":
                    registra("entidade:dominio/rua-asfalto", "rua_asfalto", "rua", fid)
                elif achou.startswith("calcada"):
                    registra("entidade:dominio/calcada", "calcada", "calcada", fid)
                else:
                    registra("entidade:dominio/garagem-" + achou[-1].lower(), achou, "garagem", fid)
                atribuida = True
            else:
                lado = None
                if d["eixo"] == "x" and perto(bb[0], dimensoes["x"][0]):
                    lado = "oeste"
                elif d["eixo"] == "x" and perto(bb[0], dimensoes["x"][1]):
                    lado = "leste"
                elif d["eixo"] == "y" and perto(bb[2], dimensoes["y"][0]):
                    lado = "sul"
                elif d["eixo"] == "y" and perto(bb[2], dimensoes["y"][1]):
                    lado = "norte"
                elif d["eixo"] == "z" and perto(bb[4], dimensoes["z"][1]):
                    lado = "topo"
                if lado:
                    registra("entidade:dominio/fronteira-" + lado, lado, "fronteira_dominio", fid)
                    atribuida = True

    elif len(viz) == 2 and "fluido" in viz:
        r = [x for x in viz if x != "fluido"][0]
        t = meta[r]["tipo"]
        c_nome = meta[r]["casa"]
        c = CASAS[c_nome]
        ori = orientacao(c, d) if d["eixo"] in ("x", "y") else None
        suf = sufixo_piso(c_nome, cz)
        piso = piso_da_cota(c_nome, cz)
        if ori is not None:
            patch, dado = (janela_da_face(c_nome, d) if t == "zona" else (None, None))
            if patch:
                p_nome = "terreo" if dado["pavimento"] == 0 else "superior"
                registra("entidade:{}/{}/janela/janela-{}".format(c_nome.lower(), p_nome, ori),
                         patch, "janela", fid, piso=p_nome)
            else:
                registra("entidade:{}/{}/parede/parede-{}".format(c_nome.lower(), piso, ori),
                         "casa_{}_parede_{}{}".format(c_nome, ori, suf), "parede_externa", fid, piso=piso)
            atribuida = True
        elif t == "cobertura":
            topo = pisos_por_casa[c_nome][-1]["nome"]
            if c["cobertura"] == "laje_exposta" and d["eixo"] == "z":
                registra("entidade:{}/{}/laje-cobertura/laje-cobertura".format(c_nome.lower(), topo),
                         "casa_{}_laje_cobertura".format(c_nome), "laje_cobertura", fid)
                atribuida = True
            elif c["cobertura"] != "laje_exposta":
                lado = "cumeeira" if d["eixo"] == "z" else ("oeste" if cx < c["xm"] else "leste")
                registra("entidade:{}/{}/telhado/{}".format(
                    c_nome.lower(), topo, lado if lado == "cumeeira" else "telhado-" + lado),
                         "casa_{}_telhado_{}".format(c_nome, lado), "telhado", fid)
                atribuida = True

    elif len(viz) == 2:
        r1, r2 = viz
        t1, t2 = meta[r1]["tipo"], meta[r2]["tipo"]
        zs = [r for r in viz if meta[r]["tipo"] == "zona"]
        if t1 == "zona" and t2 == "zona":
            m1, m2 = meta[r1], meta[r2]
            if d["eixo"] == "z":
                for esc in escadas_def:
                    a0, a1, b0, b1 = esc["caixa_global"]
                    bb = d["bbox"]
                    if (perto(bb[0], a0) and perto(bb[1], a1) and perto(bb[2], b0) and perto(bb[3], b1)
                            and perto(bb[4], esc["z"])):
                        registra(esc["id"], None, "escada", fid,
                                 origem_nome="id-estavel-normalizado")
                        atribuida = True
            else:
                porta = None
                bb = d["bbox"]
                for p in portas_def:
                    eixo, coord, a0, a1, z0, z1 = p["retangulo"]
                    ao0, ao1 = (bb[2], bb[3]) if eixo == "x" else (bb[0], bb[1])
                    pos = bb[0] if eixo == "x" else bb[2]
                    # a face e a porta se sua caixa cabe no retangulo da porta
                    # (uma parede com vao tem o centroide dentro do vao)
                    if (d["eixo"] == eixo and perto(pos, coord) and ao0 >= a0 - TOL and ao1 <= a1 + TOL
                            and bb[4] >= z0 - TOL and bb[5] <= z1 + TOL):
                        porta = p
                if porta is not None:
                    registra(porta["id"], None, "porta", fid, origem_nome="id-estavel-normalizado")
                    atribuida = True
                else:
                    for pa in paredes_def:
                        a, b, e, f2 = pa["segmento"]
                        if d["eixo"] == "x" and perto(a, e) and perto(cx, a) and dentro(cy, b, f2) \
                                and dentro(cz, pa["z0"], pa["z1"]):
                            registra(pa["id"], None, "parede_interna", fid, origem_nome="id-estavel-normalizado")
                            atribuida = True
                        elif d["eixo"] == "y" and perto(b, f2) and perto(cy, b) and dentro(cx, a, e) \
                                and dentro(cz, pa["z0"], pa["z1"]):
                            registra(pa["id"], None, "parede_interna", fid, origem_nome="id-estavel-normalizado")
                            atribuida = True
        elif ("zona" in (t1, t2)) and ("laje" in (t1, t2)):
            laje = r1 if t1 == "laje" else r2
            zona = r2 if t1 == "laje" else r1
            if d["eixo"] == "z":
                lado = "inferior" if perto(d["bbox"][4], meta[laje]["z0"]) else "superior"
                registra(laje, None, "laje", fid, lado=lado, origem_nome="id-estavel-normalizado")
                atribuida = True
            else:
                aux("aux__vao_escada__" + zona.replace(":", "__").replace("/", "__"), fid,
                    "faces laterais do vao de escada na laje, sem entidade no manifesto")
                atribuida = True
        elif ("zona" in (t1, t2)) and ("cobertura" in (t1, t2)):
            zona = r1 if t1 == "zona" else r2
            aux("aux__teto__" + zona.replace(":", "__").replace("/", "__"), fid,
                "teto da zona contra o corpo da cobertura, sem entidade no manifesto")
            atribuida = True
        elif t1 == "laje" and t2 == "laje":
            aux("aux__laje_laje__" + meta[r1]["casa"].lower(), fid,
                "face lateral entre lajes vizinhas, sem entidade no manifesto")
            atribuida = True

    if not atribuida:
        faces_sem_grupo.append(fid)

# nomes de grupo das entidades sem convencao previa e checagem de unicidade
for ent_id, e in entidades.items():
    if e["grupo"] is None:
        e["grupo"] = nome_proposto(ent_id)
nomes = [e["grupo"] for e in entidades.values()] + list(auxiliares)
if len(nomes) != len(set(nomes)):
    raise RuntimeError("nomes de grupo duplicados")

# --------------------------------------------------------------------------
# Medicoes por entidade
# --------------------------------------------------------------------------
def rect_zona(z):
    return meta[z]["retangulo_global"]


def area_telhas_por_zona(e, ent_id):
    """Distribui a area medida de cada face telhada pelas zonas sob sua projecao.

    As faces deste telhado E4 sao retangulos planos alinhados aos eixos; a
    projecao XY de sua caixa e, portanto, a pegada exata da face.
    """
    partes = ent_id[len("entidade:"):].split("/")
    if len(partes) != 4 or partes[2] != "telhado":
        raise RuntimeError("id de telhado inesperado: " + ent_id)
    casa, piso = partes[0].upper(), partes[1]
    por_zona = {}
    for fid in e["faces"]:
        d = faces[fid]
        bb = d["bbox"]
        x0, x1, y0, y1 = bb[0], bb[1], bb[2], bb[3]
        area_proj_face = (x1 - x0) * (y1 - y0)
        if area_proj_face <= TOL:
            raise RuntimeError("face de telhado sem area projetada: " + ent_id)
        area_proj_partida = 0.0
        for zona, dados_zona in meta.items():
            if (dados_zona["tipo"] != "zona" or dados_zona["casa"] != casa or
                    dados_zona["piso"] != piso):
                continue
            zx0, zy0, zx1, zy1 = rect_zona(zona)
            dx = min(x1, zx1) - max(x0, zx0)
            dy = min(y1, zy1) - max(y0, zy0)
            if dx <= TOL or dy <= TOL:
                continue
            area_proj = dx * dy
            area_proj_partida += area_proj
            parte = por_zona.setdefault(zona, {
                "area_projetada_m2": 0.0,
                "area_superficie_m2": 0.0,
            })
            parte["area_projetada_m2"] += area_proj
            parte["area_superficie_m2"] += d["area"] * area_proj / area_proj_face
        if abs(area_proj_partida - area_proj_face) > 1.0e-6 * max(1.0, area_proj_face):
            raise RuntimeError("zonas nao cobrem exatamente a projecao da face: " + ent_id)
    if not por_zona:
        raise RuntimeError("superficie de telhado sem zona sob sua projecao: " + ent_id)
    return {
        zona: {chave: arred(valor, 9) for chave, valor in sorted(areas.items())}
        for zona, areas in sorted(por_zona.items())
    }


def sobreposicao_planta(bb, z):
    x0, y0, x1, y1 = rect_zona(z)
    ok = True
    for lo, hi, r0, r1 in ((bb[0], bb[1], x0, x1), (bb[2], bb[3], y0, y1)):
        if hi - lo > TOL:
            ok = ok and (min(hi, r1) - max(lo, r0) > TOL)
        else:
            ok = ok and (r0 - TOL <= lo <= r1 + TOL)
    return ok


def sig_face(fid):
    d = faces[fid]
    return {"cdg": [arred(v) for v in d["cdg"]], "area": arred(d["area"]), "bbox": d["bbox"]}


def mede(e):
    """Zonas conectadas medidas: adjacencia direta de face a zona; faces de
    corpo (banda, gable, telhado) entram por projecao em planta; ``via_corpo``
    junta todas as zonas que tocam o mesmo corpo. A banda de laje de uma
    parede externa toca os dois pavimentos; fica no pavimento da entidade
    (convencao D93: cota < 3,0 m e terreo)."""
    diretas, corpo, proj, origem = set(), set(), set(), set()
    for fid in e["faces"]:
        d = faces[fid]
        origem.update(d["viz"])
        zs = [r for r in d["viz"] if meta[r]["tipo"] == "zona"]
        if zs:
            diretas.update(zs)
            continue
        for r in d["viz"]:
            if meta[r]["tipo"] in ("laje", "cobertura"):
                for z in corpos_de_zonas.get(r, set()):
                    if e.get("piso") and meta[z]["piso"] != e["piso"]:
                        continue
                    corpo.add(z)
                    if sobreposicao_planta(d["bbox"], z):
                        proj.add(z)
    return sorted(diretas | proj), sorted(diretas | corpo), sorted(origem)


def monta_registro(chave_id, e, aux_flag=False):
    zonas, via_corpo, origem = mede(e)
    area_por_zona = area_telhas_por_zona(e, chave_id) if chave_id and "/telhado/" in chave_id else None
    if area_por_zona is not None:
        zonas = sorted(area_por_zona)
    reg = {
        "id": chave_id if not aux_flag else None,
        "grupo_fisico_salome": e["grupo"],
        "origem_nome_grupo": e.get("origem_nome_grupo", "auxiliar"),
        "n_faces": len(e["faces"]),
        "area_m2": arred(sum(faces[f]["area"] for f in e["faces"]), 6),
        "zonas_conectadas": zonas,
        "zonas_via_corpo": via_corpo,
        "volumes_de_origem": origem,
        "faces": sorted((sig_face(f) for f in e["faces"]), key=lambda s: (s["cdg"], s["area"])),
        "estado": "materializado",
    }
    if area_por_zona is not None:
        reg["zonas_cobertas"] = zonas
        reg["area_por_zona_m2"] = area_por_zona
        reg["metodo_area_por_zona"] = (
            "projecao XY de faces planas retangulares; area real distribuida "
            "proporcionalmente a area projetada"
        )
    if e["lados"]:
        reg["area_por_lado_m2"] = {k: arred(sum(faces[f]["area"] for f in v), 6) for k, v in sorted(e["lados"].items())}
        reg["area_m2"] = reg["area_por_lado_m2"].get("inferior", reg["area_m2"])
        reg["area_soma_faces_m2"] = arred(sum(faces[f]["area"] for f in e["faces"]), 6)
    return reg


inventario_entidades = []
for ent_id in sorted(entidades):
    e = entidades[ent_id]
    tipo, pt, pv = PAPEIS[e["chave"]]
    reg = monta_registro(ent_id, e)
    reg.update({"tipo": tipo, "subtipo": e["chave"], "papel_termico": pt, "papel_ventilatorio": pv})
    if e["chave"] == "escada":
        reg["geometria_representada"] = "abertura_horizontal"
        reg["limitacao_geometrica"] = (
            "o grupo representa o vao medido na laje, nao os degraus, lances ou o corpo da escada"
        )
    inventario_entidades.append(reg)

inventario_aux = []
for nome in sorted(auxiliares):
    a = auxiliares[nome]
    reg = monta_registro(None, a, aux_flag=True)
    reg["motivo"] = a["motivo"]
    inventario_aux.append(reg)

# Toda entidade do manifesto aparece no inventario. Relacoes sem superficie
# fisica propria ficam explicitamente sem grupo.
ids_materializados = set(e["id"] for e in inventario_entidades)
for ent_id in sorted(set(manifesto_por_id) - ids_materializados):
    ent = manifesto_por_id[ent_id]
    zonas = sorted(ent["zonas_conectadas"])
    base = {
        "id": ent_id,
        "grupo_fisico_salome": None,
        "origem_nome_grupo": None,
        "tipo": ent["tipo"],
        "subtipo": ent["tipo"],
        "papel_termico": ent["papel_termico"],
        "papel_ventilatorio": ent["papel_ventilatorio"],
        "n_faces": 0,
        "area_m2": None,
        "zonas_conectadas": zonas,
        "zonas_via_corpo": [],
        "volumes_de_origem": zonas,
        "faces": [],
    }
    if ent["tipo"] == "interface" and ent_id.startswith("interface:"):
        base.update({
            "estado": "relacao_logica_sem_superficie_unica",
            "conectividade_estado": "relacao_declarada_no_manifesto; sem face CAD propria",
            "motivo_pendente": (
                "o ID descreve um par de zonas, nao uma superficie fisica unica; "
                "as superficies que materializam a interface tem IDs proprios"
            ),
        })
    else:
        raise RuntimeError("entidade do manifesto sem geometria ou estado permitido: " + ent_id)
    inventario_entidades.append(base)
inventario_entidades.sort(key=lambda e: e["id"])
if set(e["id"] for e in inventario_entidades) != set(manifesto_por_id):
    raise RuntimeError("inventario nao cobre exatamente os IDs do manifesto")

# --------------------------------------------------------------------------
# Grupos GEOM (faces por entidade/aux; solidos por volume)
# --------------------------------------------------------------------------
def cria_grupo(tipo_shape, ids, nome):
    g = geompy.CreateGroup(particao, tipo_shape)
    geompy.UnionIDs(g, ids)
    geompy.addToStudyInFather(particao, g, nome)
    return g


for e in entidades.values():
    cria_grupo(FACE, e["faces"], e["grupo"])
for nome, a in auxiliares.items():
    cria_grupo(FACE, a["faces"], nome)
inventario_volumes = []
for rot, s in sorted(solido_obj.items()):
    pr = props(s)
    bb = geompy.BoundingBox(s, True)
    nome_g = "vol__" + rot.replace(":", "__").replace("/", "__")
    ids_faces = [f for f, d in faces.items() if rot in d["viz"]]
    cria_grupo(SOLID, [geompy.GetSubShapeID(particao, s)], nome_g)
    t = meta[rot]["tipo"]
    inventario_volumes.append({
        "rotulo": rot, "grupo_fisico_salome": nome_g,
        "tipo_volume": "ar" if t in ("zona", "fluido") else "solido",
        "volume_m3": arred(pr["volume"], 6),
        "volume_nominal_m3": arred(meta[rot]["volume_nominal"], 6) if t == "zona" else None,
        "cdg": [arred(v) for v in pr["cdg"]],
        "bbox": [arred(v) for v in bb],
        "n_faces": len(ids_faces),
    })

contagem_grupos = len(entidades) + len(auxiliares) + len(solido_rot)
multiplas = []
contagem_faces = {}
for e in list(entidades.values()) + list(auxiliares.values()):
    for f in e["faces"]:
        contagem_faces[f] = contagem_faces.get(f, 0) + 1
multiplas = [f for f, n in contagem_faces.items() if n > 1]

# --------------------------------------------------------------------------
# Verificacoes topologicas basicas
# --------------------------------------------------------------------------
faces_por_n = {}
for d in faces.values():
    faces_por_n[len(d["viz"])] = faces_por_n.get(len(d["viz"]), 0) + 1

saida = {
    "formato": "inventario-estrutural-cad-e4-0.2",
    "fonte": {"arquitetura": "geometria/arquitetura_e4.json",
              "arquitetura_sha256": sha256_arquivo(ARQ_ARQUITETURA),
              "manifesto": "geometria/manifestos/E4_salome_cumeeira1m.json",
              "manifesto_sha256": sha256_arquivo(ARQ_MANIFESTO),
              "parametros_sha256": sha256_arquivo(os.path.join(RAIZ, "geometria", "parametros.json")),
              "janelas_sha256": sha256_arquivo(os.path.join(RAIZ, "geometria", "janelas_piloto.json")),
              "cumeeira_plana_m": CUMEEIRA_LARGURA},
    "brep": {"arquivo": "e4_casas_cad.brep", "sha256": brep_sha, "valido_CheckShape": valido,
             "n_solidos": len(solidos), "n_faces": len(faces)},
    "script": {"arquivo": "geometria/cad_salome_e4/gera_cad_e4_salome.py",
               "sha256": sha256_arquivo(os.path.abspath(__file__))},
    "cobertura_de_faces": {
        "faces_total": len(faces),
        "faces_com_grupo_entidade_ou_aux": len(contagem_faces),
        "faces_sem_grupo": len(faces_sem_grupo),
        "faces_em_mais_de_um_grupo": len(multiplas),
        "faces_por_numero_de_solidos_vizinhos": {str(k): v for k, v in sorted(faces_por_n.items())},
        "sem_grupo": [dict(sig_face(f), vizinhos=faces[f]["viz"]) for f in faces_sem_grupo],
    },
    "volume_dominio_m3": arred(volume_dominio, 6),
    "soma_volumes_solidos_m3": arred(sum(v["volume_m3"] for v in inventario_volumes), 6),
    "volumes": inventario_volumes,
    "entidades": inventario_entidades,
    "grupos_auxiliares": inventario_aux,
    "n_grupos_face": len(entidades) + len(auxiliares),
    "n_grupos_solido": len(solido_rot),
}
with open(ARQ_INV, "w") as f:
    json.dump(saida, f, indent=1, sort_keys=True, ensure_ascii=False)
    f.write("\n")

# Vizinhanca por face (rotulos dos solidos que a tocam, da topologia do BREP):
# insumo da atribuicao face -> zona por construcao. Arquivo a parte, para o
# inventario acima continuar byte a byte igual.
grupos_viz = {}
for e in list(entidades.values()) + list(auxiliares.values()):
    grupos_viz[e["grupo"]] = sorted(
        (dict(sig_face(f), vizinhos=faces[f]["viz"]) for f in e["faces"]),
        key=lambda s: (s["cdg"], s["area"]))
with open(ARQ_VIZ, "w") as f:
    json.dump({"formato": "faces-vizinhos-cad-e4-0.1", "brep_sha256": brep_sha,
               "grupos": grupos_viz}, f, indent=1, sort_keys=True, ensure_ascii=False)
    f.write("\n")

ok_hdf = salome.myStudy.SaveAs(ARQ_HDF, False, False)
if not ok_hdf or not os.path.isfile(ARQ_HDF):
    raise RuntimeError("SALOME nao salvou o estudo HDF: " + ARQ_HDF)

print("BREP: {} sha256={}".format(ARQ_BREP, brep_sha))
print("valido={} solidos={} faces={} entidades={} aux={} sem_grupo={} multiplas={}".format(
    valido, len(solidos), len(faces), len(inventario_entidades), len(auxiliares), len(faces_sem_grupo), len(multiplas)))
print("inventario: " + ARQ_INV)
