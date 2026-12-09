#!/usr/bin/env python3
"""Valida arquitetura interna declarativa, sem criar CAD, malha ou CFD.

O nucleo nao depende de nomes de casas, quantidade de edificios, pisos ou
zonas. A configuracao fornece essas instancias; envelope e malha sao fontes
separadas para medidas realizadas.

Qualquer composicao e valida desde que siga a gramatica de
``identificadores_e4``: varios edificios, porao (cota negativa), sotao e
pisos de alturas diferentes, corredor como zona comum, apartamentos como
conteineres. Padroes globais de ``parametros.json`` (planta, pe-direito,
laje) podem ser trocados por edificio (``envelope_local_m``,
``espessura_laje_m``) e por piso (``planta_local_m``, ``altura_livre_m``).
"""
from __future__ import print_function

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import identificadores_e4 as d101

PADRAO = os.path.join(os.path.dirname(__file__), "arquitetura_e4.json")
PARAMETROS = os.path.join(os.path.dirname(__file__), "parametros.json")
EPS = 1e-12


def falha(mensagem):
    raise ValueError("arquitetura parametrica: " + mensagem)


def le_json(caminho):
    with open(caminho) as arquivo:
        return json.load(arquivo)


def numero(valor, onde, aceita_zero=False, aceita_negativo=False):
    if not isinstance(valor, (int, float)) or isinstance(valor, bool):
        falha(onde + " deve ser numero")
    if (valor < 0 and not aceita_negativo) or (not aceita_zero and valor <= 0):
        falha(onde + " deve ser " + ("nao negativo" if aceita_zero else "positivo"))
    return float(valor)


def retangulo(valor, onde, largura, profundidade, aceita_segmento=False):
    if not isinstance(valor, list) or len(valor) != 4:
        falha(onde + " deve ter quatro coordenadas")
    x0, y0, x1, y1 = [numero(v, onde, True) for v in valor]
    segmento = ((abs(x0 - x1) < EPS and y0 < y1) or
                (abs(y0 - y1) < EPS and x0 < x1))
    degenerado = abs(x0 - x1) < EPS or abs(y0 - y1) < EPS
    if (x0 < 0 or y0 < 0 or x1 > largura or y1 > profundidade or
            x0 > x1 or y0 > y1 or (degenerado and not (aceita_segmento and segmento))):
        falha(onde + " fora do envelope local")
    return (x0, y0, x1, y1)


def adiciona_id(vistos, objeto, onde, categoria):
    ident = objeto.get("id") if isinstance(objeto, dict) else None
    if not isinstance(ident, str) or not ident:
        falha(onde + " sem id estavel")
    try:
        d101.valida_id(ident, categoria)
    except ValueError as erro:
        falha("{}: {}".format(onde, erro))
    if ident in vistos:
        falha("id duplicado: " + ident)
    vistos.add(ident)
    return ident


def sobrepoem(a, b):
    return max(a[0], b[0]) < min(a[2], b[2]) and max(a[1], b[1]) < min(a[3], b[3])


def area_retangulo(a):
    return (a[2] - a[0]) * (a[3] - a[1])


def entidade(ident, tipo, zonas, dimensoes, posicao):
    return {"id": ident, "tipo": tipo, "papel_termico": "interface_interna",
            "papel_ventilatorio": "nenhum", "zonas_conectadas": zonas,
            "dimensoes_nominais_m": dimensoes,
            "posicao_referencia_m": posicao, "vinculos_malha": []}


def interface_compartilhada(a, b):
    if abs(a[2] - b[0]) < EPS or abs(b[2] - a[0]) < EPS:
        x = a[2] if abs(a[2] - b[0]) < EPS else b[2]
        y0, y1 = max(a[1], b[1]), min(a[3], b[3])
        if y1 - y0 > EPS:
            return (x, y0, x, y1)
    if abs(a[3] - b[1]) < EPS or abs(b[3] - a[1]) < EPS:
        y = a[3] if abs(a[3] - b[1]) < EPS else b[3]
        x0, x1 = max(a[0], b[0]), min(a[2], b[2])
        if x1 - x0 > EPS:
            return (x0, y, x1, y)
    return None


def igual_segmento(a, b):
    return all(abs(a[i] - b[i]) < EPS for i in range(4))


def porta_sobre_parede(centro, largura_porta, segmento):
    if not isinstance(centro, list) or len(centro) != 2:
        return False
    x, y = [numero(v, "centro de porta") for v in centro]
    x0, y0, x1, y1 = segmento
    margem = largura_porta / 2.0
    if abs(x0 - x1) < EPS:
        return abs(x - x0) < EPS and y - margem >= y0 - EPS and y + margem <= y1 + EPS
    return abs(y - y0) < EPS and x - margem >= x0 - EPS and x + margem <= x1 + EPS


