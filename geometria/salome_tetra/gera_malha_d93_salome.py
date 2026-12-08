"""Malha no SALOME o fluido exterior D93 e exporta UNV com grupos semanticos.

Uso em lote::

    SALOME_BREP=... SALOME_UNV=... salome -t gera_malha_d93_salome.py

O BREP e o solido de ar criado por ``gera_geometria_d93_salome.py``. Os
grupos sao criados no SMESH a partir das faces de fronteira da malha SALOME e
recebem os nomes de patch D93. A classificacao usa somente coordenadas
parametricas; nao usa indices como identidade semantica.
"""
from __future__ import print_function

import os
import sys

import salome
salome.salome_init()

from salome.geom import geomBuilder
from salome.smesh import smeshBuilder
import SMESH


BREP = os.environ.get("SALOME_BREP")
DESTINO = os.environ.get("SALOME_UNV")
TAMANHO = float(os.environ.get("SALOME_MAX_SIZE", "8.0"))
TAMANHOS_LOCAIS = [float(os.environ.get("SALOME_MAX_SIZE_L1", "4.0")),
                   float(os.environ.get("SALOME_MAX_SIZE_L2", "2.0")),
                   float(os.environ.get("SALOME_MAX_SIZE_L3", "1.0"))]
ESTRATEGIA = os.environ.get("SALOME_ESTRATEGIA", "superficie")
PASSOS_OTIMIZACAO = int(os.environ.get("SALOME_PASSOS_OTIMIZACAO", "8"))
MESHER = os.environ.get("SALOME_MESHER", "netgen")
if not BREP or not os.path.isfile(BREP):
    raise RuntimeError("defina SALOME_BREP para um BREP existente")
if not DESTINO:
    raise RuntimeError("defina SALOME_UNV para um destino novo")
if os.path.exists(DESTINO):
    raise RuntimeError("destino UNV ja existe: " + DESTINO)
if TAMANHO <= 0.0 or any(tamanho <= 0.0 or tamanho > TAMANHO
                         for tamanho in TAMANHOS_LOCAIS):
    raise RuntimeError("tamanhos SALOME invalidos")
if ESTRATEGIA not in ("superficie", "superficie_integrada", "volumes", "envelopes", "envelopes_duplos"):
    raise RuntimeError("SALOME_ESTRATEGIA deve ser superficie, superficie_integrada, volumes, envelopes ou envelopes_duplos")
if MESHER not in ("netgen", "mgtetra", "mgtetra_superficie_netgen"):
    raise RuntimeError("SALOME_MESHER deve ser netgen, mgtetra ou mgtetra_superficie_netgen")
if PASSOS_OTIMIZACAO < 0:
    raise RuntimeError("SALOME_PASSOS_OTIMIZACAO deve ser nao negativo")

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(RAIZ, "geometria"))
import gera_geometria as gg
import gera_janelas_piloto as jp


def perto(valor, alvo, tolerancia=1.0e-6):
    return abs(valor - alvo) <= tolerancia


def dentro(valor, minimo, maximo, tolerancia=1.0e-6):
    return minimo - tolerancia <= valor <= maximo + tolerancia


parametros = gg.le_parametros()
dim = gg.dimensoes(parametros)
casas_info = gg.le_casas()
casas = dict((nome, gg.casa_geometria(nome, casas_info[nome], parametros, dim))
             for nome in gg.CASAS_POR_CENARIO["E4"])
janelas = jp.janelas(jp.configura())


