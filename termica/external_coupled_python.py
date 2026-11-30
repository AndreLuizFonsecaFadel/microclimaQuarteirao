#!/usr/bin/env python3
"""Programa Python externo para externalCoupled do OpenFOAM v2606 (D72, D78).

Le, por face, T.out (area, Twall, qDot, htc) e qr.out (qr, gradiente).
No piloto com janelas reais, le tambem qprimaryRad_0.out.
Resolve as zonas termicas existentes e devolve T.in no formato mixed:
refValue, refGrad, valueFraction. O retorno equivale a fixedValue relaxado.

Python 3.6, somente biblioteca padrao.
"""
import argparse
import json
import os
import sys
import time


RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(RAIZ, "termica"))
import acopla_externo_interno as acopla
import checkpoint_transiente as checkpoint
import modelo_zona


def le_blocos_geometria(caminho):
    """Retorna [(patch, numero_de_faces)] na ordem nativa de transferencia."""
    blocos = []
    with open(caminho) as f:
        linhas = [linha.strip() for linha in f]
    i = 0
    while i < len(linhas):
        if linhas[i].startswith("// Patch:"):
            partes = linhas[i].split()
            if len(partes) < 4:
                raise ValueError("cabecalho de patch invalido em " + caminho)
            patch = partes[-1]
            i += 1
            while i < len(linhas) and not linhas[i]:
                i += 1
            if i >= len(linhas):
                raise ValueError("contagem ausente para " + patch)
            blocos.append((patch, int(linhas[i])))
        i += 1
    if not blocos:
        raise ValueError("nenhum patch em " + caminho)
    return blocos


def le_linhas_numericas(caminho, colunas_minimas):
    linhas = []
    with open(caminho) as f:
        for numero, linha in enumerate(f, 1):
            texto = linha.strip()
            if not texto or texto.startswith("#") or texto.startswith("//"):
                continue
            valores = [float(x) for x in texto.split()]
            if len(valores) < colunas_minimas:
                raise ValueError("linha {} incompleta em {}".format(numero, caminho))
            linhas.append(valores)
    return linhas


def separa_por_patch(blocos, linhas):
    esperado = sum(n for patch, n in blocos)
    if len(linhas) != esperado:
        raise ValueError("numero de faces: arquivo {}, geometria {}".format(
            len(linhas), esperado))
    saida = {}
    inicio = 0
    for patch, numero in blocos:
        saida[patch] = linhas[inicio:inicio + numero]
        inicio += numero
    return saida


def calcula_medias(blocos, dados_t, dados_qr, indice, dados_primario=None):
    por_t = separa_por_patch(blocos, dados_t)
    por_qr = separa_por_patch(blocos, dados_qr)
    por_primario = (separa_por_patch(blocos, dados_primario)
                    if dados_primario is not None else None)
    medias = {}
    for patch, numero in blocos:
        areas = [linha[0] for linha in por_t[patch]]
        area = sum(areas)
        if numero <= 0 or area <= 0.0:
            raise ValueError("patch sem area positiva: " + patch)
        temperatura = sum(areas[i] * por_t[patch][i][1]
                          for i in range(numero)) / area
        # qDot do externalCoupledTemperature e o fluxo parede -> fluido.
        qdot = sum(areas[i] * por_t[patch][i][2]
                   for i in range(numero)) / area
        qr = sum(areas[i] * por_qr[patch][i][0]
                 for i in range(numero)) / area
        # Reconstroi wallHeatFlux para reutilizar exatamente o contrato D71:
        # wallHeatFlux = qDot - qr; logo qconv(ar->parede) = -qDot.
        medias[patch] = {
            "tempo_cfd": float(indice),
            "qr_W_m2": qr,
            "wallHeatFlux_W_m2": qdot - qr,
            "qDot_parede_para_fluido_W_m2": qdot,
            "temperatura_patch_K": temperatura,
            "area_m2": area,
            "numero_faces": numero,
            "arquivo": "externalCoupled/T.out e qr.out"
        }
        if por_primario is not None:
            medias[patch]["qprimaryRad_W_m2"] = sum(
                areas[i] * por_primario[patch][i][0]
                for i in range(numero)) / area
    return medias


def grava_atomico(caminho, texto):
    temporario = caminho + ".tmp"
    with open(temporario, "w") as f:
        f.write(texto)
        f.flush()
        os.fsync(f.fileno())
    os.rename(temporario, caminho)


