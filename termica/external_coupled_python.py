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
import aberturas
import checkpoint_transiente as checkpoint
sys.path.insert(0, os.path.join(RAIZ, "geometria"))
import identificadores_e4 as ids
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


def medias_generic(blocos, linhas, indice):
    """Media a primeira coluna de um campo scalar externalCoupled."""
    por_patch = separa_por_patch(blocos, linhas)
    saida = {}
    for patch, numero in blocos:
        valores = [linha[0] for linha in por_patch[patch]]
        if numero <= 0:
            raise ValueError("patch aberto sem faces: " + patch)
        saida[patch] = sum(valores) / float(numero)
    return saida


def zona_referencia_abertura(dado):
    """ID D101 preferencial; mantem manifestos legados compativeis."""
    if "zona_d101" in dado:
        return dado["zona_d101"]
    return dado["zona_modelo"]


def temperatura_zona(resultado, zona_referencia):
    """Temperatura da zona legada ou do ID D101 declarado no manifesto."""
    if zona_referencia.startswith("zona:"):
        for dado in resultado["casas"]:
            for zona in dado.get("zonas", []):
                try:
                    identificador = ids.zona_de_nome_execucao(zona["nome"])
                except ValueError:
                    try:
                        identificador = ids.zona_de_apelido(
                            dado["nome"], zona["nome"])
                    except ValueError:
                        continue
                if identificador == zona_referencia:
                    return zona["temperatura_ar_interno_C"] + 273.15
        raise ValueError("zona D101 ausente no resultado: " + zona_referencia)
    casa, separador, nivel = zona_referencia.partition("/")
    for dado in resultado["casas"]:
        if dado["nome"] != casa:
            continue
        if not separador:
            return dado["temperatura_ar_interno_C"] + 273.15
        for zona in dado.get("zonas", []):
            if zona["nome"] == nivel:
                return zona["temperatura_ar_interno_C"] + 273.15
    raise ValueError("zona termica ausente no resultado: " + zona_referencia)


def vetor_normal_patch(nome):
    """Normal para fora do dominio CFD (em direcao a casa), pelo patch E4."""
    if "_norte_" in nome:
        return (0.0, -1.0, 0.0)
    if "_sul_" in nome:
        return (0.0, 1.0, 0.0)
    if "_leste_" in nome:
        return (-1.0, 0.0, 0.0)
    if "_oeste_" in nome:
        return (1.0, 0.0, 0.0)
    raise ValueError("orientacao ausente no patch aberto: " + nome)


def escreve_retorno_generic(caminho, blocos, valores):
    linhas = ["# Values: value snGrad refValue refGrad valueFraction"]
    for patch, numero in blocos:
        linhas.append("# Patch: " + patch)
        linhas += [valores[patch]] * numero
    grava_atomico(caminho, "\n".join(linhas) + "\n")


def calcula_aberturas(diretorio, manifesto, indice):
    """Le p/rho/T e fecha a rede de pressao das janelas abertas."""
    blocos = le_blocos_geometria(os.path.join(diretorio, "patchFaces"))
    dados_p = le_linhas_numericas(os.path.join(diretorio, "p.out"), 2)
    dados_rho = le_linhas_numericas(os.path.join(diretorio, "rho.out"), 2)
    dados_t = le_linhas_numericas(os.path.join(diretorio, "T.out"), 2)
    pressao = medias_generic(blocos, dados_p, indice)
    densidade = medias_generic(blocos, dados_rho, indice)
    temperatura = medias_generic(blocos, dados_t, indice)
    por_patch = {x["patch_cfd"]: x for x in manifesto["janelas_abertas"]}
    if set(por_patch) != set(x[0] for x in blocos):
        raise ValueError("patches de abertura divergem do manifesto")
    entradas = []
    for patch, dado in sorted(por_patch.items()):
        entradas.append({"nome": patch,
                         "zona": zona_referencia_abertura(dado),
                         "pressao_externa_Pa": pressao[patch],
                         "area_m2": dado["area_efetiva_m2"],
                         "cd": dado["coeficiente_descarga"],
                         "rho_kg_m3": densidade[patch]})
    rho_medio = sum(densidade.values()) / float(len(densidade))
    internas = []
    for dado in manifesto.get("aberturas_internas", []):
        internas.append({"nome": dado["id"], "zona_a": dado["zona_a"],
                         "zona_b": dado["zona_b"],
                         "area_m2": dado["area_efetiva_m2"],
                         "cd": dado["coeficiente_descarga"],
                         # HIPOTESE: sem patch interno, usa a media rho das
                         # faces externas publicadas nesta mesma troca CFD.
                         "rho_kg_m3": rho_medio})
    zonas = sorted(set([x["zona"] for x in entradas] +
                       [x["zona_a"] for x in internas] +
                       [x["zona_b"] for x in internas]))
    # A rede completa E4 tem 20 nos, 40 janelas e 21 arestas internas. O
    # residual absoluto de 1e-7 kg/s e desprezivel perante as vazoes deste
    # smoke e evita estagnacao numerica da jacobiana por diferenca finita.
    # HIPOTESE: este teto e de integracao; nao e criterio de validacao fisica.
    rede = aberturas.resolve_rede_pressao(
        zonas, entradas, internas, tolerancia_kg_s=1e-7, max_iter=1000)
    return {"blocos": blocos, "por_patch": por_patch, "pressao": pressao, "densidade": densidade,
            "temperatura_externa": temperatura, "rede": rede,
            "vazoes": dict((x["nome"], x["vazao_entrando_kg_s"])
                           for x in rede["aberturas"]),
            "vazoes_internas": dict((x["nome"], x["vazao_a_para_b_kg_s"])
                                      for x in rede["aberturas_internas"])}


