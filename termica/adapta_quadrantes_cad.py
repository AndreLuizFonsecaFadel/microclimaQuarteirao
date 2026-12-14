#!/usr/bin/env python3
"""Adapta o contrato de quadrantes ao inventario medido do CAD E4."""
import copy
import hashlib
import json
import math
import os
import sys


RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))
CAD = os.path.join(RAIZ, "geometria", "cad_salome_e4", "artefatos")
QUADRANTES = ("sudoeste", "noroeste", "sudeste", "nordeste")
sys.path.insert(0, os.path.join(RAIZ, "geometria", "malhas_cad_e4"))
import dono_da_face


def acrescenta_cumeeiras(contrato):
    for casa in contrato["casas"]:
        if casa["nome"] not in ("A", "B", "C"):
            continue
        zonas = casa.get("zonas", [casa])
        zonas = [z for z in zonas if any(c["nome"] == "telhado_leste"
                                          for c in z["componentes"])]
        if len(zonas) != 1:
            raise ValueError("cobertura ambigua em " + casa["nome"])
        componentes = zonas[0]["componentes"]
        if any(c["nome"] == "telhado_cumeeira" for c in componentes):
            raise ValueError("cumeeira ja existe em " + casa["nome"])
        cumeeira = copy.deepcopy(next(c for c in componentes
                                      if c["nome"] == "telhado_leste"))
        cumeeira["nome"] = cumeeira["orientacao"] = "telhado_cumeeira"
        componentes.append(cumeeira)


