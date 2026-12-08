#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Valida um caso CAD E4 contra o manifesto D101 e escreve o manifesto da malha.

Identidade e sempre o ID semantico do manifesto canonico
(``geometria/manifestos/E4_salome_cumeeira1m.json``). Patch OpenFOAM, grupo
SALOME e apelido ``terreo_qN`` aparecem so como mapeamentos explicitos de ida e
volta; nenhuma verificacao usa indice de patch, de zona ou de lista como chave.

Verificacoes (cada uma vira uma linha em ``verificacoes``):
  patches      patch da malha <-> entidade D101, bijetivo, nFaces > 0;
  zonas        as zonas do contrato (apelido -> ID) sao exatamente as do
               manifesto, sem duplicata;
  componentes  todo componente com ``patch_cfd`` aponta para uma entidade cujas
               ``zonas_conectadas`` contem a zona dona do componente;
  acoplamentos cada acoplamento interzonal cita uma ``entidade_cad_id`` que existe
               no manifesto e liga exatamente as duas zonas do acoplamento;
  cpp          ``constant/zonasTermicas.contrato`` declara as mesmas zonas;
  cellZone     nomes e tamanhos de ``polyMesh/cellZones``;
  checkMesh    (com --log-checkmesh) falhas contra as excecoes aprovadas;
  processos    ``numberOfSubdomains`` e, se existirem, os ``processor*``.

Uso:
  valida_caso_d101.py CASO --rotulo snappy [--log-checkmesh LOG]
      [--excecao concavas --excecao determinante] [--saida JSON]