def patch_da_casa(x, y, z):
    """Retorna o patch D93 de uma face de obstaculo ou None."""
    for nome in "ABCD":
        casa = casas[nome]
        orientacao = None
        if perto(x, casa["x0"]) and dentro(y, casa["ya"], casa["yb"]) and dentro(z, 0.0, casa["h"]):
            orientacao = "oeste"
        elif perto(x, casa["x1"]) and dentro(y, casa["ya"], casa["yb"]) and dentro(z, 0.0, casa["h"]):
            orientacao = "leste"
        elif (perto(y, casa["ya"]) and dentro(x, casa["x0"], casa["x1"])
              and dentro(z, 0.0, casa["h"] + casa["r"] *
                         (1.0 - abs(x - casa["xm"]) / casa["sv"]))):
            orientacao = "sul"
        elif (perto(y, casa["yb"]) and dentro(x, casa["x0"], casa["x1"])
              and dentro(z, 0.0, casa["h"] + casa["r"] *
                         (1.0 - abs(x - casa["xm"]) / casa["sv"]))):
            orientacao = "norte"
        if orientacao is not None:
            for janela_nome, dado in janelas.items():
                if dado["casa"] != nome or dado["orientacao"] != orientacao:
                    continue
                for minimo, maximo in dado["caixas_m"]:
                    if dentro(x, minimo[0], maximo[0]) and dentro(y, minimo[1], maximo[1]) and dentro(z, minimo[2], maximo[2]):
                        return janela_nome
            andar = ""
            if nome == "C":
                andar = "_terreo" if z < parametros["pe_direito_m"] + parametros["espessura_laje_m"] else "_superior"
            return "casa_{}_parede_{}{}".format(nome, orientacao, andar)
        if casa["cobertura"] == "laje_exposta":
            if perto(z, casa["h"]) and dentro(x, casa["x0"], casa["x1"]) and dentro(y, casa["ya"], casa["yb"]):
                return "casa_{}_laje_cobertura".format(nome)
        else:
            teto = casa["h"] + casa["r"] * (1.0 - abs(x - casa["xm"]) / casa["sv"])
            if dentro(x, casa["x0"], casa["x1"]) and dentro(y, casa["ya"], casa["yb"]) and perto(z, teto, 2.0e-6):
                lado = "oeste" if x < casa["xm"] else "leste"
                return "casa_{}_telhado_{}".format(nome, lado)
    return None


def patch_externo(x, y, z):
    if perto(z, dim["z"][1]):
        return "topo"
    if perto(y, dim["y"][0]):
        return "sul"
    if perto(y, dim["y"][1]):
        return "norte"
    if perto(x, dim["x"][0]):
        return "oeste"
    if perto(x, dim["x"][1]):
        return "leste"
    if perto(z, dim["z"][0]):
        return gg.material("E4", x, y, parametros, dim, list(casas.values()))
    return None


def interface_refino(x, y, z):
    """Interfaces CAD internas; nao sao fronteiras nem patches OF."""
    caixas = [(-52.0, 52.0, -76.0, 76.0, 44.0),
              (-37.0, 37.0, -61.0, 61.0, 30.0),
              (-22.0, 22.0, -46.0, 46.0, 16.0)]
    for x0, x1, y0, y1, z1 in caixas:
        if ((perto(x, x0) or perto(x, x1)) and dentro(y, y0, y1) and dentro(z, 0.0, z1)
                or (perto(y, y0) or perto(y, y1)) and dentro(x, x0, x1) and dentro(z, 0.0, z1)
                or perto(z, z1) and dentro(x, x0, x1) and dentro(y, y0, y1)):
            return True
    # Envelopes de transicao locais da variante SALOME. Essas faces sao
    # internas ao dominio e nunca podem tornar-se patches OpenFOAM.
    for casa in casas.values():
        for margem in (1.0, 4.0):
            x0, x1 = casa["x0"] - margem, casa["x1"] + margem
            y0, y1 = casa["ya"] - margem, casa["yb"] + margem
            z1 = casa["h"] + casa["r"] + margem
            if ((perto(x, x0) or perto(x, x1)) and dentro(y, y0, y1) and dentro(z, 0.0, z1)
                    or (perto(y, y0) or perto(y, y1)) and dentro(x, x0, x1) and dentro(z, 0.0, z1)
                    or perto(z, z1) and dentro(x, x0, x1) and dentro(y, y0, y1)):
                return True
    return False