def conectado(ids_zonas, pares):
    visitadas = set([next(iter(ids_zonas))])
    mudou = True
    while mudou:
        mudou = False
        for primeiro, segundo in pares:
            if primeiro in visitadas and segundo not in visitadas:
                visitadas.add(segundo); mudou = True
            if segundo in visitadas and primeiro not in visitadas:
                visitadas.add(primeiro); mudou = True
    return visitadas == ids_zonas


def valida_piso(piso, vistos, largura, profundidade, cota_anterior):
    piso_id = adiciona_id(vistos, piso, "piso", "piso")
    if "planta_local_m" in piso:
        planta = piso["planta_local_m"]
        if not isinstance(planta, list) or len(planta) != 2:
            falha(piso_id + " planta_local_m deve ser [largura, profundidade]")
        largura = numero(planta[0], piso_id + " largura da planta")
        profundidade = numero(planta[1], piso_id + " profundidade da planta")
    cota = numero(piso.get("cota_piso_m"), piso_id + " cota", True, True)
    altura = numero(piso.get("altura_livre_m"), piso_id + " altura livre")
    if cota_anterior is not None and cota <= cota_anterior + EPS:
        falha(piso_id + " nao esta acima do piso anterior")
    zonas = piso.get("zonas")
    if not isinstance(zonas, list) or not zonas:
        falha(piso_id + " sem zonas")
    ids_zonas, retangulos = set(), {}
    for zona in zonas:
        ident = adiciona_id(vistos, zona, "zona", "zona")
        ids_zonas.add(ident)
        retangulos[ident] = retangulo(zona.get("retangulo_local_m"), ident, largura, profundidade)
    valores = list(retangulos.values())
    for primeiro in range(len(valores)):
        for segundo in range(primeiro + 1, len(valores)):
            if sobrepoem(valores[primeiro], valores[segundo]):
                falha(piso_id + " tem zonas sobrepostas")
    if abs(sum(area_retangulo(item) for item in valores) - largura * profundidade) > EPS:
        falha(piso_id + " nao cobre exatamente a planta")

    esperadas = {}
    ids_ordenados = sorted(ids_zonas)
    for primeiro in range(len(ids_ordenados)):
        for segundo in range(primeiro + 1, len(ids_ordenados)):
            segmento = interface_compartilhada(retangulos[ids_ordenados[primeiro]], retangulos[ids_ordenados[segundo]])
            if segmento is not None:
                esperadas[(ids_ordenados[primeiro], ids_ordenados[segundo])] = segmento
    paredes = piso.get("paredes_internas", [])
    if not isinstance(paredes, list):
        falha(piso_id + " paredes_internas deve ser lista")
    por_parede, entidades = {}, []
    for parede in paredes:
        ident = adiciona_id(vistos, parede, "parede interna", "entidade")
        zonas_ligadas = parede.get("zonas_conectadas")
        if not isinstance(zonas_ligadas, list) or len(zonas_ligadas) != 2:
            falha(ident + " nao liga duas zonas")
        par = tuple(sorted(zonas_ligadas))
        if par not in esperadas:
            falha(ident + " nao corresponde a zonas adjacentes")
        segmento = retangulo(parede.get("segmento_local_m"), ident, largura, profundidade, True)
        if not igual_segmento(segmento, esperadas[par]):
            falha(ident + " nao coincide com a interface das zonas")
        if par in por_parede:
            falha(piso_id + " repete interface de parede")
        por_parede[par] = segmento
        entidades.append(entidade(ident, "parede", zonas_ligadas,
                                  {"comprimento_m": max(segmento[2] - segmento[0], segmento[3] - segmento[1]), "altura_m": altura},
                                  [0.5 * (segmento[0] + segmento[2]), 0.5 * (segmento[1] + segmento[3]), cota + 0.5 * altura]))
    if set(por_parede) != set(esperadas):
        falha(piso_id + " nao declara todas as paredes internas")
    portas = piso.get("portas_internas", [])
    if not isinstance(portas, list):
        falha(piso_id + " portas_internas deve ser lista")
    por_porta = set()
    for porta in portas:
        ident = adiciona_id(vistos, porta, "porta interna", "entidade")
        zonas_ligadas = porta.get("zonas_conectadas")
        if not isinstance(zonas_ligadas, list) or len(zonas_ligadas) != 2:
            falha(ident + " nao liga duas zonas")
        par = tuple(sorted(zonas_ligadas))
        if par not in por_parede:
            falha(ident + " nao pertence a uma parede interna")
        largura_porta = numero(porta.get("largura_m"), ident + " largura")
        altura_porta = numero(porta.get("altura_m"), ident + " altura")
        if not porta_sobre_parede(porta.get("centro_local_m"), largura_porta, por_parede[par]):
            falha(ident + " nao esta sobre a parede que liga suas zonas")
        if par in por_porta:
            falha(ident + " repete porta na mesma interface")
        por_porta.add(par)
        centro = porta["centro_local_m"]
        entidades.append(entidade(ident, "porta", zonas_ligadas,
                                  {"largura_m": largura_porta, "altura_m": altura_porta},
                                  [centro[0], centro[1], cota + 0.5 * altura_porta]))
    if set(por_parede) != por_porta:
        falha(piso_id + " tem parede interna sem porta")
    if ids_zonas and not conectado(ids_zonas, por_porta):
        falha(piso_id + " tem zonas sem rota por porta")
    return {"id": piso_id, "cota": cota, "altura": altura, "zonas": ids_zonas}, entidades


