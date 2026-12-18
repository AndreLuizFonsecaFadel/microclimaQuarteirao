#!/usr/bin/env python3
"""Acoplamento experimental por face para os quadrantes das casas."""
import copy
import math
import os
import re
import shutil
import sys

import external_coupled_python as ext
import fatias
import modelo_zona
import multizona_quadrantes

RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(RAIZ, "geometria"))
import gera_geometria
import quadrantes_superficie


def le_geometria(caminho, pontos):
    with open(caminho) as arquivo:
        linhas = [linha.strip() for linha in arquivo if linha.strip()]
    resultado = {}
    i = 0
    while i < len(linhas):
        if not linhas[i].startswith("// Patch:"):
            i += 1
            continue
        patch = linhas[i].split()[-1]
        if patch in resultado:
            raise ValueError("patch duplicado em " + caminho)
        quantidade = int(linhas[i + 1])
        if linhas[i + 2] != "(":
            raise ValueError("lista de geometria invalida em " + caminho)
        itens = []
        for linha in linhas[i + 3:i + 3 + quantidade]:
            if pontos:
                match = re.fullmatch(r"\(([^()]*)\)", linha)
                if not match:
                    raise ValueError("ponto invalido em " + caminho)
                item = tuple(float(v) for v in match.group(1).split())
                if len(item) != 3 or not all(math.isfinite(v) for v in item):
                    raise ValueError("coordenadas invalidas em " + caminho)
            else:
                match = re.fullmatch(r"(\d+)\(([^()]*)\)", linha)
                if not match:
                    raise ValueError("face invalida em " + caminho)
                item = tuple(int(v) for v in match.group(2).split())
                if len(item) != int(match.group(1)) or len(item) < 3:
                    raise ValueError("indices de face invalidos em " + caminho)
            itens.append(item)
        fim = i + 3 + quantidade
        if len(itens) != quantidade or fim >= len(linhas) or linhas[fim] != ")":
            raise ValueError("contagem inconsistente em " + caminho)
        resultado[patch] = itens
        i = fim + 1
    if not resultado:
        raise ValueError("nenhuma geometria em " + caminho)
    return resultado


def prepara_pesos(diretorio, blocos, declarados=None):
    """Pesos por face e area triangulada.

    ``declarados`` mapeia patch -> pesos por quadrante dados pela construcao
    (superficie-zona): valem para todas as faces do patch, sem projecao."""
    declarados = declarados or {}
    pontos = le_geometria(os.path.join(diretorio, "patchPoints"), True)
    faces = le_geometria(os.path.join(diretorio, "patchFaces"), False)
    if set(pontos) != set(faces) or set(faces) != set(p for p, _ in blocos):
        raise ValueError("patches de pontos e faces nao correspondem")
    parametros = casas = dimensoes = None
    pesos = {}
    areas_geometricas = {}
    for patch, quantidade in blocos:
        if len(faces[patch]) != quantidade:
            raise ValueError("numero de faces inconsistente: " + patch)
        geo = None
        if patch not in declarados:
            # a geometria do E4 so e necessaria onde o peso e por projecao
            if casas is None:
                parametros = gera_geometria.le_parametros()
                casas = gera_geometria.le_casas()
                dimensoes = gera_geometria.dimensoes(parametros)
            nome = patch.split("_")[1]
            geo = gera_geometria.casa_geometria(
                nome, casas[nome], parametros, dimensoes)
        pesos[patch] = []
        areas_geometricas[patch] = []
        for face in faces[patch]:
            if any(indice < 0 or indice >= len(pontos[patch]) for indice in face):
                raise ValueError("indice de ponto invalido em " + patch)
            vertices = [pontos[patch][indice] for indice in face]
            pesos[patch].append(
                [float(w) for w in declarados[patch]] if patch in declarados
                else quadrantes_superficie.fracoes(
                    vertices, geo["xm"], (geo["ya"] + geo["yb"]) / 2.0))
            areas_geometricas[patch].append(sum(
                quadrantes_superficie.area(tri)
                for tri in quadrantes_superficie.triangula(vertices)))
    return pesos, areas_geometricas


