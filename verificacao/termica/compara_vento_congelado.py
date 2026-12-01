#!/usr/bin/env python3
"""Compara zonas e temperatura externa nos tempos gravados de duas rodadas."""
import argparse
import json
import math
import os
import re
import sys

import compara_transiente

RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), "../.."))
sys.path.insert(0, os.path.join(RAIZ, "execucao"))
import prepara_vento_congelado


def confere_entradas(referencia, congelado, fim, intervalo):
    with open(os.path.join(congelado, "vento_congelado.json")) as arquivo:
        manifesto = json.load(arquivo)
    if (os.path.realpath(referencia) != manifesto["referencia"] or
            not math.isclose(fim, manifesto["duracao_s"], abs_tol=1e-8) or
            not math.isclose(intervalo, manifesto["intervalo_s"], abs_tol=1e-8)):
        raise ValueError("referencia ou tempos diferentes do manifesto")
    iguais = ("constant/polyMesh/points", "constant/polyMesh/faces",
              "constant/polyMesh/owner", "constant/polyMesh/neighbour",
              "constant/polyMesh/boundary", "constant/g",
              "constant/thermophysicalProperties", "constant/turbulenceProperties",
              "constant/radiationProperties", "constant/boundaryRadiationProperties",
              "system/fvSchemes", "0/T", "caso_quadrantes.json", "caso_janelas.json")
    for nome in iguais:
        hashes = [prepara_vento_congelado.hash_arquivo(os.path.join(caso, nome))
                  for caso in (referencia, congelado)]
        if hashes[0] != hashes[1]:
            raise ValueError("entrada diferente: " + nome)
    instante = format(manifesto["tempo_vento_s"], ".12g")
    for campo, esperado in manifesto["sha256_campos_vento"].items():
        for caminho in (os.path.join(referencia, instante, campo),
                        os.path.join(congelado, "0", campo)):
            if prepara_vento_congelado.hash_arquivo(caminho) != esperado:
                raise ValueError("campo de vento alterado: " + caminho)


def trocas(caso):
    pasta = os.path.join(caso, "termica_trocas")
    arquivos = []
    for nome in os.listdir(pasta):
        match = re.fullmatch(r"troca_(\d+)\.json", nome)
        if match:
            arquivos.append((int(match.group(1)), os.path.join(pasta, nome)))
    arquivos.sort()
    if not arquivos or any(indice != i for i, (indice, _) in enumerate(arquivos, 1)):
        raise ValueError("sequencia de trocas ausente ou incompleta: " + pasta)
    return [caminho for _, caminho in arquivos]


def le_troca(caminho):
    with open(caminho) as arquivo:
        dados = json.load(arquivo)
    tempo = dados["tempo_transiente_s"]
    if not math.isfinite(tempo):
        raise ValueError("tempo nao finito: " + caminho)
    return dados


def seleciona(arquivos, tempos):
    cache = {}

    def instante(i):
        if i not in cache:
            cache[i] = le_troca(arquivos[i])
        return cache[i]["tempo_transiente_s"]

    anteriores = 0
    for tempo in tempos:
        inicio, fim = anteriores, len(arquivos)
        while inicio < fim:
            meio = (inicio + fim) // 2
            if instante(meio) < tempo - 1e-7:
                inicio = meio + 1
            else:
                fim = meio
        indice = inicio
        if indice == len(arquivos) or not math.isclose(
                instante(indice), tempo, rel_tol=0, abs_tol=1e-7):
            raise ValueError("troca no tempo {} ausente".format(tempo))
        anteriores = indice + 1
        yield cache[indice]


def temperaturas(dados):
    zonas = {}
    for casa in dados["casas"]:
        for zona in casa["zonas"]:
            chave = casa["nome"] + "/" + zona["nome"]
            valor = zona["temperatura_ar_interno_K"]
            if chave in zonas or not math.isfinite(valor):
                raise ValueError("zona duplicada ou temperatura nao finita: " + chave)
            zonas[chave] = valor
    if len(zonas) != 20:
        raise ValueError("esperadas 20 zonas")
    return zonas


def compara(referencia, congelado, fim, intervalo):
    if (not all(math.isfinite(x) and x > 0 for x in (fim, intervalo)) or
            not math.isclose(fim / intervalo, round(fim / intervalo), abs_tol=1e-10)):
        raise ValueError("fim deve ser multiplo positivo do intervalo")
    tempos = [intervalo * i for i in range(1, round(fim / intervalo) + 1)]
    listas = [trocas(caso) for caso in (referencia, congelado)]
    registros = []
    amostras_zonas = {}
    externo = []
    for tempo, ref, teste in zip(tempos, seleciona(listas[0], tempos),
                                 seleciona(listas[1], tempos)):
        valores_ref, valores_teste = temperaturas(ref), temperaturas(teste)
        if set(valores_ref) != set(valores_teste):
            raise ValueError("zonas diferentes no tempo {}".format(tempo))
        for zona in sorted(valores_ref):
            a, b = valores_ref[zona], valores_teste[zona]
            registros.append({"tempo_s": tempo, "zona": zona,
                              "referencia_K": a, "congelado_K": b,
                              "diferenca_K": b - a})
            amostras_zonas.setdefault(zona, []).append((tempo, a, b))
        campos = [compara_transiente.le_campo(
            os.path.join(caso, format(tempo, ".12g"), "T"))
            for caso in (referencia, congelado)]
        externo.append({"tempo_s": tempo,
                        **compara_transiente.metricas(campos[1], campos[0])})
    resumo = {}
    for zona, amostras in amostras_zonas.items():
        dif = [b - a for _, a, b in amostras]
        pico_ref = max(amostras, key=lambda x: x[1])
        pico_teste = max(amostras, key=lambda x: x[2])
        resumo[zona] = {
            "diferenca_max_abs_K": max(abs(x) for x in dif),
            "diferenca_media_K": sum(dif) / len(dif),
            "rms_K": math.sqrt(sum(x * x for x in dif) / len(dif)),
            "pico_referencia_K": pico_ref[1],
            "tempo_pico_referencia_s": pico_ref[0],
            "pico_congelado_K": pico_teste[2],
            "tempo_pico_congelado_s": pico_teste[0],
        }
    return {"referencia": os.path.realpath(referencia),
            "congelado": os.path.realpath(congelado),
            "fim_s": fim, "intervalo_s": intervalo,
            "zonas": resumo, "amostras_zonas": registros,
            "temperatura_externa": externo}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("referencia")
    parser.add_argument("congelado")
    parser.add_argument("saida")
    parser.add_argument("--fim", type=float, default=86400)
    parser.add_argument("--intervalo", type=float, default=288)
    args = parser.parse_args()
    confere_entradas(args.referencia, args.congelado, args.fim, args.intervalo)
    resultado = compara(args.referencia, args.congelado, args.fim, args.intervalo)
    with open(args.saida, "x") as arquivo:
        json.dump(resultado, arquivo, indent=2, sort_keys=True)
        arquivo.write("\n")
    print("Comparacao gravada em " + args.saida)


if __name__ == "__main__":
    main()