def aplica_ventilacao_aberturas(entrada, dados):
    """Insere entradas de ar e substitui ACH de fundo nas zonas afetadas."""
    por_zona = {}
    for patch, vazao in dados["vazoes"].items():
        if vazao > 0.0:
            zona = zona_referencia_abertura(dados["por_patch"][patch])
            por_zona.setdefault(zona, []).append({
                "vazao_kg_s": vazao,
                "temperatura_K": dados["temperatura_externa"][patch]})
    declaradas = set(zona_referencia_abertura(dado)
                     for dado in dados["por_patch"].values())
    encontradas = set()
    for casa in entrada["casas"]:
        if "zonas" in casa:
            for zona in casa["zonas"]:
                try:
                    chave = ids.zona_de_nome_execucao(zona["nome"])
                except ValueError:
                    try:
                        chave = ids.zona_de_apelido(casa["nome"], zona["nome"])
                    except ValueError:
                        chave = casa["nome"] + "/" + zona["nome"]
                if chave in declaradas:
                    encontradas.add(chave)
                    zona["condicoes_zona"]["ventilacao_aberturas"] = {
                        "substitui_renovacao_de_fundo": True,
                        "renovacoes_residuais_h": 0.0,
                        "entradas": por_zona.get(chave, [])}
        elif casa["nome"] in declaradas:
            encontradas.add(casa["nome"])
            casa["condicoes_zona"]["ventilacao_aberturas"] = {
                "substitui_renovacao_de_fundo": True,
                "renovacoes_residuais_h": 0.0,
                "entradas": por_zona.get(casa["nome"], [])}
    ausentes = declaradas - encontradas
    if ausentes:
        raise ValueError("zona de abertura ausente no contrato: " +
                         ", ".join(sorted(ausentes)))
    internas = dados.get("rede", {}).get("aberturas_internas", [])
    for casa in entrada["casas"]:
        if "zonas" not in casa:
            continue
        nomes = {}
        for zona in casa["zonas"]:
            try:
                identificador = ids.zona_de_nome_execucao(zona["nome"])
            except ValueError:
                try:
                    identificador = ids.zona_de_apelido(casa["nome"], zona["nome"])
                except ValueError:
                    continue
            nomes[identificador] = zona["nome"]
        arestas = []
        for abertura in internas:
            a, b = abertura["zona_a"], abertura["zona_b"]
            if a in nomes and b in nomes:
                arestas.append({"nome": abertura["nome"],
                                "zona_a": nomes[a], "zona_b": nomes[b],
                                "vazao_massa_kg_s": abertura[
                                    "vazao_a_para_b_kg_s"]})
        if arestas:
            casa["aberturas_ar"] = arestas


