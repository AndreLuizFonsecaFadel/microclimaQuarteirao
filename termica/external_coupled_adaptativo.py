#!/usr/bin/env python3
"""Callback experimental MPI que usa tempo e deltaT publicados pelo CFD."""
import argparse
import copy
import json
import os
import sys
import time

import external_coupled_python as ext
import external_coupled_quadrantes as quadrantes
import modelo_zona
import tempo_adaptativo


def status_lock(caminho):
    try:
        with open(caminho) as arquivo:
            return arquivo.read().strip()
    except FileNotFoundError:
        if not os.path.isdir(os.path.dirname(caminho)):
            raise
        return None


def executa(caso):
    entrada_quadrantes = os.path.join(caso, "caso_quadrantes.json")
    usa_quadrantes = os.path.isfile(entrada_quadrantes)
    entrada = (entrada_quadrantes if usa_quadrantes else
               os.path.join(caso, "caso_janelas.json"))
    estado_path = os.path.join(caso, "termica_estado.json")
    comms = os.path.join(caso, "comms")
    dados = os.path.join(comms, "casasCoupled")
    lock = os.path.join(comms, "OpenFOAM.lock")
    if os.path.exists(estado_path):
        raise ValueError("estado anterior presente; retomada nao suportada")
    with open(entrada) as arquivo:
        contrato = json.load(arquivo)
    manifesto = os.path.join(caso, "vento_congelado.json")
    frequencia = 1
    if os.path.isfile(manifesto):
        with open(manifesto) as arquivo:
            frequencia = json.load(arquivo).get("intervalo_trocas_passos", 1)
    if not contrato.get("janelas_reais"):
        raise ValueError("requer janelas reais")
    caminho_aberturas = os.path.join(caso, "aberturas_cfd.json")
    manifesto_aberturas = None
    if os.path.isfile(caminho_aberturas):
        with open(caminho_aberturas) as arquivo:
            manifesto_aberturas = json.load(arquivo)
        if not manifesto_aberturas.get("janelas_abertas"):
            manifesto_aberturas = None
    # O contrato por quadrantes nao usa a temperatura de ceu diretamente:
    # cada troca recebe os fluxos de radiacao publicados pelo CFD.  O
    # contrato historico de uma zona ainda precisa deste dado.
    ceu = None if usa_quadrantes else contrato["temperatura_ceu_K"]
    estado_inicial = (quadrantes.inicializa(contrato) if usa_quadrantes else
                      modelo_zona.extrai_estado_temico(
                          modelo_zona.calcula_dados(contrato)))
    estado = {"versao": 1, "tempo_s": 0.0, "passos": 0,
              "estado_termico": estado_inicial}
    ext.grava_json(estado_path, estado)
    blocos = None
    pesos = None
    areas_geometricas = None
    blocos_aberturas = None
    pesos_aberturas = None
    areas_aberturas = None
    indice_cfd_anterior = 0
    inicio = time.time()
    while True:
        status = status_lock(lock)
        if status == "status=done":
            print("externalCoupled adaptativo: {} trocas".format(estado["passos"]))
            return
        prontos = (status is None and
                   os.path.isfile(os.path.join(dados, "T.out")) and
                   os.path.isfile(os.path.join(dados, "qr.out")) and
                   os.path.isfile(os.path.join(dados, "qprimaryRad_0.out")) and
                   os.path.isfile(os.path.join(dados, "patchFaces")) and
                    (not usa_quadrantes or
                    os.path.isfile(os.path.join(dados, "patchPoints"))))
        if prontos and manifesto_aberturas is not None:
            dados_aberturas = os.path.join(comms, "janelasAbertas")
            if not all(os.path.isfile(os.path.join(dados_aberturas, nome))
                       for nome in ("patchFaces", "p.out", "rho.out", "T.out", "U.out")):
                raise ValueError("externalCoupled nao entregou p/T/U/rho das janelas")
        if prontos:
            if blocos is None:
                blocos = ext.le_blocos_geometria(os.path.join(dados, "patchFaces"))
                if usa_quadrantes:
                    pesos, areas_geometricas = quadrantes.prepara_pesos(
                        dados, blocos, contrato.get("pesos_declarados"))
                    if manifesto_aberturas is not None:
                        blocos_aberturas = ext.le_blocos_geometria(
                            os.path.join(dados_aberturas, "patchFaces"))
                        pesos_aberturas, areas_aberturas = quadrantes.prepara_pesos(
                            dados_aberturas, blocos_aberturas,
                            contrato.get("pesos_declarados"))
            if frequencia == 1:
                indice_cfd, tempo, delta = tempo_adaptativo.le_passo(
                    os.path.join(comms, "tempo_cfd"), indice_cfd_anterior, estado["tempo_s"])
            else:
                indice_cfd, tempo, delta = tempo_adaptativo.le_troca_esparsa(
                    os.path.join(comms, "tempo_cfd"), indice_cfd_anterior,
                    estado["tempo_s"], frequencia)
            indice = estado["passos"] + 1
            dados_aberturas_troca = None
            if manifesto_aberturas is not None:
                dados_aberturas_troca = ext.calcula_aberturas(
                    dados_aberturas, manifesto_aberturas, indice)
                dados_aberturas_troca["diretorio"] = dados_aberturas
            if usa_quadrantes:
                contrato_troca = copy.deepcopy(contrato)
                if dados_aberturas_troca is not None:
                    ext.aplica_ventilacao_aberturas(contrato_troca,
                                                    dados_aberturas_troca)
                resultado = quadrantes.processa(
                    dados, blocos, pesos, areas_geometricas, contrato_troca,
                    estado["estado_termico"], delta, tempo, indice,
                    os.path.join(caso, "termica_trocas"), aberturas=(
                        dados_aberturas, blocos_aberturas, pesos_aberturas,
                        areas_aberturas) if dados_aberturas_troca is not None else None)
            else:
                resultado = ext.processa_troca(
                    dados, blocos, entrada, ceu, 0.2, indice,
                    os.path.join(caso, "termica_trocas"), estado["estado_termico"],
                    delta, tempo)
            if dados_aberturas_troca is not None:
                resultado["aberturas_cfd"] = ext.processa_aberturas(
                    dados_aberturas_troca, resultado)
                ext.grava_json(os.path.join(caso, "termica_trocas",
                                            "troca_{:04d}.json".format(indice)),
                               resultado)
            estado = {"versao": 1, "tempo_s": tempo, "passos": indice,
                      "estado_termico": modelo_zona.extrai_estado_temico(resultado)}
            indice_cfd_anterior = indice_cfd
            ext.grava_json(estado_path, estado)
            ext.grava_atomico(lock, "status=openfoam\n")
            print("troca {} tempo={:.15g} deltaT={:.15g}".format(
                indice, tempo, delta), flush=True)
            inicio = time.time()
        elif time.time() - inicio > 300:
            raise RuntimeError("timeout aguardando troca CFD")
        time.sleep(0.2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("caso")
    args = parser.parse_args()
    try:
        executa(os.path.abspath(args.caso))
    except (OSError, ValueError, RuntimeError) as erro:
        print("ERRO: {}".format(erro), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