def escreve_retorno(caminho, blocos, medias, temperaturas, relaxacao):
    linhas = ["# Values: refValue refGrad valueFraction"]
    aplicadas = {}
    for patch, numero in blocos:
        if patch not in temperaturas:
            raise ValueError("temperatura interna ausente para " + patch)
        anterior = medias[patch]["temperatura_patch_K"]
        aplicada = anterior + relaxacao * (temperaturas[patch] - anterior)
        aplicadas[patch] = aplicada
        linhas.append("# Patch: " + patch)
        linhas += ["{:.12g} 0 1".format(aplicada)] * numero
    grava_atomico(caminho, "\n".join(linhas) + "\n")
    return aplicadas


def grava_json(caminho, dados):
    grava_atomico(caminho, json.dumps(
        dados, indent=2, sort_keys=True) + "\n")


def processa_troca(diretorio, blocos, entrada_base, temperatura_ceu,
                   relaxacao, indice, diretorio_resultados,
                   estado_anterior=None, delta_t_s=None, tempo_s=None):
    dados_t = le_linhas_numericas(os.path.join(diretorio, "T.out"), 4)
    dados_qr = le_linhas_numericas(os.path.join(diretorio, "qr.out"), 2)
    with open(entrada_base) as f:
        janelas_reais = json.load(f).get("janelas_reais", False)
    dados_primario = None
    if janelas_reais:
        dados_primario = le_linhas_numericas(
            os.path.join(diretorio, "qprimaryRad_0.out"), 2)
    medias = calcula_medias(blocos, dados_t, dados_qr, indice, dados_primario)
    entrada = acopla.prepara_entrada_medias(
        medias, entrada_base, temperatura_ceu, "externalCoupled")
    if delta_t_s is None:
        resultado = modelo_zona.calcula_dados(entrada)
    else:
        resultado = modelo_zona.calcula_dados_transiente(
            entrada, estado_anterior, delta_t_s, tempo_s)
        resultado["passo_acoplamento"] = indice
        resultado["tempo_transiente_s"] = tempo_s
    temperaturas = acopla.temperaturas_patches(entrada, resultado)
    aplicadas = escreve_retorno(
        os.path.join(diretorio, "T.in"), blocos, medias, temperaturas,
        relaxacao)
    resultado["metodologia"] = "D72 externalCoupled nativo + Python"
    resultado["indice_troca"] = indice
    resultado["medias_externas"] = medias
    resultado["temperaturas_patches_K"] = temperaturas
    resultado["temperaturas_patches_aplicadas_K"] = aplicadas
    resultado["relaxacao_contorno"] = relaxacao
    if diretorio_resultados:
        if not os.path.isdir(diretorio_resultados):
            os.makedirs(diretorio_resultados)
        grava_json(os.path.join(
            diretorio_resultados, "troca_{:04d}.json".format(indice)), resultado)
    return resultado


def status_lock(caminho):
    if not os.path.isfile(caminho):
        return None
    with open(caminho) as f:
        return f.read().strip()