def processa_aberturas(dados, resultado):
    """Devolve p/T/U ao CFD depois de resolver o no termico.

    A velocidade e distribuida pela area da malha; somente a lei de orificio
    usa a area efetiva configurada. A parcela sensivel ja foi incluida no
    contrato termico antes da solucao desta troca.
    """
    blocos = dados["blocos"]
    por_patch = dados["por_patch"]
    densidade = dados["densidade"]
    vazoes = dados["vazoes"]
    retorno_p = {}
    retorno_u = {}
    retorno_t = {}
    for patch, numero in blocos:
        dado = por_patch[patch]
        mdot = vazoes[patch]
        rho = densidade[patch]
        area = dado["area_malha_m2"]
        normal = vetor_normal_patch(patch)
        velocidade = [mdot * n / (rho * area) for n in normal]
        retorno_p[patch] = "0 0 0 0 0"
        retorno_u[patch] = "(0 0 0) (0 0 0) ({:.12g} {:.12g} {:.12g}) (0 0 0) 1".format(*velocidade)
        temperatura = temperatura_zona(resultado, zona_referencia_abertura(dado))
        # mdot<0: ar sai da zona e entra no CFD; nesse sentido T e imposta.
        retorno_t[patch] = "0 0 {:.12g} 0 {}".format(
            temperatura, 1 if mdot < 0.0 else 0)
    diretorio = dados["diretorio"]
    escreve_retorno_generic(os.path.join(diretorio, "p.in"), blocos, retorno_p)
    escreve_retorno_generic(os.path.join(diretorio, "U.in"), blocos, retorno_u)
    escreve_retorno_generic(os.path.join(diretorio, "T.in"), blocos, retorno_t)
    return {"pressoes_zona_Pa": dados["rede"]["pressoes_zona_Pa"],
            "pressoes_externas_Pa": dados["pressao"],
            "temperaturas_externas_K": dados["temperatura_externa"],
            "vazoes_kg_s": vazoes,
            "vazoes_internas_kg_s": dados.get("vazoes_internas", {})}


def processa_troca(diretorio, blocos, entrada_base, temperatura_ceu,
                   relaxacao, indice, diretorio_resultados,
                   estado_anterior=None, delta_t_s=None, tempo_s=None,
                   dados_aberturas=None):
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
    if dados_aberturas is not None:
        aplica_ventilacao_aberturas(entrada, dados_aberturas)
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
    diretorio_aberturas = os.path.join(comms, "janelasAbertas")
    geometria = os.path.join(diretorio, "patchFaces")
    lock = os.path.join(comms, "OpenFOAM.lock")
    inicio = time.time()
    blocos = None
    indice = 0
    estado_path = args.estado_transiente or os.path.join(
        caso, "termica_estado.json")
    estado_execucao = None
    identidade = None
    manifesto_aberturas = None
    caminho_manifesto = os.path.join(caso, "aberturas_cfd.json")
    if os.path.isfile(caminho_manifesto):
        with open(caminho_manifesto) as f:
            manifesto_aberturas = json.load(f)
        if not manifesto_aberturas.get("janelas_abertas"):
            manifesto_aberturas = None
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
            dados_aberturas = None
            if manifesto_aberturas is not None:
                prontos_aberturas = all(os.path.isfile(os.path.join(
                    diretorio_aberturas, nome)) for nome in
                    ("patchFaces", "p.out", "rho.out", "T.out", "U.out"))
                if not prontos_aberturas:
                    raise ValueError("externalCoupled nao entregou p/T/U/rho das janelas")
                dados_aberturas = calcula_aberturas(
                    diretorio_aberturas, manifesto_aberturas, indice)
                dados_aberturas["diretorio"] = diretorio_aberturas
            resultado = processa_troca(
                diretorio, blocos, os.path.abspath(args.entrada_base),
                args.temperatura_ceu_K, args.relaxacao, indice,
                os.path.abspath(args.diretorio_resultados),
                (estado_execucao["estado_termico"]
                 if args.transiente else None),
                args.delta_t_s if args.transiente else None,
                (indice * args.delta_t_s
                 if args.transiente else None), dados_aberturas)
            if manifesto_aberturas is not None:
                resultado["aberturas_cfd"] = processa_aberturas(
                    dados_aberturas, resultado)
                # processa_troca registra a parte termica antes de receber
                # p/rho; sobrescreve o mesmo instante com a evidencia da rede.
                grava_json(os.path.join(args.diretorio_resultados,
                                         "troca_{:04d}.json".format(indice)),
                           resultado)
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