geompy = geomBuilder.New()
fluido = geompy.ImportBREP(BREP)
geompy.addToStudy(fluido, "fluido_exterior_d93")
smesh = smeshBuilder.New()
malha = smesh.Mesh(fluido, "malha_tetra_d93")
if MESHER in ("mgtetra", "mgtetra_superficie_netgen"):
    if ESTRATEGIA != "superficie":
        raise RuntimeError("MG-Tetra suporta nesta etapa somente SALOME_ESTRATEGIA=superficie")
    # MG-Tetra recebe uma pele triangular e aplica sua propria otimizacao
    # volumetrica. O modo BLSURF e o candidato de qualidade; o modo NETGEN
    # permite isolar a disponibilidade/licenca do volume MG-Tetra.
    from salome.GHS3DPlugin import GHS3DPluginBuilder
    if MESHER == "mgtetra":
        from salome.BLSURFPlugin import BLSURFPluginBuilder
        superficie = malha.Triangle(algo=BLSURFPluginBuilder.BLSURF)
        superficie.SetPhySize(TAMANHO)
        superficie.SetMinSize(0.5)
        superficie.SetMaxSize(TAMANHO)
        superficie.SetGradation(True, 1.30)
        superficie.SetElementType(0)
    else:
        segmento = malha.Segment()
        segmento.LocalLength(TAMANHO)
        superficie = malha.Triangle(algo=smeshBuilder.NETGEN_2D)
        superficie_parametros = superficie.Parameters()
        superficie_parametros.SetMaxSize(TAMANHO)
        superficie_parametros.SetMinSize(0.5)
        superficie_parametros.SetOptimize(1)
        superficie_parametros.SetGrowthRate(0.30)
        superficie_parametros.SetNbSurfOptSteps(PASSOS_OTIMIZACAO)
    faces_refinadas = 0
    for face in geompy.SubShapeAll(fluido, geompy.ShapeType["FACE"]):
        x, y, z = geompy.PointCoordinates(geompy.MakeCDG(face))
        if patch_da_casa(x, y, z) is None:
            continue
        if MESHER == "mgtetra":
            superficie.SetConstantSizeMap(face, TAMANHOS_LOCAIS[2])
        else:
            local = malha.Triangle(face, smeshBuilder.NETGEN_2D)
            local_parametros = local.Parameters()
            local_parametros.SetMaxSize(TAMANHOS_LOCAIS[2])
            local_parametros.SetMinSize(0.25)
            local_parametros.SetOptimize(1)
            local_parametros.SetGrowthRate(0.30)
            local_parametros.SetNbSurfOptSteps(PASSOS_OTIMIZACAO)
        faces_refinadas += 1
    if not faces_refinadas:
        raise RuntimeError("nenhuma face de casa selecionada para MG-CADSurf")
    tetra = malha.Tetrahedron(algo=GHS3DPluginBuilder.MG_Tetra)
    tetra.SetMinSize(0.5)
    tetra.SetMaxSize(TAMANHO)
    tetra.SetOptimizationLevel(GHS3DPluginBuilder.Strong_Optimization)
    tetra.SetToUseBoundaryRecoveryVersion(True)
    tetra.SetFEMCorrection(True)