def inicializa(contrato):
    resultado = {"casas": [multizona_quadrantes.resolve(c) for c in contrato["casas"]]}
    return modelo_zona.extrai_estado_temico(resultado)


VARIAVEL_GRAVACAO = "MQC_GRAVA_ENTRADAS"
ENTRADAS_CFD = ("T.out", "qr.out", "qprimaryRad_0.out")


def grava_entrada(diretorio, destino, indice):
    """Copia o que o CFD escreveu nesta troca, para reproduzir no C++.

    So age com MQC_GRAVA_ENTRADAS=<pasta>; sem ela o processa nao muda."""
    pasta = os.path.join(destino, "{:04d}".format(indice))
    os.makedirs(pasta, exist_ok=True)
    geometria = os.path.join(destino, "geometria")
    if not os.path.isdir(geometria):
        os.makedirs(geometria)
        for nome in ("patchFaces", "patchPoints"):
            shutil.copyfile(os.path.join(diretorio, nome),
                            os.path.join(geometria, nome))
    for nome in ENTRADAS_CFD:
        shutil.copyfile(os.path.join(diretorio, nome), os.path.join(pasta, nome))


def processa(diretorio, blocos, pesos, areas_geometricas, contrato, estado,
             delta, tempo, indice, diretorio_resultados, relaxacao=0.2,
             aberturas=None):
    destino = os.environ.get(VARIAVEL_GRAVACAO)
    if destino:
        grava_entrada(diretorio, destino, indice)
    grupos = [(diretorio, blocos, pesos, areas_geometricas)]
    if aberturas is not None:
        grupos.append(aberturas)
    por_t = {}
    por_qr = {}
    por_primario = {}
    todos_blocos = []
    todos_pesos = {}
    todas_areas = {}
    for indice_grupo, (diretorio_grupo, blocos_grupo, pesos_grupo,
                        areas_grupo) in enumerate(grupos):
        if any(patch in todos_pesos for patch, quantidade in blocos_grupo):
            raise ValueError("patch duplicado entre grupos externalCoupled")
        linhas_t = ext.le_linhas_numericas(
            os.path.join(diretorio_grupo, "T.out"), 1)
        # O grupo de abertura publica T como condicao mista (sem area e sem
        # qDot). A area vem da geometria recebida; o fluxo sensivel dessa
        # abertura entra no balanco pela vazao de ar, nao por conducao.
        if indice_grupo and aberturas is not None:
            cruas = ext.separa_por_patch(blocos_grupo, linhas_t)
            linhas_t = []
            for patch, quantidade in blocos_grupo:
                for i in range(quantidade):
                    linhas_t.append([areas_grupo[patch][i], cruas[patch][i][0],
                                     0.0, 0.0])
        por_t.update(ext.separa_por_patch(blocos_grupo, linhas_t))
        por_qr.update(ext.separa_por_patch(
            blocos_grupo, ext.le_linhas_numericas(
                os.path.join(diretorio_grupo, "qr.out"), 2)))
        por_primario.update(ext.separa_por_patch(
            blocos_grupo, ext.le_linhas_numericas(
                os.path.join(diretorio_grupo, "qprimaryRad_0.out"), 2)))
        todos_blocos.extend(blocos_grupo)
        todos_pesos.update(pesos_grupo)
        todas_areas.update(areas_grupo)
    for patch, quantidade in todos_blocos:
        for i in range(quantidade):
            dados = por_t[patch][i] + por_qr[patch][i] + por_primario[patch][i]
            if not all(math.isfinite(valor) for valor in dados):
                raise ValueError("dado nao finito em {} face {}".format(patch, i))
            if not math.isclose(por_t[patch][i][0], todas_areas[patch][i],
                                rel_tol=1e-3, abs_tol=1e-5):
                raise ValueError("area por face inconsistente em {} face {}".format(
                    patch, i))
    entrada = copy.deepcopy(contrato)
    temperaturas = {}
    usadas = set()
    for casa in entrada["casas"]:
        for zona in casa["zonas"]:
            quadrante = fatias.fatia_da_zona(zona)
            for componente in zona["componentes"]:
                patch = componente.get("patch_cfd")
                if patch is None:
                    continue
                chave = (patch, quadrante)
                if chave in usadas:
                    raise ValueError("componente duplicado: {}".format(chave))
                usadas.add(chave)
                areas = [linha[0] * fatias.peso_da_fatia(peso, quadrante)
                         for linha, peso in zip(por_t[patch], todos_pesos[patch])]
                area = sum(areas)
                if area <= 0 or not math.isclose(
                        area, componente["area_m2"], rel_tol=1e-3, abs_tol=1e-6):
                    raise ValueError("area CFD inconsistente: {}".format(chave))
                componente["area_m2"] = area
                qdot = sum(a * linha[2] for a, linha in zip(areas, por_t[patch])) / area
                qr = sum(a * linha[0] for a, linha in zip(areas, por_qr[patch])) / area
                primario = sum(a * linha[0] for a, linha in zip(
                    areas, por_primario[patch])) / area
                solar = qr - 2.0 * primario
                if solar < -1e-5:
                    raise ValueError("fluxo solar absorvido negativo: {}".format(chave))
                alfa = componente["absortancia_solar_externa"]
                if alfa <= 0:
                    raise ValueError("absortancia nao positiva: {}".format(chave))
                irradiancia = max(0.0, solar / alfa)
                componente["irradiancia_solar_W_m2"] = irradiancia
                componente["fluxo_solar_absorvido_externo_W_m2"] = alfa * irradiancia
                componente["fluxo_conveccao_externo_para_superficie_W_m2"] = -qdot
                componente["temperatura_ceu_K"] = entrada["temperatura_ceu_K"]
    for patch, quantidade in todos_blocos:
        for i in range(quantidade):
            if por_t[patch][i][0] <= 0:
                raise ValueError("area CFD nao positiva: " + patch)
            for q, peso in enumerate(todos_pesos[patch][i]):
                if peso > 0.0 and (patch, q) not in usadas:
                    raise ValueError("face sem componente termico: {} q{}".format(patch, q))
    casas = [multizona_quadrantes.resolve(
        c, estado_anterior=estado["casas"][c["nome"]], delta_t_s=delta)
        for c in entrada["casas"]]
    for casa, saida in zip(entrada["casas"], casas):
        for zona, zona_saida in zip(casa["zonas"], saida["zonas"]):
            superficies = {s["nome"]: s for s in zona_saida["superficies"]}
            q = fatias.fatia_da_zona(zona)
            for componente in zona["componentes"]:
                if "patch_cfd" in componente:
                    temperaturas[(componente["patch_cfd"], q)] = superficies[
                        componente["nome"]]["temperatura_face_externa_K"]
    def retorno(blocos_grupo):
        linhas = ["# Values: refValue refGrad valueFraction"]
        for patch, quantidade in blocos_grupo:
            linhas.append("# Patch: " + patch)
            for i in range(quantidade):
                alvo = sum(peso * temperaturas[(patch, q)]
                           for q, peso in enumerate(todos_pesos[patch][i])
                           if peso > 0.0)
                anterior = por_t[patch][i][1]
                aplicada = anterior + relaxacao * (alvo - anterior)
                linhas.append("{:.12g} 0 1".format(aplicada))
        return "\n".join(linhas) + "\n"
    resultado = {"versao": 1, "metodologia": "quadrantes CFD por face",
                 "estado": "piloto experimental; nao e validacao fisica",
                 "delta_t_s": delta, "tempo_transiente_s": tempo,
                 "indice_troca": indice, "casas": casas}
    if not os.path.isdir(diretorio_resultados):
        os.makedirs(diretorio_resultados)
    ext.grava_json(os.path.join(
        diretorio_resultados, "troca_{:04d}.json".format(indice)), resultado)
    ext.grava_atomico(os.path.join(diretorio, "T.in"), retorno(blocos))
    if aberturas is not None:
        ext.grava_atomico(os.path.join(aberturas[0], "T.in"),
                          retorno(aberturas[1]))
    if destino:
        pasta = os.path.join(destino, "{:04d}".format(indice))
        shutil.copyfile(os.path.join(diretorio, "T.in"), os.path.join(pasta, "T.in"))
        shutil.copyfile(os.path.join(diretorio_resultados,
                                     "troca_{:04d}.json".format(indice)),
                        os.path.join(pasta, "troca.json"))
    return resultado
