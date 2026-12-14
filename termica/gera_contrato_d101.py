#!/usr/bin/env python3
"""Contrato termico por zona D101, para qualquer composicao de edificios.

Entrada: a rede (``valida_arquitetura_e4.rede_da_arquitetura``: zonas com
volume e entidades internas com as zonas que ligam) e a envoltoria externa
(uma lista de superficies, cada uma com a zona D101 a que pertence). Saida: o
mesmo contrato JSON que o acoplamento por face le, com uma casa por edificio e
uma zona por zona D101, sem andar nem quadrante fixos.

A identidade da zona e o ID D101; o nome de execucao vem de
``identificadores_e4.nome_execucao``. A *fatia* da zona (a posicao que
seleciona o peso por face) e o indice dela entre as zonas do edificio em ordem
de ID -- uma convencao deste gerador, gravada no contrato como ``"fatia"``.

Cada superficie da envoltoria e um dicionario::

    {"zona": "zona:<ed>/<piso>/<nome>", "tipo": "parede|janela|telhado|piso",
     "orientacao": "norte|...|solo", "area_m2": 12.0,
     "patch": "<patch OpenFOAM>"   # opcional: sem ele nao ha acoplamento CFD
     "peso": 1.0}                  # fracao do patch que pertence a esta zona

Um patch pode ser dividido entre zonas: as entradas que o citam dao os pesos,
que precisam somar 1. As propriedades construtivas vem dos prototipos do
``caso_permanente_15h.json`` versionado (hipotese declarada: as interfaces
internas -- parede, porta e laje -- usam as propriedades da parede externa).
"""
import copy
import json
import os
import sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(RAIZ, "geometria"))
import identificadores_e4 as ids

PROTOTIPOS = os.path.join(RAIZ, "termica", "caso_permanente_15h.json")
TIPOS = ("parede", "janela", "telhado", "piso")
TOLERANCIA_PESOS = 1e-9


def prototipos():
    """Um componente de cada tipo e as condicoes de zona do caso versionado."""
    with open(PROTOTIPOS) as arquivo:
        casa = json.load(arquivo)["casas"][0]
    achados = {}
    for componente in casa["componentes"]:
        achados.setdefault(componente["tipo"], componente)
    faltam = [t for t in TIPOS if t not in achados]
    if faltam:
        raise ValueError("prototipo ausente: " + ", ".join(faltam))
    condicoes = copy.deepcopy(casa["condicoes_zona"])
    condicoes["ganho_interno_convectivo_W"] = 0.0
    return achados, condicoes


def _area_interface(entidade):
    d = entidade["dimensoes_nominais_m"]
    if entidade["tipo"] == "laje":
        return d["largura_m"] * d["comprimento_m"]
    if entidade["tipo"] == "porta":
        return d["largura_m"] * d["altura_m"]
    return d["comprimento_m"] * d["altura_m"]


def _nome_interface(ident):
    return ids.analisa_id(ident) and ident.split(":", 1)[1].replace("/", "__")


CHAVES_INTERFACE = ("resistencia_condutiva_m2K_W", "capacidade_areal_J_m2K",
                    "h_zona_a_W_m2K", "h_zona_b_W_m2K",
                    "emissividade_zona_a", "emissividade_zona_b")