elif ESTRATEGIA in ("volumes", "envelopes", "envelopes_duplos"):
    tetra = malha.Tetrahedron(algo=smeshBuilder.NETGEN_1D2D3D)
    opcoes = tetra.Parameters()
    opcoes.SetMaxSize(TAMANHO)
    opcoes.SetMinSize(min(0.5, TAMANHO / 4.0))
    opcoes.SetSecondOrder(0)
    opcoes.SetOptimize(1)
    # Os tres menores solidos CAD sao, por construcao, os niveis 3, 2 e 1.
    solidos = geompy.SubShapeAll(fluido, geompy.ShapeType["SOLID"])
    if ESTRATEGIA == "volumes" and len(solidos) != 4:
        raise RuntimeError("esperados 4 subdominios CAD, obtidos {}".format(len(solidos)))
    ordenados = sorted(solidos, key=lambda solido: geompy.BasicProperties(solido)[2])
    if ESTRATEGIA == "volumes":
        tamanhos_por_solido = TAMANHOS_LOCAIS[::-1]
    elif ESTRATEGIA == "envelopes":
        if len(solidos) != 5:
            raise RuntimeError("esperados 5 subdominios de envelope, obtidos {}".format(len(solidos)))
        tamanhos_por_solido = [TAMANHOS_LOCAIS[2]] * 4 + [TAMANHO]
    else:
        # As fusoes podem unir envelopes de casas vizinhas. Classifica-se por
        # volume: cascas internas sao pequenas, aneis intermediarios recebem
        # 3 m e o maior solido e necessariamente o campo distante.
        if len(solidos) < 3:
            raise RuntimeError("poucos subdominios nos envelopes duplos: {}".format(len(solidos)))
        tamanhos_por_solido = [TAMANHOS_LOCAIS[2] if geompy.BasicProperties(solido)[2] < 1000.0
                               else TAMANHOS_LOCAIS[1] for solido in ordenados[:-1]] + [TAMANHO]
    for solido_local, tamanho_local in zip(ordenados, tamanhos_por_solido):
        tetra_local = malha.Tetrahedron(solido_local, smeshBuilder.NETGEN_1D2D3D)
        opcoes_local = tetra_local.Parameters()
        opcoes_local.SetMaxSize(tamanho_local)
        opcoes_local.SetMinSize(min(0.25, tamanho_local / 4.0))
        opcoes_local.SetSecondOrder(0)
        opcoes_local.SetOptimize(1)
elif ESTRATEGIA == "superficie_integrada":
    # A variante integrada entrega ao NETGEN um unico problema 1D/2D/3D e
    # uma funcao de tamanho nas faces das casas. Assim o gerador volumetrico
    # conhece a transicao, em vez de tentar preencher uma pele 2D refinada
    # com um interior definido por outra hipotese.
    global_tetra = malha.Tetrahedron(algo=smeshBuilder.NETGEN_1D2D3D)
    parametros_netgen = global_tetra.Parameters()
    parametros_netgen.SetMaxSize(TAMANHO)
    parametros_netgen.SetMinSize(0.5)
    parametros_netgen.SetSecondOrder(0)
    parametros_netgen.SetOptimize(1)
    parametros_netgen.SetGrowthRate(0.30)
    parametros_netgen.SetNbSurfOptSteps(PASSOS_OTIMIZACAO)
    parametros_netgen.SetNbVolOptSteps(PASSOS_OTIMIZACAO)
    faces_refinadas = 0
    for face in geompy.SubShapeAll(fluido, geompy.ShapeType["FACE"]):
        x, y, z = geompy.PointCoordinates(geompy.MakeCDG(face))
        if patch_da_casa(x, y, z) is None:
            continue
        # A API do NETGEN referencia subformas pelo entry do estudo. O BREP
        # importado nao publica automaticamente suas faces filhas.
        geompy.addToStudyInFather(fluido, face, "refino_superficie_{:03d}".format(faces_refinadas))
        parametros_netgen.SetLocalSizeOnShape(face, TAMANHOS_LOCAIS[2])
        faces_refinadas += 1
    if not faces_refinadas:
        raise RuntimeError("nenhuma face de casa selecionada para refinamento")
