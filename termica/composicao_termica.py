#!/usr/bin/env python3
"""Composicao termica: arquitetura D101 + superficies + solo -> contrato por zona.

Um documento ``composicao-termica-0.1`` declara, em um so lugar, tudo o que
separa uma composicao de outra (casas, porao, sotao, andares, calcada, rua,
grama...) e ``compoe`` o converte no contrato que o solver de zonas e o glue
leem, pelo mesmo caminho do E4 (``gera_contrato_d101.gera``). O validador e
estrito: chave desconhecida, zona sem superficie, patch sem material ou zona
enterrada com renovacao de ar sao recusados com a causa.

Campos (esquema em ``schemas/composicao_termica.schema.json``):
  versao                  "composicao-termica-0.1"
  arquitetura             documento ``arquitetura-parametrica-0.2`` (inline)
  temperatura_ceu_K       temperatura de ceu do balanco de onda longa
  solo.temperatura_profunda_K   T do solo profundo; **sem padrao**, declarar
  solo.patches            [{patch, material, area_m2}]: cada patch do CFD que e
                          chao ganha uma zona-reservatorio ``zona:solo/<patch>/unico``
  superficies             [{zona, tipo, orientacao, area_m2, patch?, peso?}]
                          ou {derivar: {opcoes}, acrescentar: [...]}: deriva da
                          geometria (``superficies_da_arquitetura``) e junta as
                          declaradas em ``acrescentar``
                          tipo: parede | janela | telhado | piso |
                          piso_solo | parede_enterrada (os dois ultimos sem
                          orientacao nem patch: contato direto com o solo)
  volumes_zonas           {zona_id: m3}: substitui o volume da arquitetura (ex.:
                          o do sotao pelo prisma de ``volume_telhado_duas_aguas``)
  condicoes_zonas         {zona_id: {renovacoes_ar_h?, ganho_interno_convectivo_W?}}
  propriedades_interfaces {laje|parede|porta: R, C, h_a, h_b, e_a, e_b} (opcional)

Hipoteses do modelo (nenhuma validada contra medicao):
  - o solo e uma zona de ar imposto (T profunda) ligada ao patch por uma camada
    efetiva (``materiais.camada_efetiva``), uma zona por patch: com um so
    componente por zona nao ha troca radiante lateral entre materiais;
  - piso_solo e parede_enterrada tem a face externa no solo profundo
    (h = 1000 W/m2K), o que e um limite superior do acoplamento;
  - porao enterrado exige renovacao de ar 0 (sem abertura acima do solo);
  - o chao e media por patch: sombra e sol sobre o mesmo patch nao se distinguem;
  - superficies sao declaradas ou derivadas da geometria com hipoteses declaradas
    em ``superficies_da_arquitetura`` (janelas por fracao uniforme, planta
    retangular, solo na cota 0).
"""
import copy
import json
import math
import os
import re
import sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
for sub in ("termica", "geometria", "microclimaQuarteiraoCpp/execucao"):
    sys.path.insert(0, os.path.join(RAIZ, sub))
import gera_contrato_d101
import identificadores_e4 as ids
import materiais
import superficies_da_arquitetura
import valida_arquitetura_e4 as arq
import valida_rede_multizona as rede_multizona

VERSAO = "composicao-termica-0.1"
CHAVES = {"versao", "arquitetura", "temperatura_ceu_K", "solo", "superficies",
          "condicoes_zonas", "propriedades_interfaces", "volumes_zonas"}
OBRIGATORIAS = {"versao", "arquitetura", "temperatura_ceu_K", "solo", "superficies"}
TIPOS_DO_SOLO = {"piso_solo": "piso", "parede_enterrada": "parede"}
TIPOS = gera_contrato_d101.TIPOS + tuple(TIPOS_DO_SOLO)
CONDICOES_ACEITAS = {"renovacoes_ar_h", "ganho_interno_convectivo_W"}
EDIFICIO_SOLO = "solo"
H_SOLO_PROFUNDO = 1000.0
TOKEN = re.compile(r"^[a-z][a-z0-9-]*$")
FAIXA_K = (180.0, 500.0)


def _numero(valor, nome, positivo=True):
    if (isinstance(valor, bool) or not isinstance(valor, (int, float))
            or not math.isfinite(valor) or (positivo and valor <= 0)):
        raise ValueError("{} invalido: {!r}".format(nome, valor))
    return float(valor)


def _temperatura(valor, nome):
    t = _numero(valor, nome)
    if not FAIXA_K[0] < t < FAIXA_K[1]:
        raise ValueError("{} fora de {} K: {}".format(nome, FAIXA_K, t))
    return t