def valida_componentes(componentes, vistos, pisos, espessura_laje, largura, profundidade):
    if not isinstance(componentes, list):
        falha("componentes_verticais deve ser lista")
    zona_piso, entidades = {}, []
    for piso in pisos:
        for zona in piso["zonas"]:
            zona_piso[zona] = piso
    for componente in componentes:
        ident = adiciona_id(vistos, componente, "componente vertical", "entidade")
        baixo, alto = componente.get("zona_inferior"), componente.get("zona_superior")
        if baixo not in zona_piso or alto not in zona_piso or zona_piso[alto]["cota"] <= zona_piso[baixo]["cota"]:
            falha(ident + " nao liga dois pisos validos")
        if componente.get("tipo") == "laje":
            caixa = retangulo(componente.get("retangulo_local_m"), ident, largura, profundidade)
            espessura = numero(componente.get("espessura_m"), ident + " espessura")
            cota = numero(componente.get("cota_inferior_m"), ident + " cota", True, True)
            if abs(espessura - espessura_laje) > EPS or abs(cota - (zona_piso[baixo]["cota"] + zona_piso[baixo]["altura"])) > EPS:
                falha(ident + " diverge da laje entre pisos")
            entidades.append(entidade(ident, "laje", [baixo, alto],
                                      {"largura_m": caixa[2] - caixa[0], "comprimento_m": caixa[3] - caixa[1], "espessura_m": espessura},
                                      [0.5 * (caixa[0] + caixa[2]), 0.5 * (caixa[1] + caixa[3]), cota]))
        elif componente.get("tipo") == "escada":
            caixa = retangulo(componente.get("caixa_local_m"), ident, largura, profundidade)
            desnivel = numero(componente.get("desnivel_m"), ident + " desnivel")
            entidades.append(entidade(ident, "escada", [baixo, alto],
                                      {"largura_m": numero(componente.get("largura_m"), ident + " largura"), "desnivel_m": desnivel, "comprimento_m": caixa[3] - caixa[1]},
                                      [0.5 * (caixa[0] + caixa[2]), 0.5 * (caixa[1] + caixa[3]), zona_piso[baixo]["cota"] + 0.5 * desnivel]))
        else:
            falha(ident + " tem tipo vertical invalido")
    return entidades


