"""Verifica, em sessao SALOME nova, o BREP e o estudo HDF gerados por
gera_cad_e4_salome.py contra o inventario estrutural.

    SALOME_CAD_ARTEFATOS=<dir> salome start -t verifica_cad_e4_salome.py

Confere: (1) o BREP abre e e valido; (2) contagem de solidos e de faces e
numero de solidos vizinhos por face; (3) volumes; (4) toda face do inventario
existe uma unica vez no BREP, achada por assinatura GEOMETRICA (centroide, area,
caixa) e nao por indice; (5) o HDF reabre e cada grupo contem exatamente as
faces (ou o solido) que o inventario lhe atribui. Escreve
verificacao_brep_hdf.json no mesmo diretorio. Nao gera malha.
"""
from __future__ import print_function

import hashlib
import json
import os

import salome
salome.salome_init()

from salome.geom import geomBuilder

ARTEFATOS = os.environ.get("SALOME_CAD_ARTEFATOS")
if not ARTEFATOS:
    raise RuntimeError("defina SALOME_CAD_ARTEFATOS")
BREP = os.path.join(ARTEFATOS, "e4_casas_cad.brep")
HDF = os.path.join(ARTEFATOS, "e4_casas_cad.hdf")
INV = os.path.join(ARTEFATOS, "inventario_estrutural.json")
SAIDA = os.path.join(ARTEFATOS, "verificacao_brep_hdf.json")
TOL = 1.0e-6

with open(INV) as f:
    inv = json.load(f)
resultado = {"formato": "verificacao-cad-e4-0.1", "itens": []}


def item(nome, ok, detalhe=""):
    resultado["itens"].append({"verificacao": nome, "ok": bool(ok), "detalhe": detalhe})
    print(("OK   " if ok else "FALHA"), nome, detalhe)


def sha256(caminho):
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def assinatura(g, f):
    bb = g.BoundingBox(f, True)
    cdg = g.PointCoordinates(g.MakeCDG(f))
    return (list(cdg), g.BasicProperties(f)[1], list(bb))


def casa(sa, sb):
    return (all(abs(a - b) <= TOL for a, b in zip(sa[0], sb[0])) and
            abs(sa[1] - sb[1]) <= TOL * max(1.0, sa[1]) and
            all(abs(a - b) <= TOL for a, b in zip(sa[2], sb[2])))


# HDF primeiro: o ImportBREP abaixo cria no estudo um objeto de mesmo nome
# (e4_casas_cad), e a busca por nome pegaria o objeto errado.
ok_open = salome.myStudy.Open(HDF)
item("estudo HDF reaberto", ok_open)
geompy = geomBuilder.New()
achados = salome.myStudy.FindObjectByName("e4_casas_cad", "GEOM")
pai = achados[0].GetObject() if achados else None
item("objeto e4_casas_cad no HDF", pai is not None)
grupos = geompy.GetGroups(pai) if pai is not None else []
por_nome = {g.GetName(): g for g in grupos}
esperados = {}
for e in inv["entidades"] + inv["grupos_auxiliares"]:
    nome = e.get("grupo_fisico_salome")
    if nome:
        esperados[nome] = [(fc["cdg"], fc["area"], fc["bbox"]) for fc in e["faces"]]
for v in inv["volumes"]:
    esperados[v["grupo_fisico_salome"]] = None
item("grupos do HDF = grupos do inventario", sorted(por_nome) == sorted(esperados),
     "{} no HDF, {} no inventario; extras={} ausentes={}".format(
         len(por_nome), len(esperados), sorted(set(por_nome) - set(esperados))[:5],
         sorted(set(esperados) - set(por_nome))[:5]))
divergentes = []
for nome, sigs in esperados.items():
    g = por_nome.get(nome)
    if g is None:
        divergentes.append(nome)
        continue
    subs = [geompy.GetSubShape(pai, [i]) for i in geompy.GetObjectIDs(g)]
    if sigs is None:
        ok = len(subs) == 1 and "SOLID" in str(subs[0].GetShapeType())
    else:
        sa = [assinatura(geompy, s) for s in subs]
        ok = (len(sa) == len(sigs) and all(sum(1 for b in sa if casa(a, b)) == 1 for a in sigs)
              and all("FACE" in str(s.GetShapeType()) for s in subs))
    if not ok:
        divergentes.append(nome)