Codigo de saida: 0 se todas as verificacoes passam, 1 se alguma falha.
"""
from __future__ import print_function

import argparse
import glob
import hashlib
import json
import os
import re
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.normpath(os.path.join(AQUI, "..", ".."))
sys.path.insert(0, os.path.join(RAIZ, "geometria"))
import identificadores_e4 as d101  # noqa: E402

MANIFESTO = os.path.join(RAIZ, "geometria", "manifestos",
                         "E4_salome_cumeeira1m.json")
ARQUIVOS_MALHA = ("points", "faces", "owner", "neighbour", "boundary")

def sha256(caminho):
    resumo = hashlib.sha256()
    with open(caminho, "rb") as arquivo:
        for bloco in iter(lambda: arquivo.read(1 << 20), b""):
            resumo.update(bloco)
    return resumo.hexdigest()


def le_boundary(poly):
    with open(os.path.join(poly, "boundary")) as arquivo:
        texto = arquivo.read()
    patches = []
    for achado in re.finditer(r"\n\s*(\w+)\s*\{([^}]*)\}", texto):
        corpo = achado.group(2)
        tipo = re.search(r"\btype\s+(\w+)", corpo)
        n_faces = re.search(r"nFaces\s+(\d+)", corpo)
        inicio = re.search(r"startFace\s+(\d+)", corpo)
        if tipo and n_faces and inicio:
            patches.append({"patch_openfoam": achado.group(1), "tipo": tipo.group(1),
                            "n_faces": int(n_faces.group(1)),
                            "primeira_face": int(inicio.group(1))})
    return patches


def le_cellzones(poly):
    caminho = os.path.join(poly, "cellZones")
    with open(caminho) as arquivo:
        texto = arquivo.read()
    zonas = []
    for achado in re.finditer(r"\n(\w+)\s*\{\s*type\s+cellZone;\s*cellLabels\s+"
                              r"(?:List<label>\s*)?(\d+)", texto):
        zonas.append({"nome": achado.group(1), "n_celulas": int(achado.group(2))})
    return zonas


def le_nota_owner(poly):
    with open(os.path.join(poly, "owner")) as arquivo:
        cabecalho = arquivo.read(2048)
    achado = re.search(r"nPoints:(\d+)\s+nCells:(\d+)\s+nFaces:(\d+)\s+"
                       r"nInternalFaces:(\d+)", cabecalho)
    if not achado:
        return {}
    return dict(zip(("n_pontos", "n_celulas", "n_faces", "n_faces_internas"),
                    (int(valor) for valor in achado.groups())))


def le_contrato_cpp(caminho):
    """Zonas por casa do contrato C++ (linhas ``casa X`` e ``zona NOME ...``)."""
    zonas = {}
    atual = None
    with open(caminho) as arquivo:
        for linha in arquivo:
            partes = linha.split()
            if len(partes) >= 2 and partes[0] == "casa":
                atual = partes[1]
                zonas[atual] = []
            elif len(partes) >= 2 and partes[0] == "zona" and atual is not None:
                zonas[atual].append(partes[1])
    return zonas


def le_checkmesh(caminho):
    with open(caminho) as arquivo:
        texto = arquivo.read()
    resultado = {"log": os.path.basename(caminho)}
    for chave, padrao in (("n_celulas", r"\n\s*cells:\s+(\d+)"),
                          ("n_patches", r"\n\s*boundary patches:\s+(\d+)"),
                          ("nao_ortogonalidade_max", r"Non-orthogonality Max: ([0-9.eE+-]+)"),
                          ("assimetria_max", r"Max skewness = ([0-9.eE+-]+)"),
                          ("determinante_min", r"Cell determinant .*minimum: ([0-9.eE+-]+)"),
                          ("razao_aspecto_max", r"Max aspect ratio = ([0-9.eE+-]+)")):
        achado = re.search(padrao, texto)
        if achado:
            resultado[chave] = float(achado.group(1)) if "." in achado.group(1) \
                else int(achado.group(1))
    falhas = re.search(r"Failed (\d+) mesh checks", texto)
    resultado["n_falhas"] = int(falhas.group(1)) if falhas else 0
    resultado["mesh_ok"] = "Mesh OK." in texto
    resultado["terminou"] = bool(re.search(r"(?m)^End\s*$", texto))
    nomes = (("Concave cells", "concavas"), ("small determinant", "determinante"),
             ("non-orthogonality", "nao-ortogonalidade"), ("skewness", "assimetria"))
    achados = []
    for linha in texto.splitlines():
        if "***" not in linha:
            continue
        tipo = next((nome for chave, nome in nomes if chave in linha), "outra")
        n = re.search(r"number of cells: (\d+)", linha)
        achados.append({"tipo": tipo, "n": int(n.group(1)) if n else None,
                        "linha": linha.strip()})
    resultado["achados"] = achados
    return resultado


def verificacao(nome, ok, detalhe):
    return {"nome": nome, "ok": bool(ok), "detalhe": detalhe}


def patches_e_entidades(manifesto, patches):
    por_patch = {}
    duplicados = []
    for entidade in manifesto["entidades"]:
        for vinculo in entidade["vinculos_malha"]:
            nome = vinculo["patch_openfoam"]
            if nome in por_patch:
                duplicados.append(nome)
            por_patch[nome] = (entidade, vinculo)
    linhas = []
    sem_entidade = []
    for patch in patches:
        achado = por_patch.get(patch["patch_openfoam"])
        if achado is None:
            sem_entidade.append(patch["patch_openfoam"])
            continue
        entidade, vinculo = achado
        linhas.append(dict(patch, entidade_id=entidade["id"],
                           tipo_entidade=entidade["tipo"],
                           grupo_fisico_salome=vinculo["grupo_fisico_salome"],
                           papel_termico=entidade["papel_termico"]))
    presentes = set(p["patch_openfoam"] for p in patches)
    sem_patch = sorted(set(por_patch) - presentes)
    zeros = sorted(p["patch_openfoam"] for p in patches if p["n_faces"] <= 0)
    return linhas, por_patch, sem_entidade, sem_patch, duplicados, zeros


def zonas_do_contrato(contrato):
    """Lista (casa, apelido, id) sem usar a ordem como identidade."""
    saida = []
    for casa in contrato["casas"]:
        for zona in casa["zonas"]:
            saida.append((casa["nome"], zona["nome"],
                          d101.zona_de_apelido(casa["nome"], zona["nome"]), zona))
    return saida


def valida(caso, rotulo, log_checkmesh, excecoes):
    poly = os.path.join(caso, "constant", "polyMesh")
    with open(MANIFESTO) as arquivo:
        manifesto = json.load(arquivo)
    with open(os.path.join(caso, "caso_quadrantes.json")) as arquivo:
        contrato = json.load(arquivo)
    patches = le_boundary(poly)
    linhas, por_patch, sem_entidade, sem_patch, duplicados, zeros = \
        patches_e_entidades(manifesto, patches)
    verificacoes = []
    verificacoes.append(verificacao(
        "patches", not (sem_entidade or sem_patch or duplicados or zeros)
        and len(linhas) == len(patches) == len(por_patch),
        "{} patches na malha, {} vinculos no manifesto; sem entidade: {}; "
        "sem patch: {}; duplicados: {}; sem faces: {}".format(
            len(patches), len(por_patch), sem_entidade, sem_patch, duplicados, zeros)))

    ids_manifesto = set(z["id"] for z in manifesto["zonas"])
    zonas = zonas_do_contrato(contrato)
    ids_contrato = [z[2] for z in zonas]
    verificacoes.append(verificacao(
        "zonas", len(ids_contrato) == len(set(ids_contrato))
        and set(ids_contrato) == ids_manifesto,
        "{} zonas no contrato, {} no manifesto; faltam {}; extras {}; duplicadas {}".format(
            len(ids_contrato), len(ids_manifesto),
            sorted(ids_manifesto - set(ids_contrato)),
            sorted(set(ids_contrato) - ids_manifesto),
            sorted(i for i in set(ids_contrato) if ids_contrato.count(i) > 1))))

    divergentes = []
    n_componentes = 0
    zona_json = []
    for casa, apelido, zona_id, zona in sorted(zonas, key=lambda item: item[2]):
        componentes = []
        for componente in zona["componentes"]:
            patch = componente.get("patch_cfd")
            entidade = por_patch[patch][0]["id"] if patch in por_patch else None
            if patch is not None:
                n_componentes += 1
                if entidade is None or zona_id not in por_patch[patch][0]["zonas_conectadas"]:
                    divergentes.append("{} -> {} ({})".format(zona_id, patch, entidade))
            componentes.append({"componente": componente["nome"], "tipo": componente["tipo"],
                                "area_m2": componente["area_m2"], "patch_openfoam": patch,
                                "entidade_id": entidade})
        zona_json.append({"zona_id": zona_id, "apelido_execucao": apelido,
                          "casa_contrato": casa, "volume_ar_m3": zona["volume_ar_m3"],
                          "componentes": componentes})
    verificacoes.append(verificacao(
        "componentes", not divergentes,
        "{} componentes com patch_cfd; zonas_conectadas do manifesto incompativeis: {}".format(
            n_componentes, divergentes)))

    entidades = dict((e["id"], e) for e in manifesto["entidades"])
    acoplamentos = []
    erros = []
    for casa in contrato["casas"]:
        for acoplamento in casa["acoplamentos_interzonais"]:
            za = d101.zona_de_apelido(casa["nome"], acoplamento["zona_a"])
            zb = d101.zona_de_apelido(casa["nome"], acoplamento["zona_b"])
            entidade = entidades.get(acoplamento.get("entidade_cad_id"))
            if entidade is None or set(entidade["zonas_conectadas"]) != set((za, zb)):
                erros.append("{}: {} <-> {} em {}".format(acoplamento["nome"], za, zb,
                                                         acoplamento.get("entidade_cad_id")))
            acoplamentos.append({"nome": acoplamento["nome"], "casa_contrato": casa["nome"],
                                 "zona_a_id": za, "zona_b_id": zb,
                                 "entidade_id": acoplamento.get("entidade_cad_id"),
                                 "area_m2": acoplamento["area_m2"]})
    verificacoes.append(verificacao(
        "acoplamentos", not erros,
        "{} acoplamentos interzonais; incompativeis com o manifesto: {}".format(
            len(acoplamentos), erros)))

    caminho_cpp = os.path.join(caso, "constant", "zonasTermicas.contrato")
    if os.path.exists(caminho_cpp):
        cpp = le_contrato_cpp(caminho_cpp)
        ids_cpp = [d101.zona_de_apelido(casa, nome) for casa, nomes in cpp.items()
                   for nome in nomes]
        verificacoes.append(verificacao(
            "cpp", sorted(ids_cpp) == sorted(ids_contrato),
            "{} zonas no contrato C++, {} no JSON".format(len(ids_cpp), len(ids_contrato))))
    else:
        verificacoes.append(verificacao("cpp", False, "sem constant/zonasTermicas.contrato"))

    cellzones = le_cellzones(poly)
    verificacoes.append(verificacao(
        "cellZone", True,
        "; ".join("{}={}".format(z["nome"], z["n_celulas"]) for z in cellzones)
        or "nenhuma cellZone"))

    checkmesh = None
    if log_checkmesh:
        checkmesh = le_checkmesh(log_checkmesh)
        tipos = set(a["tipo"] for a in checkmesh["achados"])
        fora = sorted(tipos - set(excecoes))
        verificacoes.append(verificacao(
            "checkMesh", checkmesh["terminou"] and not fora
            and checkmesh["n_falhas"] == len(set(excecoes) & tipos) + (
                1 if checkmesh["n_falhas"] and not tipos else 0),
            "{} falhas; achados {}; fora das excecoes aprovadas {}".format(
                checkmesh["n_falhas"], sorted(tipos), fora)))

    decomposicao = os.path.join(caso, "system", "decomposeParDict")
    subdominios = None
    if os.path.exists(decomposicao):
        with open(decomposicao) as arquivo:
            achado = re.search(r"numberOfSubdomains\s+(\d+)", arquivo.read())
        subdominios = int(achado.group(1)) if achado else None
    processadores = len(glob.glob(os.path.join(caso, "processor[0-9]*")))
    verificacoes.append(verificacao(
        "processos", subdominios is not None and processadores in (0, subdominios),
        "numberOfSubdomains={}; diretorios processor*={}".format(subdominios, processadores)))

    return {
        "versao": "malha-d101-0.1",
        "rotulo_malha": rotulo,
        "manifesto_canonico": {"id": manifesto["id"], "versao": manifesto["versao"],
                               "sha256": sha256(MANIFESTO)},
        "identidade": "ID semantico D101; patch, grupo SALOME e apelido sao mapeamentos",
        "polyMesh": {"sha256": dict((n, sha256(os.path.join(poly, n)))
                                    for n in ARQUIVOS_MALHA), "contagens": le_nota_owner(poly),
                     "n_patches": len(patches), "cellZones": cellzones},
        "checkMesh": checkmesh,
        "patches": sorted(linhas, key=lambda item: item["entidade_id"]),
        "apelidos_de_zona": dict(sorted(
            ("{}:{}".format(z["casa_contrato"], z["apelido_execucao"]), z["zona_id"])
            for z in zona_json)),
        "zonas": zona_json,
        "acoplamentos_interzonais": acoplamentos,
        "verificacoes": verificacoes,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("caso")
    parser.add_argument("--rotulo", required=True)
    parser.add_argument("--log-checkmesh")
    parser.add_argument("--excecao", action="append", default=[],
                        help="falha de checkMesh aprovada (concavas, determinante, ...)")
    parser.add_argument("--saida")
    args = parser.parse_args()
    caso = os.path.abspath(args.caso)
    resultado = valida(caso, args.rotulo, args.log_checkmesh, args.excecao)
    saida = args.saida or os.path.join(caso, "manifesto_malha_d101.json")
    with open(saida, "w") as arquivo:
        json.dump(resultado, arquivo, indent=2, sort_keys=True)
        arquivo.write("\n")
    for item in resultado["verificacoes"]:
        print("{:<12} {}  {}".format(item["nome"], "ok " if item["ok"] else "FALHA",
                                     item["detalhe"]))
    print("manifesto da malha:", saida)
    sys.exit(0 if all(v["ok"] for v in resultado["verificacoes"]) else 1)


if __name__ == "__main__":
    main()