def _chaves(dados, aceitas, obrigatorias, nome):
    extras = set(dados) - aceitas
    faltam = obrigatorias - set(dados)
    if extras or faltam:
        raise ValueError("{}: chaves desconhecidas {} ou ausentes {}".format(
            nome, sorted(extras), sorted(faltam)))


def volume_telhado_duas_aguas(largura_m, profundidade_m, subida_m, semi_vao_m,
                              cumeeira_largura_m):
    """Volume de ar do sotao: secao trapezoidal (com faixa plana na cumeeira)
    do telhado em duas aguas vezes a profundidade.

    semi_vao_m: distancia horizontal do beiral a cumeeira; subida_m: a altura
    que o telhado ganha nesse vao. E a mesma conta de ``adiciona_sotao.volume_sotao``.
    """
    meia = 0.5 * _numero(cumeeira_largura_m, "cumeeira_largura_m")
    for valor, nome in ((largura_m, "largura_m"), (profundidade_m, "profundidade_m"),
                        (subida_m, "subida_m"), (semi_vao_m, "semi_vao_m")):
        _numero(valor, nome)
    if meia >= semi_vao_m:
        raise ValueError("cumeeira maior que o vao util do telhado")
    altura = subida_m * (1.0 - meia / semi_vao_m)
    return 0.5 * (largura_m + 2.0 * meia) * altura * profundidade_m


def slug_do_patch(patch):
    slug = patch.replace("_", "-").lower()
    if not TOKEN.match(slug):
        raise ValueError("patch sem slug D101 valido: " + repr(patch))
    return slug


def _valida_solo(solo, catalogo):
    if not isinstance(solo, dict):
        raise ValueError("solo deve ser objeto")
    _chaves(solo, {"temperatura_profunda_K", "patches"},
            {"temperatura_profunda_K", "patches"}, "solo")
    t = _temperatura(solo["temperatura_profunda_K"], "solo.temperatura_profunda_K")
    vistos, slugs = set(), {}
    for item in solo["patches"]:
        _chaves(item, {"patch", "material", "area_m2"},
                {"patch", "material", "area_m2"}, "solo.patches")
        if item["patch"] in vistos:
            raise ValueError("patch de solo repetido: " + item["patch"])
        vistos.add(item["patch"])
        slug = slug_do_patch(item["patch"])
        if slug in slugs:
            raise ValueError("patches de solo colidem em {}: {} e {}".format(
                slug, slugs[slug], item["patch"]))
        slugs[slug] = item["patch"]
        if item["material"] not in catalogo["materiais"]:
            raise ValueError("material desconhecido em {}: {}".format(
                item["patch"], item["material"]))
        _numero(item["area_m2"], "area do patch " + item["patch"])
    return t


def superficies_do_doc(doc):
    """Lista de superficies: a declarada, ou a derivada da arquitetura."""
    valor = doc["superficies"]
    if isinstance(valor, list):
        return valor
    if not isinstance(valor, dict):
        raise ValueError("superficies deve ser lista ou {derivar, acrescentar}")
    _chaves(valor, {"derivar", "acrescentar"}, {"derivar"}, "superficies")
    if not isinstance(valor["derivar"], dict):
        raise ValueError("superficies.derivar deve ser objeto de opcoes")
    extras = valor.get("acrescentar", [])
    if not isinstance(extras, list):
        raise ValueError("superficies.acrescentar deve ser lista")
    return superficies_da_arquitetura.deriva(doc["arquitetura"], valor["derivar"]) \
        + copy.deepcopy(extras)