else:
    # Refinamento por distancia a superficies: 1 m somente nas faces das
    # casas; o NETGEN cresce gradualmente ate 8 m no ar distante.
    # NETGEN_2D precisa de uma discretizacao 1D de base. As restricoes
    # locais 2D refinam as faces das casas sem introduzir caixas volumetricas
    # internas, que seriam uma fronteira artificial para a malha tetra.
    global_1d = malha.Segment()
    global_1d.LocalLength(TAMANHO)
    global_2d = malha.Triangle(algo=smeshBuilder.NETGEN_2D)
    parametros_2d = global_2d.Parameters()
    parametros_2d.SetMaxSize(TAMANHO)
    parametros_2d.SetMinSize(0.5)
    parametros_2d.SetOptimize(1)
    parametros_2d.SetGrowthRate(0.30)
    parametros_2d.SetNbSurfOptSteps(PASSOS_OTIMIZACAO)
    global_3d = malha.Tetrahedron(algo=smeshBuilder.NETGEN_3D)
    parametros_3d = global_3d.Parameters()
    parametros_3d.SetMaxSize(TAMANHO)
    parametros_3d.SetMinSize(0.5)
    parametros_3d.SetOptimize(1)
    parametros_3d.SetGrowthRate(0.30)
    parametros_3d.SetNbVolOptSteps(PASSOS_OTIMIZACAO)
    faces_refinadas = 0
    for face in geompy.SubShapeAll(fluido, geompy.ShapeType["FACE"]):
        x, y, z = geompy.PointCoordinates(geompy.MakeCDG(face))
        if patch_da_casa(x, y, z) is None:
            continue
        local = malha.Triangle(face, smeshBuilder.NETGEN_2D)
        parametros_local = local.Parameters()
        parametros_local.SetMaxSize(TAMANHOS_LOCAIS[2])
        parametros_local.SetMinSize(0.25)
        parametros_local.SetOptimize(1)
        parametros_local.SetGrowthRate(0.30)
        parametros_local.SetNbSurfOptSteps(PASSOS_OTIMIZACAO)
        faces_refinadas += 1
    if not faces_refinadas:
        raise RuntimeError("nenhuma face de casa selecionada para refinamento")
if not malha.Compute():
    raise RuntimeError("SALOME nao calculou a malha D93")

grupos = {}
nao_classificadas = []
for elemento in malha.GetElementsByType(SMESH.FACE):
    nos = malha.GetElemNodes(elemento)
    if not nos:
        continue
    coords = [malha.GetNodeXYZ(no) for no in nos]
    x = sum(p[0] for p in coords) / len(coords)
    y = sum(p[1] for p in coords) / len(coords)
    z = sum(p[2] for p in coords) / len(coords)
    nome = patch_da_casa(x, y, z)
    if nome is None:
        nome = patch_externo(x, y, z)
    if nome is None:
        if not interface_refino(x, y, z):
            nao_classificadas.append((elemento, x, y, z))
    else:
        grupos.setdefault(nome, []).append(elemento)
if nao_classificadas:
    raise RuntimeError("faces de fronteira sem grupo: {} (primeira: {})".format(
        len(nao_classificadas), nao_classificadas[0]))

esperados = set(["terreno_grama", "topo", "sul", "norte", "oeste", "leste",
                 "rua_asfalto", "calcada"])
esperados.update("garagem_" + nome for nome in "ABCD")
for nome in "ABCD":
    casa = casas[nome]
    if casa["cobertura"] == "laje_exposta":
        esperados.add("casa_{}_laje_cobertura".format(nome))
    else:
        esperados.update(["casa_{}_telhado_oeste".format(nome), "casa_{}_telhado_leste".format(nome)])
    for ori in ("oeste", "leste", "sul", "norte"):
        sufixos = ("_terreo", "_superior") if nome == "C" else ("",)
        for sufixo in sufixos:
            esperados.add("casa_{}_parede_{}{}".format(nome, ori, sufixo))
esperados.update(janelas)
ausentes = sorted(esperados - set(grupos))
if ausentes:
    raise RuntimeError("grupos SALOME sem faces: " + ", ".join(ausentes))
for nome in sorted(grupos):
    grupo = malha.CreateEmptyGroup(SMESH.FACE, nome)
    grupo.Add(grupos[nome])
malha.ExportUNV(DESTINO)
if not os.path.isfile(DESTINO):
    raise RuntimeError("SALOME nao exportou UNV: " + DESTINO)
print("UNV D93 gerado: {} ({} tetraedros, {} grupos)".format(
    DESTINO, malha.NbTetras(), len(grupos)))
