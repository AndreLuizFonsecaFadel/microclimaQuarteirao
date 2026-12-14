#!/usr/bin/env python3
"""Prepara uma copia de um piloto de 24 h (Python ou C++) para
chtMultiRegionFoam com vento fixo."""
import argparse
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import remapeia_campos_malha


CAMPOS_VENTO = ("U", "p", "p_rgh", "phi", "k", "epsilon", "nut", "alphat")
REGIOES = """FoamFile
{
    version 2.0;
    format ascii;
    class dictionary;
    object regionProperties;
}
regions
(
    fluid (region0)
    solid ()
);
"""


def hash_arquivo(caminho):
    digest = hashlib.sha256()
    with open(caminho, "rb") as arquivo:
        for bloco in iter(lambda: arquivo.read(1024 * 1024), b""):
            digest.update(bloco)
    return digest.hexdigest()


def ajusta(caso, arquivo, entrada, valor):
    subprocess.check_call([
        "foamDictionary", os.path.join(caso, arquivo),
        "-entry", entrada, "-set", str(valor)])


def restaura_precisao(origem, destino):
    """O foamDictionary regrava numeros com 6 digitos; maxDeltaT arredondado
    para baixo reprova a validacao do limitador. Repoe o texto original."""
    with open(origem) as arquivo:
        original = arquivo.read()
    with open(destino) as arquivo:
        texto = arquivo.read()
    for chave in ("deltaT", "maxDeltaT", "tetoInicial"):
        valor = re.search(r"(?m)^[ \t]*" + chave + r"\s+([^;\s]+);", original)
        if not valor:
            raise ValueError("entrada ausente no controlDict de origem: " + chave)
        texto, n = re.subn(r"(?m)^([ \t]*" + chave + r"\s+)[^;\s]+;",
                           lambda m: m.group(1) + valor.group(1) + ";", texto)
        if n != 1:
            raise ValueError("entrada ambigua no controlDict de destino: " + chave)
    with open(destino, "w") as arquivo:
        arquivo.write(texto)