def valida(dados, parametros):
    if not isinstance(dados, dict) or dados.get("versao") != "arquitetura-parametrica-0.2":
        falha("versao invalida")
    if not isinstance(dados.get("id"), str) or not dados["id"]:
        falha("id raiz invalido")
    for chave in ("altera_envelope_externo", "gera_grupos_fisicos_salome", "gera_patches_openfoam"):
        if dados.get("limites", {}).get(chave) is not False:
            falha("a arquitetura interna nao pode " + chave)
    largura = numero(parametros["casa_largura_m"]["valor"], "largura")
    profundidade = numero(parametros["casa_profundidade_m"]["valor"], "profundidade")
    altura = numero(parametros["pe_direito_m"]["valor"], "pe-direito")
    espessura = numero(parametros["espessura_laje_m"]["valor"], "espessura de laje")
    edificios = dados.get("edificios")
    if not isinstance(edificios, list) or not edificios:
        falha("sem edificios")
    vistos, entidades = set(), []
    for edificio in edificios:
        antes = set(vistos)
        edificio_id = adiciona_id(vistos, edificio, "edificio", "edificio")
        codigo = d101.analisa_id(edificio_id)["edificio"]
        if codigo == d101.RESERVADO_DOMINIO:
            falha(edificio_id + " usa codigo reservado")
        referencia = edificio.get("referencia_envelope")
        if referencia is not None and (not isinstance(referencia, str) or not referencia):
            falha(edificio_id + " com referencia de envelope invalida")
        larg_ed, prof_ed, esp_ed = largura, profundidade, espessura
        if "envelope_local_m" in edificio:
            envelope = edificio["envelope_local_m"]
            if not isinstance(envelope, list) or len(envelope) != 2:
                falha(edificio_id + " envelope_local_m deve ser [largura, profundidade]")
            larg_ed = numero(envelope[0], edificio_id + " largura")
            prof_ed = numero(envelope[1], edificio_id + " profundidade")
        if "espessura_laje_m" in edificio:
            esp_ed = numero(edificio["espessura_laje_m"], edificio_id + " espessura de laje")
        apartamentos = edificio.get("apartamentos")
        if not isinstance(apartamentos, list) or not apartamentos:
            falha(edificio_id + " sem apartamentos")
        pisos_do_edificio, componentes = [], []
        for apartamento in apartamentos:
            adiciona_id(vistos, apartamento, "apartamento", "apartamento")
            declarados = apartamento.get("pisos")
            if not isinstance(declarados, list) or not declarados:
                falha("apartamento sem pisos")
            anterior = None
            for piso in declarados:
                validado, entidades_piso = valida_piso(piso, vistos, larg_ed, prof_ed, anterior)
                pisos_do_edificio.append(validado); entidades.extend(entidades_piso); anterior = validado["cota"]
            componentes.extend(apartamento.get("componentes_verticais", []))
        entidades.extend(valida_componentes(componentes, vistos, pisos_do_edificio, esp_ed, larg_ed, prof_ed))
        for ident in sorted(vistos - antes):
            if d101.analisa_id(ident)["edificio"] != codigo:
                falha("{} nao pertence ao edificio {}".format(ident, edificio_id))
    return entidades


def rede_da_arquitetura(dados, entidades, origem_malha="sem_malha"):
    """Contrato ``rede-multizona-0.1`` das zonas e interfaces internas.

    O volume de ar de cada zona e retangulo x altura livre do piso; as
    interfaces internas vem de ``entidades`` (saida de ``valida``).
    Envoltoria externa e vinculos de malha pertencem a outra fonte.
    """
    rede = {"versao": "rede-multizona-0.1",
            "id": "rede:" + dados["id"].split(":", 1)[1],
            "origem_malha": origem_malha,
            "camadas": {"entradas": ["edificios", "apartamentos", "pisos", "zonas", "entidades"],
                        "grandezas_derivadas": ["inventario_semantico_malha"],
                        "estado": ["temperatura_zona", "pressao_zona"],
                        "resultados": ["balanco_energia_zona", "vazao_aresta"]},
            "edificios": [], "apartamentos": [], "pisos": [], "subdivisoes": [],
            "zonas": [], "entidades": []}
    for edificio in dados["edificios"]:
        rede["edificios"].append({"id": edificio["id"]})
        for apartamento in edificio["apartamentos"]:
            rede["apartamentos"].append({"id": apartamento["id"], "edificio_id": edificio["id"]})
            for piso in apartamento["pisos"]:
                rede["pisos"].append({"id": piso["id"], "apartamento_id": apartamento["id"]})
                for zona in piso["zonas"]:
                    rede["zonas"].append({
                        "id": zona["id"], "piso_id": piso["id"],
                        "apartamento_id": apartamento["id"],
                        "volume_ar_m3": area_retangulo(zona["retangulo_local_m"]) * piso["altura_livre_m"]})
    ventilacao = {"porta": "interzonal", "escada": "vertical"}
    for item in entidades:
        copia = dict(item)
        copia["papel_ventilatorio"] = ventilacao.get(item["tipo"], "nenhum")
        rede["entidades"].append(copia)
    return rede


def carrega(caminho=PADRAO):
    dados = le_json(caminho)
    return dados, valida(dados, le_json(PARAMETROS)["parametros"])


def main(argv):
    if len(argv) > 2:
        sys.exit("uso: valida_arquitetura_e4.py [arquitetura.json]")
    dados, entidades = carrega(argv[1] if len(argv) == 2 else PADRAO)
    print("ok: {} entidades internas em {}".format(len(entidades), dados["id"]))


if __name__ == "__main__":
    main(sys.argv)