def executa(args):
    caso = os.path.abspath(args.caso_cfd)
    comms = os.path.join(caso, "comms")
    diretorio = os.path.join(comms, "casasCoupled")
    geometria = os.path.join(diretorio, "patchFaces")
    lock = os.path.join(comms, "OpenFOAM.lock")
    inicio = time.time()
    blocos = None
    indice = 0
    estado_path = args.estado_transiente or os.path.join(
        caso, "termica_estado.json")
    estado_execucao = None
    identidade = None
    if args.transiente:
        if args.delta_t_s is None or args.delta_t_s <= 0.0:
            raise ValueError("--transiente requer --delta-t-s positivo")
        if os.path.isfile(estado_path):
            with open(estado_path) as f:
                estado_execucao = json.load(f)
            if estado_execucao.get("versao") != 1:
                raise ValueError("versao de estado transiente desconhecida")
            indice = estado_execucao["passos"]
        else:
            with open(os.path.abspath(args.entrada_base)) as f:
                entrada_inicial = json.load(f)
            resultado_inicial = modelo_zona.calcula_dados(entrada_inicial)
            estado_execucao = {
                "versao": 1,
                "tempo_s": 0.0,
                "passos": 0,
                "estado_termico": modelo_zona.extrai_estado_temico(
                    resultado_inicial)
            }
            grava_json(estado_path, estado_execucao)
        if args.checkpoints:
            identidade = checkpoint.identidade(
                caso, os.path.abspath(args.entrada_base),
                args.delta_t_s, args.relaxacao)
    while True:
        estado = status_lock(lock)
        if estado == "status=done":
            print("externalCoupled: OpenFOAM terminou; {} trocas".format(indice))
            return 0
        arquivos_saida = (
            os.path.isfile(os.path.join(diretorio, "T.out")) and
            os.path.isfile(os.path.join(diretorio, "qr.out")))
        # patchFaces e escrito incrementalmente. So o leia depois que o
        # OpenFOAM entregou o controle (lock ausente) e fechou os .out.
        if (blocos is None and estado is None and arquivos_saida and
                os.path.isfile(geometria)):
            blocos = le_blocos_geometria(geometria)
            print("externalCoupled: {} patches, {} faces".format(
                len(blocos), sum(n for patch, n in blocos)))
        prontos = (blocos is not None and estado is None and arquivos_saida)
        if prontos:
            if identidade is not None and checkpoint.configuracao(caso) != identidade["controlDict"]:
                raise ValueError("configuracao do controlDict mudou durante a rodada")
            indice += 1
            resultado = processa_troca(
                diretorio, blocos, os.path.abspath(args.entrada_base),
                args.temperatura_ceu_K, args.relaxacao, indice,
                os.path.abspath(args.diretorio_resultados),
                (estado_execucao["estado_termico"]
                 if args.transiente else None),
                args.delta_t_s if args.transiente else None,
                (indice * args.delta_t_s
                 if args.transiente else None))
            if args.transiente:
                estado_execucao = {
                    "versao": 1,
                    "tempo_s": indice * args.delta_t_s,
                    "passos": estado_execucao["passos"] + 1,
                    "estado_termico": modelo_zona.extrai_estado_temico(
                        resultado)
                }
                grava_json(estado_path, estado_execucao)
                if identidade is not None and checkpoint.publica(
                        caso, estado_execucao, os.path.join(diretorio, "T.in"),
                        blocos, resultado["temperaturas_patches_aplicadas_K"],
                        identidade):
                    print("checkpoint conjunto salvo em t={:.9g} s".format(
                        estado_execucao["tempo_s"]))
            grava_atomico(lock, "status=openfoam\n")
            temperaturas = []
            for casa in resultado["casas"]:
                if "zonas" in casa:
                    temperaturas += ["{}-{}={:.3f}C".format(
                        casa["nome"], zona["nome"],
                        zona["temperatura_ar_interno_C"])
                        for zona in casa["zonas"]]
                else:
                    temperaturas.append("{}={:.3f}C".format(
                        casa["nome"], casa["temperatura_ar_interno_C"]))
            print("troca {}: {}".format(indice, ", ".join(temperaturas)))
            if args.transiente:
                print("estado termico salvo em t={:.6g} s".format(
                    estado_execucao["tempo_s"]))
            inicio = time.time()
        elif time.time() - inicio > args.timeout:
            raise RuntimeError("timeout aguardando OpenFOAM em " + comms)
        time.sleep(args.intervalo)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("caso_cfd")
    parser.add_argument("--entrada-base", default=os.path.join(
        RAIZ, "termica", "caso_permanente_15h.json"))
    parser.add_argument("--diretorio-resultados", default=os.path.join(
        RAIZ, "workspace", "externalCoupled_resultados"))
    parser.add_argument("--temperatura-ceu-K", type=float, default=298.15)
    parser.add_argument("--relaxacao", type=float, default=0.20)
    parser.add_argument("--intervalo", type=float, default=0.2)
    parser.add_argument("--timeout", type=float, default=600.0)
    parser.add_argument("--transiente", action="store_true")
    parser.add_argument("--delta-t-s", type=float)
    parser.add_argument("--estado-transiente")
    parser.add_argument("--checkpoints", action="store_true")
    args = parser.parse_args()
    if not (0.0 < args.relaxacao <= 1.0):
        parser.error("--relaxacao deve estar em (0, 1]")
    try:
        return executa(args)
    except (IOError, OSError, RuntimeError, ValueError) as erro:
        sys.stderr.write("ERRO: {}\n".format(erro))
        return 1


if __name__ == "__main__":
    sys.exit(main())