def adapta(contrato, inventario=None):
    caminho = inventario or os.path.join(CAD, "inventario_estrutural.json")
    with open(caminho) as arquivo:
        dados = json.load(arquivo)
    with open(os.path.join(CAD, "e4_casas_cad.brep"), "rb") as arquivo:
        sha = hashlib.sha256(arquivo.read()).hexdigest()
    if dados["brep"]["sha256"] != sha:
        raise ValueError("inventario nao corresponde ao BREP")
    entidades = {e["id"]: e for e in dados["entidades"]}
    if len(entidades) != len(dados["entidades"]):
        raise ValueError("IDs duplicados no inventario CAD")
    volumes = {v["rotulo"]: v for v in dados["volumes"]}
    if len(volumes) != len(dados["volumes"]):
        raise ValueError("volumes duplicados no inventario CAD")
    for casa in contrato["casas"]:
        nome = casa["nome"].lower()
        casa["controle_geometrico"] = {
            "fonte_externa": "areas medidas na polyMesh por patch e quadrante",
            "fonte_interna": "inventario_estrutural.json",
            "brep_sha256": sha}
        zonas = {z["nome"]: z for z in casa["zonas"]}
        for zona in zonas.values():
            andar, indice = zona["nome"].rsplit("_q", 1)
            quadrante = QUADRANTES[int(indice)]
            id_zona = "zona:{}/{}/{}".format(nome, andar, quadrante)
            volume = volumes[id_zona]["volume_m3"]
            if not math.isfinite(volume) or volume <= 0:
                raise ValueError("volume invalido: " + id_zona)
            zona["volume_ar_m3"] = volume
            for componente in zona["componentes"]:
                if componente["orientacao"] == "solo":
                    piso = entidades["entidade:{}/terreo/piso/piso-solo".format(nome)]
                    if id_zona not in piso["zonas_conectadas"]:
                        raise ValueError("zona ausente no piso: " + id_zona)
                    faces = piso["faces"]
                    if len(faces) != 4:
                        raise ValueError("piso sem quatro faces medidas: " + nome)
                    xs = sorted(set(f["cdg"][0] for f in faces))
                    ys = sorted(set(f["cdg"][1] for f in faces))
                    if len(xs) != 2 or len(ys) != 2:
                        raise ValueError("faces do piso ambiguas: " + nome)
                    i = int(indice)
                    face = [f for f in faces if f["cdg"][0] == xs[i // 2]
                            and f["cdg"][1] == ys[i % 2]]
                    if len(face) != 1:
                        raise ValueError("face de piso ambigua: " + id_zona)
                    componente["area_m2"] = face[0]["area"]
        ligacoes = casa["acoplamentos_interzonais"]
        originais = list(ligacoes)
        for lig in originais:
            a, b = lig["zona_a"], lig["zona_b"]
            andar_a, qa = a.rsplit("_q", 1)
            andar_b, qb = b.rsplit("_q", 1)
            ids = {"zona:{}/{}/{}".format(nome, andar_a, QUADRANTES[int(qa)]),
                   "zona:{}/{}/{}".format(nome, andar_b, QUADRANTES[int(qb)])}
            tipo = "parede_interna" if andar_a == andar_b else "laje"
            candidatas = [e for e in entidades.values()
                          if e.get("subtipo") == tipo
                          and set(e["zonas_conectadas"]) == ids]
            if len(candidatas) != 1:
                raise ValueError("interface CAD ausente ou ambigua: " + str(ids))
            entidade = candidatas[0]
            area = entidade["area_m2"]
            if not math.isfinite(area) or area <= 0:
                raise ValueError("area de interface invalida: " + entidade["id"])
            lig["area_m2"] = area
            lig["entidade_cad_id"] = entidade["id"]
            if tipo == "parede_interna":
                portas = [e for e in entidades.values() if e.get("tipo") == "porta"
                          and set(e["zonas_conectadas"]) == ids]
                if (len(portas) != 1 or not math.isfinite(portas[0]["area_m2"])
                        or portas[0]["area_m2"] <= 0):
                    raise ValueError("porta CAD ausente ou ambigua: " + str(ids))
                porta = copy.deepcopy(lig)
                porta["nome"] = lig["nome"].replace("parede_", "porta_", 1)
                porta["area_m2"] = portas[0]["area_m2"]
                porta["entidade_cad_id"] = portas[0]["id"]
                ligacoes.append(porta)
    contrato["quadrantes"]["fonte_interna"] = (
        "inventario_estrutural.json do BREP sha256 " + sha)
    contrato["quadrantes"]["porta"] = "area CAD; propriedades da parede"
    contrato["quadrantes"]["escada"] = "vao sem transferencia termica nem vazao"
    return contrato


def valida_vinculos(contrato, inventario=None):
    with open(inventario or os.path.join(CAD, "inventario_estrutural.json")) as arquivo:
        dados = json.load(arquivo)
    entidades = {e["grupo_fisico_salome"]: e for e in dados["entidades"]
                 if (e.get("grupo_fisico_salome") or "").startswith("casa_")}
    medidos = {}
    for casa in contrato["casas"]:
        for zona in casa["zonas"]:
            andar, indice = zona["nome"].rsplit("_q", 1)
            id_zona = "zona:{}/{}/{}".format(
                casa["nome"].lower(), andar, QUADRANTES[int(indice)])
            for componente in zona["componentes"]:
                patch = componente.get("patch_cfd")
                if patch and componente["area_m2"] > 1e-7:
                    medidos.setdefault(patch, set()).add(id_zona)
    declarados = contrato.get("pesos_declarados", {})
    por_grupo = {}
    for patch, zonas in medidos.items():
        dono = dono_da_face.zona_do_patch(patch)
        grupo = dono[0] if dono else patch
        por_grupo.setdefault(grupo, []).append((patch, dono, zonas))
    if set(por_grupo) != set(entidades):
        raise ValueError("grupos CAD e patches termicos divergentes")
    for grupo, patches in por_grupo.items():
        conectadas = set(entidades[grupo]["zonas_conectadas"])
        donas = set()
        for patch, dono, zonas in patches:
            if dono is None:
                if declarados.get(patch):
                    raise ValueError("pesos declarados em patch sem dono: " + patch)
                donas |= zonas
            elif dono[1] is None:
                # empena/telhado: dono nao e zona, ficam as zonas por projecao
                if not zonas <= set(entidades[grupo]["zonas_via_corpo"]):
                    raise ValueError("cobertura fora das zonas do corpo: " + patch)
            else:
                if zonas != {dono[1]} or dono[1] not in conectadas:
                    raise ValueError("patch de zona-dona divergente: " + patch)
                peso = declarados.get(patch)
                quadrante = QUADRANTES.index(dono[1].split("/")[-1])
                if (peso is None or len(peso) != 4 or peso[quadrante] != 1.0
                        or sum(peso) != 1.0):
                    raise ValueError("pesos declarados ausentes ou errados: " + patch)
                donas |= zonas
        if donas != conectadas:
            raise ValueError("conectividade CAD divergente no grupo " + grupo)