def valida(doc, catalogo=None):
    """Valida a composicao; devolve (rede, entidades, dados da arquitetura)."""
    catalogo = catalogo or materiais.carrega()
    if not isinstance(doc, dict):
        raise ValueError("composicao deve ser objeto")
    _chaves(doc, CHAVES, OBRIGATORIAS, "composicao")
    if doc["versao"] != VERSAO:
        raise ValueError("versao desconhecida: " + repr(doc["versao"]))
    _temperatura(doc["temperatura_ceu_K"], "temperatura_ceu_K")
    _valida_solo(doc["solo"], catalogo)

    with open(arq.PARAMETROS) as arquivo:
        parametros = json.load(arquivo)["parametros"]
    dados = copy.deepcopy(doc["arquitetura"])
    entidades = arq.valida(dados, parametros)
    rede = arq.rede_da_arquitetura(dados, entidades)
    rede_multizona.valida(rede, gramatica=True)
    zonas = {z["id"] for z in rede["zonas"]}
    if any(ids.analisa_id(z)["edificio"] == EDIFICIO_SOLO for z in zonas):
        raise ValueError("'solo' e o edificio reservado do reservatorio")

    condicoes = doc.get("condicoes_zonas", {})
    for zona, valores in condicoes.items():
        if zona not in zonas:
            raise ValueError("condicoes para zona inexistente: " + zona)
        if not isinstance(valores, dict) or set(valores) - CONDICOES_ACEITAS:
            raise ValueError("condicoes invalidas em {}: {}".format(zona, valores))
        for chave, valor in valores.items():
            _numero(valor, zona + "." + chave, positivo=False)
            if valor < 0:
                raise ValueError("{}.{} negativo".format(zona, chave))
    for tipo, props in doc.get("propriedades_interfaces", {}).items():
        if tipo not in ("laje", "parede", "porta") or set(props) != set(
                gera_contrato_d101.CHAVES_INTERFACE):
            raise ValueError("propriedades de interface invalidas: " + str(tipo))
        for chave, valor in props.items():
            _numero(valor, tipo + "." + chave)

    for zona, volume in doc.get("volumes_zonas", {}).items():
        if zona not in zonas:
            raise ValueError("volume para zona inexistente: " + zona)
        _numero(volume, "volume de " + zona)

    patches_solo = {i["patch"] for i in doc["solo"]["patches"]}
    por_zona = {}
    for item in superficies_do_doc(doc):
        _chaves(item, {"zona", "tipo", "orientacao", "area_m2", "patch", "peso"},
                {"zona", "tipo", "area_m2"}, "superficie")
        if item["zona"] not in zonas:
            raise ValueError("superficie de zona inexistente: " + str(item["zona"]))
        if item["tipo"] not in TIPOS:
            raise ValueError("tipo de superficie desconhecido: " + str(item["tipo"]))
        _numero(item["area_m2"], "area_m2 de " + item["zona"])
        solo = item["tipo"] in TIPOS_DO_SOLO
        if solo and ("orientacao" in item or "patch" in item):
            raise ValueError("{} nao tem orientacao nem patch ({})".format(
                item["tipo"], item["zona"]))
        if not solo and "orientacao" not in item:
            raise ValueError("superficie sem orientacao em " + item["zona"])
        if item.get("patch") in patches_solo:
            raise ValueError("patch de solo usado em superficie de edificio: "
                             + item["patch"])
        por_zona.setdefault(item["zona"], []).append(item)

    for zona in sorted(zonas):
        itens = por_zona.get(zona)
        if not itens:
            raise ValueError("zona sem superficie: " + zona)
        externa = sum(i["area_m2"] for i in itens if i["tipo"] not in TIPOS_DO_SOLO
                      and not (i["tipo"] == "piso" and i.get("orientacao") == "solo"))
        renov = condicoes.get(zona, {}).get(
            "renovacoes_ar_h", gera_contrato_d101.prototipos()[1]["renovacoes_ar_h"])
        if externa <= 0 and renov != 0:
            raise ValueError(
                "zona {} so toca o solo e tem renovacao de ar {}: declarar "
                "renovacoes_ar_h = 0 ou uma superficie externa".format(zona, renov))
    return rede, entidades, dados


def _zonas_do_solo(solo):
    return [{"id": "zona:{}/{}/unico".format(EDIFICIO_SOLO, slug_do_patch(i["patch"])),
             "volume_ar_m3": 1.0} for i in solo["patches"]]


def _aplica_materiais_do_solo(por_nome, material_do_patch, t_solo, catalogo):
    for zona, item in material_do_patch.items():
        alvo = por_nome[ids.nome_execucao(zona)]
        mat = materiais.propriedades(item["material"], catalogo)
        comp = alvo["componentes"][0]
        comp.update({
            "resistencia_condutiva_m2K_W": mat["resistencia_condutiva_m2K_W"],
            "capacidade_areal_J_m2K": mat["capacidade_areal_J_m2K"],
            "absortancia_solar_externa": mat["absortancia_solar"],
            "emissividade_externa": mat["emissividade"],
            "h_interno_W_m2K": materiais.H_INTERNO_RESERVATORIO,
            "temperatura_externa_K": t_solo, "irradiancia_solar_W_m2": 0.0})
        if mat["fracao_evaporativa_solar"]:
            comp["fracao_evaporativa_solar"] = mat["fracao_evaporativa_solar"]
        alvo["condicoes_zona"].update({"renovacoes_ar_h": 0.0,
                                       "temperatura_ar_imposta_K": t_solo})
        alvo["material"] = item["material"]