item("cada grupo do HDF contem exatamente as faces/solido do inventario",
     not divergentes, "divergentes: {}".format(divergentes[:5]))
sem_grupo = [e for e in inv["entidades"] if not e.get("grupo_fisico_salome")]
sem_grupo_ok = all(
    (e["tipo"] == "interface" and e["estado"] == "relacao_logica_sem_superficie_unica"
     and not e["faces"] and e.get("area_m2") is None)
    for e in sem_grupo
)
item("entidades logicas sem grupo estao explicitamente classificadas", sem_grupo_ok,
     "{} sem grupo; IDs={}".format(len(sem_grupo), [e["id"] for e in sem_grupo[:5]]))
escadas = [e for e in inv["entidades"] if e["tipo"] == "escada"]
escada_ok = (
    len(escadas) == 1 and
    escadas[0].get("estado") == "materializado" and
    escadas[0].get("geometria_representada") == "abertura_horizontal" and
    escadas[0].get("grupo_fisico_salome") ==
    "ent__" + escadas[0]["id"][len("entidade:"):].replace("/", "__") and
    escadas[0].get("n_faces", 0) > 0 and
    escadas[0].get("area_m2", 0) > 0
)
item("escada mapeada ao grupo semantico da abertura medida", escada_ok,
     "{}".format([(e["grupo_fisico_salome"], e["area_m2"]) for e in escadas]))


geompy = geomBuilder.New()
item("sha256 do BREP igual ao do inventario", sha256(BREP) == inv["brep"]["sha256"], sha256(BREP))
brep = geompy.ImportBREP(BREP)
item("BREP importado", brep is not None)
item("CheckShape do BREP", geompy.CheckShape(brep))
solidos = geompy.SubShapeAll(brep, geompy.ShapeType["SOLID"])
faces = geompy.SubShapeAll(brep, geompy.ShapeType["FACE"])
item("numero de solidos", len(solidos) == inv["brep"]["n_solidos"], "{} (inventario {})".format(
    len(solidos), inv["brep"]["n_solidos"]))
item("numero de faces", len(faces) == inv["brep"]["n_faces"], "{} (inventario {})".format(
    len(faces), inv["brep"]["n_faces"]))
vol_total = sum(geompy.BasicProperties(s)[2] for s in solidos)
item("soma dos volumes dos solidos = volume do dominio",
     abs(vol_total - inv["volume_dominio_m3"]) <= 1.0e-6 * inv["volume_dominio_m3"],
     "{} vs {}".format(vol_total, inv["volume_dominio_m3"]))

# faces por numero de solidos vizinhos (conformidade da particao)
cont = {}
for s in solidos:
    for f in geompy.SubShapeAll(s, geompy.ShapeType["FACE"]):
        fid = geompy.GetSubShapeID(brep, f)
        cont[fid] = cont.get(fid, 0) + 1
hist = {}
for n in cont.values():
    hist[str(n)] = hist.get(str(n), 0) + 1
esperado = inv["cobertura_de_faces"]["faces_por_numero_de_solidos_vizinhos"]
item("toda face tem 1 ou 2 solidos vizinhos e o histograma bate",
     hist == esperado and set(hist) <= {"1", "2"}, "{} (inventario {})".format(hist, esperado))

# assinaturas do inventario existem uma unica vez no BREP
sigs_brep = [assinatura(geompy, f) for f in faces]
todas = []
for e in inv["entidades"] + inv["grupos_auxiliares"]:
    for fc in e["faces"]:
        todas.append((e["grupo_fisico_salome"], (fc["cdg"], fc["area"], fc["bbox"])))
item("faces do inventario = faces do BREP", len(todas) == len(faces), "{} vs {}".format(len(todas), len(faces)))
ruins = []
for grupo, sig in todas:
    n = sum(1 for sb in sigs_brep if casa(sig, sb))
    if n != 1:
        ruins.append((grupo, n))
item("cada face do inventario casa uma unica face do BREP (por assinatura)", not ruins, str(ruins[:5]))

resultado["todos_ok"] = all(i["ok"] for i in resultado["itens"])
resultado["brep_sha256"] = inv["brep"]["sha256"]
with open(SAIDA, "w") as f:
    json.dump(resultado, f, indent=1, ensure_ascii=False)
    f.write("\n")
print("todos_ok=" + str(resultado["todos_ok"]))