def gera(rede, envoltoria, temperatura_ceu_K=293.15, interfaces=None):
    """``interfaces``: propriedades por tipo de entidade (laje/parede/porta);
    o que nao for declarado usa as da parede-prototipo."""
    achados, condicoes = prototipos()
    interfaces = interfaces or {}
    for tipo, props in interfaces.items():
        if tipo not in ("laje", "parede", "porta") or set(props) != set(CHAVES_INTERFACE):
            raise ValueError("propriedades de interface invalidas: " + str(tipo))
    por_edificio = {}
    for zona in rede["zonas"]:
        edificio = ids.analisa_id(zona["id"])["edificio"]
        por_edificio.setdefault(edificio, []).append(zona)
    fatia = {}
    casas = {}
    for edificio, zonas in sorted(por_edificio.items()):
        zonas = sorted(zonas, key=lambda z: z["id"])
        casas[edificio] = {
            "nome": edificio, "troca_ar_interzonal_kg_s": 0.0,
            "zonas": [], "acoplamentos_interzonais": []}
        for indice, zona in enumerate(zonas):
            fatia[zona["id"]] = (edificio, indice)
            casas[edificio]["zonas"].append({
                "nome": ids.nome_execucao(zona["id"]), "fatia": indice,
                "volume_ar_m3": zona["volume_ar_m3"],
                "condicoes_zona": copy.deepcopy(condicoes), "componentes": []})
    por_nome = {z["nome"]: z for c in casas.values() for z in c["zonas"]}

    declarados = {}
    dono_do_patch = {}
    for item in envoltoria:
        if item["zona"] not in fatia:
            raise ValueError("superficie de zona inexistente: " + item["zona"])
        if item["tipo"] not in TIPOS:
            raise ValueError("tipo de superficie desconhecido: " + item["tipo"])
        edificio, indice = fatia[item["zona"]]
        zona = por_nome[ids.nome_execucao(item["zona"])]
        peso = float(item.get("peso", 1.0))
        if not 0.0 < peso <= 1.0 or item["area_m2"] <= 0.0:
            raise ValueError("area ou peso invalido: {}".format(item))
        componente = copy.deepcopy(achados[item["tipo"]])
        base = "{}_{}".format(item["tipo"], item["orientacao"])
        existentes = [c["nome"] for c in zona["componentes"]]
        componente["nome"] = base if base not in existentes else "{}_{}".format(
            base, len(existentes))
        componente["orientacao"] = item["orientacao"]
        componente["area_m2"] = item["area_m2"] * peso
        if "patch" in item:
            componente["patch_cfd"] = item["patch"]
            if dono_do_patch.setdefault(item["patch"], edificio) != edificio:
                raise ValueError("patch em dois edificios: " + item["patch"])
            slot = declarados.setdefault(item["patch"], {})
            if indice in slot:
                raise ValueError("patch repetido na mesma zona: " + item["patch"])
            slot[indice] = peso
        zona["componentes"].append(componente)

    pesos = {}
    for patch, slot in sorted(declarados.items()):
        if abs(sum(slot.values()) - 1.0) > TOLERANCIA_PESOS:
            raise ValueError("pesos do patch {} somam {}".format(
                patch, sum(slot.values())))
        comprimento = max(slot) + 1
        pesos[patch] = [slot.get(i, 0.0) for i in range(comprimento)]

    modelo = achados["parede"]
    for entidade in sorted(rede["entidades"], key=lambda e: e["id"]):
        a, b = sorted(entidade["zonas_conectadas"])
        if fatia[a][0] != fatia[b][0]:
            raise ValueError("interface entre edificios: " + entidade["id"])
        props = interfaces.get(entidade["tipo"], {
            "resistencia_condutiva_m2K_W": modelo["resistencia_condutiva_m2K_W"],
            "capacidade_areal_J_m2K": modelo["capacidade_areal_J_m2K"],
            "h_zona_a_W_m2K": modelo["h_interno_W_m2K"],
            "h_zona_b_W_m2K": modelo["h_interno_W_m2K"],
            "emissividade_zona_a": modelo["emissividade_interna"],
            "emissividade_zona_b": modelo["emissividade_interna"]})
        ligacao = {
            "nome": _nome_interface(entidade["id"]),
            "entidade_cad_id": entidade["id"],
            "zona_a": ids.nome_execucao(a), "zona_b": ids.nome_execucao(b),
            "area_m2": _area_interface(entidade)}
        ligacao.update(props)
        casas[fatia[a][0]]["acoplamentos_interzonais"].append(ligacao)
    return {"versao": 1, "temperatura_ceu_K": temperatura_ceu_K,
            "gerado_por": "termica/gera_contrato_d101.py",
            "casas": [casas[e] for e in sorted(casas)],
            "pesos_declarados": pesos}