def contrato_do_solo(solo, temperatura_ceu_K, catalogo=None):
    """Contrato so das zonas-reservatorio do solo (a casa ``solo``), para
    acrescentar a um caso CFD que ja tem as casas. Cada patch declarado
    precisa existir na malha; o peso do patch e 1 na fatia da sua zona."""
    catalogo = catalogo or materiais.carrega()
    t_solo = _valida_solo(solo, catalogo)
    rede = {"zonas": _zonas_do_solo(solo), "entidades": []}
    envoltoria, material_do_patch = [], {}
    for item in solo["patches"]:
        zona = "zona:{}/{}/unico".format(EDIFICIO_SOLO, slug_do_patch(item["patch"]))
        material_do_patch[zona] = item
        envoltoria.append({"zona": zona, "tipo": "piso", "orientacao": "terreno",
                           "area_m2": item["area_m2"], "patch": item["patch"]})
    contrato = gera_contrato_d101.gera(rede, envoltoria, temperatura_ceu_K)
    por_nome = {z["nome"]: z for c in contrato["casas"] for z in c["zonas"]}
    _aplica_materiais_do_solo(por_nome, material_do_patch, t_solo, catalogo)
    return contrato


def compoe(doc, catalogo=None):
    """Contrato por zona (o mesmo formato de ``gera_contrato_d101.gera``)."""
    catalogo = catalogo or materiais.carrega()
    rede, _, _ = valida(doc, catalogo)
    t_solo = float(doc["solo"]["temperatura_profunda_K"])
    rede = copy.deepcopy(rede)
    rede["zonas"] = rede["zonas"] + _zonas_do_solo(doc["solo"])
    volumes = doc.get("volumes_zonas", {})
    for zona in rede["zonas"]:
        if zona["id"] in volumes:
            zona["volume_ar_m3"] = float(volumes[zona["id"]])

    envoltoria = []
    for item in superficies_do_doc(doc):
        novo = copy.deepcopy(item)
        if item["tipo"] in TIPOS_DO_SOLO:
            novo["tipo"] = TIPOS_DO_SOLO[item["tipo"]]
            novo["orientacao"] = "solo"
        envoltoria.append(novo)
    material_do_patch = {}
    for item in doc["solo"]["patches"]:
        zona = "zona:{}/{}/unico".format(EDIFICIO_SOLO, slug_do_patch(item["patch"]))
        material_do_patch[zona] = item
        envoltoria.append({"zona": zona, "tipo": "piso", "orientacao": "terreno",
                           "area_m2": item["area_m2"], "patch": item["patch"]})

    contrato = gera_contrato_d101.gera(
        rede, envoltoria, doc["temperatura_ceu_K"],
        doc.get("propriedades_interfaces"))

    por_nome = {z["nome"]: z for c in contrato["casas"] for z in c["zonas"]}
    for zona, valores in doc.get("condicoes_zonas", {}).items():
        por_nome[ids.nome_execucao(zona)]["condicoes_zona"].update(valores)
    _aplica_materiais_do_solo(por_nome, material_do_patch, t_solo, catalogo)
    for casa in contrato["casas"]:
        for zona in casa["zonas"]:
            for comp in zona["componentes"]:
                if comp["orientacao"] == "solo":
                    comp.update({"temperatura_externa_K": t_solo,
                                 "h_externo_W_m2K": H_SOLO_PROFUNDO,
                                 "absortancia_solar_externa": 0.0,
                                 "irradiancia_solar_W_m2": 0.0})
    contrato["gerado_por"] = "termica/composicao_termica.py"
    contrato["composicao"] = {"versao": VERSAO, "arquitetura": doc["arquitetura"]["id"],
                              "temperatura_solo_profundo_K": t_solo,
                              "estado": "hipoteses do modelo: ver docstring"}
    return contrato


def main():
    if len(sys.argv) != 3:
        sys.exit("uso: composicao_termica.py <composicao.json> <contrato.json>")
    with open(sys.argv[1]) as arquivo:
        contrato = compoe(json.load(arquivo))
    with open(sys.argv[2], "w") as arquivo:
        json.dump(contrato, arquivo, indent=2, sort_keys=True)
        arquivo.write("\n")
    zonas = sum(len(c["zonas"]) for c in contrato["casas"])
    print("{} casas, {} zonas -> {}".format(len(contrato["casas"]), zonas, sys.argv[2]))


if __name__ == "__main__":
    main()
