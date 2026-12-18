#!/usr/bin/env python3
"""Conecta medias de patch do CFD ao modelo interno D69/D71/D73-D76.

Convencao verificada no OpenFOAM v2606 para wallHeatFlux com solarLoad:
  wallHeatFlux = fluxo convectivo parede->fluido - qr
Logo:
  conveccao fluido->parede = -(wallHeatFlux + qr)
  solar absorvido pela parede = -qr

No contrato legado, janelas virtuais recebem a media da fachada. No piloto
com janelas reais, cada patch fornece sua propria conveccao e radiacao.

Python 3.6, somente biblioteca padrao.
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys


RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
CASAS = ("A", "B", "C", "D")
ORIENTACOES = ("norte", "sul", "leste", "oeste")
sys.path.insert(0, os.path.join(RAIZ, "termica"))
import modelo_zona
sys.path.insert(0, os.path.join(RAIZ, "geometria"))
import gera_geometria as gg  # noqa: E402
CASAS_INFO = gg.le_casas()


def partes_cobertura(casa):
    if CASAS_INFO[casa].get("cobertura", "telhado_2_aguas") == "laje_exposta":
        return ("laje_cobertura",)
    return ("telhado_leste", "telhado_oeste")


def nome_patch_parede(casa, orientacao, zona=None):
    nome = "casa_{}_parede_{}".format(casa, orientacao)
    if casa == "C":
        if zona not in ("terreo", "superior"):
            raise ValueError("zona ausente para parede da casa C")
        nome += "_" + zona
    return nome


def nome_patch_janela(casa, orientacao, zona=None):
    nome = "casa_{}_janela_{}".format(casa, orientacao)
    if casa == "C":
        if zona not in ("terreo", "superior"):
            raise ValueError("zona ausente para janela da casa C")
        nome += "_" + zona
    return nome


def janelas_reais_da_orientacao(componentes, casa, orientacao, zona=None):
    """Devolve ``(patch_cfd, nome_componente)`` para janela agrupada ou individual.

    O contrato legado tem um componente ``janela_<orientacao>``; o contrato
    novo pode ter ``_1``, ``_2`` etc. Cada parte conserva seu proprio patch e
    portanto recebe a irradiancia e a temperatura de parede correspondentes.
    """
    base = "janela_" + orientacao
    nomes = sorted(nome for nome in componentes
                   if nome == base or nome.startswith(base + "_"))
    if not nomes:
        raise ValueError("componente de janela ausente: " + base)
    padrao = nome_patch_janela(casa, orientacao, zona)
    resultado = []
    for nome in nomes:
        patch = componentes[nome].get("patch_cfd")
        if patch is None:
            if len(nomes) != 1:
                raise ValueError("patch_cfd ausente em janela individual: " + nome)
            patch = padrao
        resultado.append((patch, nome))
    return resultado


def le_media(caso_cfd, patch):
    padrao = os.path.join(caso_cfd, "postProcessing", "media_" + patch,
                          "*", "surfaceFieldValue*.dat")
    candidatos = []
    for caminho in glob.glob(padrao):
        with open(caminho) as f:
            linhas = f.readlines()
        cab = next((x for x in linhas if x.startswith("# Time")), "")
        if "areaAverage(qr)" not in cab or "areaAverage(wallHeatFlux)" not in cab:
            continue
        dados = [x for x in linhas if x.strip() and not x.startswith("#")]
        if not dados:
            continue
        colunas = re.split(r"\s+", dados[-1].strip())
        if len(colunas) < 4:
            continue
        candidatos.append((float(colunas[0]), os.path.getmtime(caminho), {
            "tempo_cfd": float(colunas[0]),
            "qr_W_m2": float(colunas[1]),
            "wallHeatFlux_W_m2": float(colunas[2]),
            "temperatura_patch_K": float(colunas[3]),
            "arquivo": os.path.relpath(caminho, RAIZ)
        }))
    if not candidatos:
        raise ValueError("media valida ausente para o patch " + patch)
    return max(candidatos, key=lambda x: (x[0], x[1]))[2]


def prepara_entrada_medias(medias, entrada_base, temperatura_ceu,
                           identificacao_caso):
    with open(entrada_base) as f:
        entrada = json.load(f)
    janelas_reais = entrada.get("janelas_reais", False)
    por_casa = {c["nome"]: c for c in entrada["casas"]}
    for casa in CASAS:
        casa_entrada = por_casa[casa]
        if "zonas" in casa_entrada:
            grupos = []
            for zona in casa_entrada["zonas"]:
                componentes = {c["nome"]: c for c in zona["componentes"]}
                for ori in ORIENTACOES:
                    nomes = (("parede_" + ori,) if janelas_reais else
                             ("parede_" + ori, "janela_" + ori))
                    grupos.append((nome_patch_parede(casa, ori, zona["nome"]),
                                   nomes, componentes, 0.50))
                    if janelas_reais:
                        for patch, nome in janelas_reais_da_orientacao(
                                componentes, casa, ori, zona["nome"]):
                            if componentes[nome].get("abertura_cfd_ativa"):
                                continue
                            grupos.append((patch, (nome,), componentes,
                                           componentes[nome][
                                               "absortancia_solar_externa"]))
                if zona["nome"] == "superior":
                    for parte in partes_cobertura(casa):
                        grupos.append(("casa_{}_{}".format(casa, parte),
                                       (parte,), componentes, 0.60))
        else:
            componentes = {c["nome"]: c for c in casa_entrada["componentes"]}
            grupos = []
            for ori in ORIENTACOES:
                nomes = (("parede_" + ori,) if janelas_reais else
                         ("parede_" + ori, "janela_" + ori))
                grupos.append((nome_patch_parede(casa, ori), nomes, componentes, 0.50))
                if janelas_reais:
                    for patch, nome in janelas_reais_da_orientacao(
                            componentes, casa, ori):
                        if componentes[nome].get("abertura_cfd_ativa"):
                            continue
                        grupos.append((patch, (nome,), componentes,
                                       componentes[nome][
                                           "absortancia_solar_externa"]))
            for parte in partes_cobertura(casa):
                grupos.append(("casa_{}_{}".format(casa, parte),
                               (parte,), componentes, 0.60))
        for patch, nomes, componentes, alfa_patch in grupos:
            if patch not in medias:
                raise ValueError("media ausente para o patch " + patch)
            if alfa_patch <= 0.0:
                raise ValueError("absortancia nao positiva em " + patch)
            media = medias[patch]
            if janelas_reais:
                # solarLoad v2606 soma direto negativo a difuso e refletido
                # positivos em qr.
                q_solar_patch = (media["qr_W_m2"] -
                                 2.0 * media["qprimaryRad_W_m2"])
                if q_solar_patch < -1e-5:
                    raise ValueError("fluxo solar absorvido negativo em " + patch)
            else:
                q_solar_patch = -media["qr_W_m2"]
            q_conv = -(media["wallHeatFlux_W_m2"] + media["qr_W_m2"])
            # Irradiancia negativa nao tem interpretacao fisica para a janela.
            # O valor bruto permanece registrado em medias_externas.
            irradiancia = max(0.0, q_solar_patch / alfa_patch)
            for nome in nomes:
                comp = componentes[nome]
                comp["irradiancia_solar_W_m2"] = irradiancia
                comp["fluxo_solar_absorvido_externo_W_m2"] = (
                    comp["absortancia_solar_externa"] * irradiancia)
                comp["fluxo_conveccao_externo_para_superficie_W_m2"] = q_conv
                comp["temperatura_ceu_K"] = temperatura_ceu
    entrada["metodologia"] = "D71, D73, D74, D75 e D76"
    entrada["estado"] = ("acoplamento funcional CFD externo-zona interna; "
                         "propriedades meteorologicas e materiais ainda sao hipoteses")
    entrada["acoplamento_externo"] = {
        "caso_cfd": identificacao_caso,
        "temperatura_ceu_K": temperatura_ceu,
        "convencao": "qconv_ar_para_parede=-(wallHeatFlux+qr); qsolar_abs=-qr",
        "janelas": ("patches separados na malha" if janelas_reais else
                    "virtuais, sem recorte na malha externa"),
        "medias_externas": medias
    }
    return entrada


def prepara_entrada(caso_cfd, entrada_base, temperatura_ceu):
    medias = {}
    for casa in CASAS:
        if casa == "C":
            patches = [nome_patch_parede(casa, ori, zona)
                       for zona in ("terreo", "superior")
                       for ori in ORIENTACOES]
        else:
            patches = [nome_patch_parede(casa, ori) for ori in ORIENTACOES]
        patches += ["casa_{}_{}".format(casa, parte)
                    for parte in partes_cobertura(casa)]
        for patch in patches:
            medias[patch] = le_media(caso_cfd, patch)
    return prepara_entrada_medias(
        medias, entrada_base, temperatura_ceu,
        os.path.relpath(caso_cfd, RAIZ))


def temperaturas_patches(entrada, resultado):
    janelas_reais = entrada.get("janelas_reais", False)
    casas_entrada = {c["nome"]: c for c in entrada["casas"]}
    casas_saida = {c["nome"]: c for c in resultado["casas"]}
    saida = {}
    for casa in CASAS:
        entrada_casa = casas_entrada[casa]
        saida_casa = casas_saida[casa]
        if "zonas" in entrada_casa:
            zonas_saida = {z["nome"]: z for z in saida_casa["zonas"]}
            for zona in entrada_casa["zonas"]:
                ce = {c["nome"]: c for c in zona["componentes"]}
                cs = {c["nome"]: c for c in zonas_saida[zona["nome"]]["superficies"]}
                for ori in ORIENTACOES:
                    nomes = ("parede_" + ori, "janela_" + ori)
                    if janelas_reais:
                        temp = cs[nomes[0]]["temperatura_face_externa_K"]
                        for patch, nome in janelas_reais_da_orientacao(
                                ce, casa, ori, zona["nome"]):
                            if ce[nome].get("abertura_cfd_ativa"):
                                continue
                            saida[patch] = cs[nome]["temperatura_face_externa_K"]
                    else:
                        area = sum(ce[n]["area_m2"] for n in nomes)
                        temp = sum(ce[n]["area_m2"] *
                                   cs[n]["temperatura_face_externa_K"]
                                   for n in nomes) / area
                    saida[nome_patch_parede(casa, ori, zona["nome"])] = temp
                if zona["nome"] == "superior":
                    for ori in partes_cobertura(casa):
                        saida["casa_{}_{}".format(casa, ori)] = cs[ori][
                            "temperatura_face_externa_K"]
        else:
            ce = {c["nome"]: c for c in entrada_casa["componentes"]}
            cs = {c["nome"]: c for c in saida_casa["superficies"]}
            for ori in ORIENTACOES:
                nomes = ("parede_" + ori, "janela_" + ori)
                if janelas_reais:
                    temp = cs[nomes[0]]["temperatura_face_externa_K"]
                    for patch, nome in janelas_reais_da_orientacao(ce, casa, ori):
                        if ce[nome].get("abertura_cfd_ativa"):
                            continue
                        saida[patch] = cs[nome]["temperatura_face_externa_K"]
                else:
                    area = sum(ce[n]["area_m2"] for n in nomes)
                    temp = sum(ce[n]["area_m2"] * cs[n]["temperatura_face_externa_K"]
                               for n in nomes) / area
                saida[nome_patch_parede(casa, ori)] = temp
            for ori in partes_cobertura(casa):
                saida["casa_{}_{}".format(casa, ori)] = cs[ori][
                    "temperatura_face_externa_K"]
    return saida


def ultimo_tempo(caso_cfd):
    tempos = []
    for nome in os.listdir(caso_cfd):
        try:
            valor = float(nome)
        except ValueError:
            continue
        if os.path.isfile(os.path.join(caso_cfd, nome, "T")):
            tempos.append((valor, nome))
    if not tempos:
        raise ValueError("campo T temporal ausente no caso CFD")
    return max(tempos)[1]


def valor_contorno(campo, patch):
    texto = subprocess.check_output([
        "foamDictionary", campo,
        "-entry", "boundaryField.{}.value".format(patch), "-value"
    ]).decode("ascii").strip()
    partes = texto.replace(";", "").split()
    if len(partes) != 2 or partes[0] != "uniform":
        raise ValueError("valor de contorno nao uniforme em " + patch)
    return float(partes[1])


def atualiza_contorno(caso_cfd, temperaturas, relaxacao):
    if not (0.0 < relaxacao <= 1.0):
        raise ValueError("relaxacao deve estar em (0, 1]")
    tempo = ultimo_tempo(caso_cfd)
    campo = os.path.join(caso_cfd, tempo, "T")
    aplicadas = {}
    for patch, temperatura in sorted(temperaturas.items()):
        anterior = valor_contorno(campo, patch)
        aplicada = anterior + relaxacao * (temperatura - anterior)
        subprocess.check_call([
            "foamDictionary", campo,
            "-entry", "boundaryField.{}.value".format(patch),
            "-set", "uniform {:.10g}".format(aplicada)
        ])
        aplicadas[patch] = aplicada
    return os.path.relpath(campo, RAIZ), aplicadas


def grava_json(caminho, dados):
    diretorio = os.path.dirname(os.path.abspath(caminho))
    if not os.path.isdir(diretorio):
        os.makedirs(diretorio)
    with open(caminho, "w") as f:
        json.dump(dados, f, indent=2, sort_keys=True)
        f.write("\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("caso_cfd")
    parser.add_argument("--entrada-base", default=os.path.join(
        RAIZ, "termica", "caso_permanente_15h.json"))
    parser.add_argument("--entrada-acoplada", default=os.path.join(
        RAIZ, "termica", "caso_acoplado_15h.json"))
    parser.add_argument("--resultado", default=os.path.join(
        RAIZ, "termica", "resultado_acoplado_15h.json"))
    parser.add_argument("--temperatura-ceu-K", type=float, default=298.15)
    parser.add_argument("--atualizar-contorno", action="store_true")
    parser.add_argument("--relaxacao-contorno", type=float, default=0.20)
    args = parser.parse_args()
    caso_cfd = os.path.abspath(args.caso_cfd)
    entrada = prepara_entrada(caso_cfd, os.path.abspath(args.entrada_base),
                              args.temperatura_ceu_K)
    grava_json(args.entrada_acoplada, entrada)
    resultado = modelo_zona.calcula(os.path.abspath(args.entrada_acoplada))
    resultado["metodologia"] = "D71, D73, D74, D75 e D76"
    resultado["temperaturas_patches_K"] = temperaturas_patches(entrada, resultado)
    if args.atualizar_contorno:
        campo, aplicadas = atualiza_contorno(
            caso_cfd, resultado["temperaturas_patches_K"],
            args.relaxacao_contorno)
        resultado["campo_T_atualizado"] = campo
        resultado["relaxacao_contorno"] = args.relaxacao_contorno
        resultado["temperaturas_patches_aplicadas_K"] = aplicadas
    grava_json(args.resultado, resultado)
    for casa in resultado["casas"]:
        if "zonas" in casa:
            for zona in casa["zonas"]:
                print("casa {} {}: T_ar={:.3f} C, residuo={:.3e} W/m2".format(
                    casa["nome"], zona["nome"],
                    zona["temperatura_ar_interno_C"],
                    casa["residuo_maximo_final_W_m2"]))
        else:
            print("casa {}: T_ar={:.3f} C, residuo={:.3e} W/m2".format(
                casa["nome"], casa["temperatura_ar_interno_C"],
                casa["residuo_maximo_final_W_m2"]))
    print("entrada acoplada " + os.path.abspath(args.entrada_acoplada))
    print("resultado acoplado " + os.path.abspath(args.resultado))
    return 0


if __name__ == "__main__":
    sys.exit(main())