def prepara(referencia, destino, tempo_vento, duracao, intervalo, intervalo_trocas=1,
            caso_malha=None, tolerante=False):
    if not all(math.isfinite(x) and x > 0
               for x in (tempo_vento, duracao, intervalo)):
        raise ValueError("tempo de vento, duracao e intervalo devem ser positivos")
    if duracao > 86400 or not math.isclose(
            duracao / intervalo, round(duracao / intervalo), abs_tol=1e-10):
        raise ValueError("duracao deve ser ate 86400 s e multipla do intervalo")
    if not isinstance(intervalo_trocas, int) or intervalo_trocas < 1:
        raise ValueError("intervalo de trocas deve ser inteiro positivo")
    if os.path.exists(destino):
        raise ValueError("destino ja existe: " + destino)
    instante = format(tempo_vento, ".12g")
    fonte = os.path.join(referencia, instante)
    for caminho in ("0/T", "constant/polyMesh/boundary", "system/controlDict",
                    "system/fvSolution", "caso_janelas.json",
                    "caso_quadrantes.json", "termica_concluida.json"):
        if not os.path.isfile(os.path.join(referencia, caminho)):
            raise ValueError("referencia incompleta: " + caminho)
    for campo in CAMPOS_VENTO:
        if not os.path.isfile(os.path.join(fonte, campo)):
            raise ValueError("campo ausente: " + os.path.join(fonte, campo))
    with open(os.path.join(referencia, "termica_concluida.json")) as arquivo:
        concluida = json.load(arquivo)
    if not math.isclose(concluida["tempo_s"], 86400.0, abs_tol=1e-8):
        raise ValueError("referencia nao concluiu 24 h")
    # com caso_malha, pastas e contratos vem dele; so o vento vem da referencia
    base = caso_malha or referencia
    if caso_malha:
        for caminho in ("0/T", "constant/polyMesh/boundary", "system/controlDict",
                        "system/fvSolution", "caso_janelas.json", "caso_quadrantes.json"):
            if not os.path.isfile(os.path.join(base, caminho)):
                raise ValueError("caso de malha incompleto: " + caminho)
    with open(os.path.join(base, "system", "controlDict")) as arquivo:
        control = arquivo.read()
    if "application     buoyantPimpleFoam;" not in control:
        raise ValueError("referencia nao usa buoyantPimpleFoam esperado")

    os.makedirs(destino)
    for pasta in ("0", "constant", "system"):
        shutil.copytree(os.path.join(base, pasta), os.path.join(destino, pasta))
    for nome in ("caso_janelas.json", "caso_quadrantes.json"):
        shutil.copy2(os.path.join(base, nome), os.path.join(destino, nome))
    hashes = {}
    for campo in CAMPOS_VENTO:
        origem = os.path.join(fonte, campo)
        if caso_malha:
            remapeia_campos_malha.remapeia(
                referencia, caso_malha, origem, os.path.join(destino, "0", campo), tolerante)
        else:
            shutil.copy2(origem, os.path.join(destino, "0", campo))
        hashes[campo] = hash_arquivo(origem)
    os.makedirs(os.path.join(destino, "comms"))
    with open(os.path.join(destino, "constant", "regionProperties"), "x") as arquivo:
        arquivo.write(REGIOES)
    ajusta(destino, "system/fvSolution", "PIMPLE/frozenFlow", "yes")
    for chave, valor in (
            ("application", "chtMultiRegionFoam"),
            ("startFrom", "startTime"),
            ("libs", "(OpenFOAM fieldFunctionObjects atmosphericModels)"),
            ("endTime", format(duracao, ".15g")),
            ("writeInterval", format(intervalo, ".15g")),
            ("functions/limitePassoQuadrantes/intervaloEscrita",
             format(intervalo, ".15g"))):
        ajusta(destino, "system/controlDict", chave, valor)
    if intervalo_trocas > 1:
        if os.path.isfile(os.path.join(destino, "constant", "zonasTermicas.contrato")):
            alteracoes = (("functions/zonasTermicas/intervaloPassos", intervalo_trocas),)
        else:
            alteracoes = (
                ("functions/acoplamentoCasas/type", "acoplamentoEsparso"),
                ("functions/acoplamentoCasas/libs",
                 "(fieldFunctionObjects libmicroclimaAcoplamentoEsparso)"),
                ("functions/acoplamentoCasas/intervaloPassos", intervalo_trocas))
        for chave, valor in alteracoes:
            ajusta(destino, "system/controlDict", chave, valor)
    restaura_precisao(os.path.join(base, "system", "controlDict"),
                      os.path.join(destino, "system", "controlDict"))
    manifesto = {
        "versao": 1,
        "referencia": os.path.realpath(referencia),
        "caso_malha": os.path.realpath(caso_malha) if caso_malha else None,
        "tempo_vento_s": tempo_vento,
        "sha256_campos_vento": hashes,
        "duracao_s": duracao,
        "intervalo_s": intervalo,
        "intervalo_trocas_passos": intervalo_trocas,
        "limitacao": ("rho do solver congelada a partir de p escolhido e T inicial; "
                      "phi congelado da referencia pode nao satisfazer continuidade"),
    }
    with open(os.path.join(destino, "vento_congelado.json"), "x") as arquivo:
        json.dump(manifesto, arquivo, indent=2, sort_keys=True)
        arquivo.write("\n")
    print("Preparado: " + destino)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("referencia")
    parser.add_argument("destino")
    parser.add_argument("--tempo-vento", type=float, default=36000.0)
    parser.add_argument("--duracao", type=float, default=86400.0)
    parser.add_argument("--intervalo", type=float, default=288.0)
    parser.add_argument("--intervalo-trocas", type=int, default=1)
    parser.add_argument("--caso-malha", help="caso preparado cuja malha e contratos "
                        "substituem os da referencia (mesmas celulas, outros patches)")
    parser.add_argument("--remapa-tolerante", action="store_true",
                        help="patch novo que junta patches de origem com tipos de "
                        "contorno diferentes herda o bloco da origem majoritaria")
    args = parser.parse_args()
    prepara(os.path.abspath(args.referencia), os.path.abspath(args.destino),
            args.tempo_vento, args.duracao, args.intervalo, args.intervalo_trocas,
            os.path.abspath(args.caso_malha) if args.caso_malha else None,
            args.remapa_tolerante)


if __name__ == "__main__":
    main()
