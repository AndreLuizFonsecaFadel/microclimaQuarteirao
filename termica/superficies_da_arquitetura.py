#!/usr/bin/env python3
"""Superficies da envoltoria derivadas da geometria da arquitetura D101.

Para cada zona de cada pavimento, a partir de ``retangulo_local_m``, da cota e
da altura livre:
  - paredes: cada aresta do retangulo sobre o contorno do envelope
    (``envelope_local_m`` ou o padrao de parametros.json); area = comprimento x
    altura livre; a orientacao sai do lado do envelope (y = 0 sul, x = largura
    leste, y = profundidade norte, x = 0 oeste), girada por ``rotacao_graus``;
  - janelas: fracao ``fracao_janela_parede`` da area bruta da parede (parede
    liquida = bruta - janela);
  - telhado: area da zona nao coberta por laje acima (``zona_inferior`` ==
    zona); area real = projecao / cos(``inclinacao_telhado_graus``);
  - piso_solo: area da zona sem laje abaixo, desde que a cota do piso seja <= 0;
    piso suspenso sem zona abaixo e recusado (nao ha modelo declarado);
  - parede_enterrada: parede da parte do pe-direito abaixo de cota 0.

Hipoteses (PENDENTE-d101-superficies-derivadas): planta retangular alinhada aos
eixos, telhado plano ou de inclinacao unica, janelas distribuidas por fracao
uniforme (a arquitetura nao declara aberturas externas), solo na cota 0. A
fracao de janelas padrao (0.20) e de conhecimento geral, nao medida.

Patches: com ``formato_patch`` (campos {edificio}, {tipo}, {orientacao}) cada
superficie ganha o patch do CFD; superficies que dividem o patch recebem
``peso`` proporcional a area (a soma por patch e 1).
"""
import argparse
import json
import math
import os
import sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
for sub in ("geometria", "termica"):
    sys.path.insert(0, os.path.join(RAIZ, sub))
import valida_arquitetura_e4 as arq

FRACAO_JANELA_PADRAO = 0.20
LADOS = ("sul", "oeste", "norte", "leste")
TOLERANCIA_M = 1e-6
OPCOES = {"fracao_janela_parede", "inclinacao_telhado_graus", "rotacao_graus",
          "formato_patch"}


def _gira(lado, rotacao_graus):
    passos = rotacao_graus / 90.0
    if passos != int(passos):
        raise ValueError("rotacao_graus deve ser multiplo de 90")
    return LADOS[(LADOS.index(lado) + int(passos)) % 4]


def _intersecao(a, b):
    largura = min(a[2], b[2]) - max(a[0], b[0])
    altura = min(a[3], b[3]) - max(a[1], b[1])
    return largura * altura if largura > 0 and altura > 0 else 0.0


def _envelope(edificio):
    if "envelope_local_m" in edificio:
        return [float(v) for v in edificio["envelope_local_m"]]
    with open(arq.PARAMETROS) as arquivo:
        p = json.load(arquivo)["parametros"]
    return [float(p["casa_largura_m"]["valor"]), float(p["casa_profundidade_m"]["valor"])]


def _arestas_do_envelope(retangulo, envelope):
    x0, y0, x1, y1 = retangulo
    largura, profundidade = envelope
    achadas = []
    if abs(y0) < TOLERANCIA_M:
        achadas.append(("sul", x1 - x0))
    if abs(y1 - profundidade) < TOLERANCIA_M:
        achadas.append(("norte", x1 - x0))
    if abs(x0) < TOLERANCIA_M:
        achadas.append(("oeste", y1 - y0))
    if abs(x1 - largura) < TOLERANCIA_M:
        achadas.append(("leste", y1 - y0))
    return achadas


def deriva(arquitetura, opcoes=None):
    opcoes = dict(opcoes or {})
    desconhecidas = set(opcoes) - OPCOES
    if desconhecidas:
        raise ValueError("opcoes desconhecidas: " + ", ".join(sorted(desconhecidas)))
    fracao = opcoes.get("fracao_janela_parede", FRACAO_JANELA_PADRAO)
    inclinacao = opcoes.get("inclinacao_telhado_graus", 0.0)
    rotacao = opcoes.get("rotacao_graus", 0.0)
    formato = opcoes.get("formato_patch")
    for nome, valor in (("fracao_janela_parede", fracao),
                        ("inclinacao_telhado_graus", inclinacao),
                        ("rotacao_graus", rotacao)):
        if isinstance(valor, bool) or not isinstance(valor, (int, float)) \
                or not math.isfinite(valor):
            raise ValueError("{} invalido: {!r}".format(nome, valor))
    if not 0.0 <= fracao < 1.0:
        raise ValueError("fracao_janela_parede deve estar em [0, 1)")
    if not 0.0 <= inclinacao < 80.0:
        raise ValueError("inclinacao_telhado_graus deve estar em [0, 80)")
    _gira("sul", rotacao)
    fator_telhado = 1.0 / math.cos(math.radians(inclinacao))

    superficies = []
    for edificio in arquitetura["edificios"]:
        token = edificio["id"].split(":", 1)[1]
        envelope = _envelope(edificio)
        lajes = [c for apt in edificio["apartamentos"]
                 for c in apt.get("componentes_verticais", []) if c.get("tipo") == "laje"]
        for apt in edificio["apartamentos"]:
            for piso in apt["pisos"]:
                cota, altura = float(piso["cota_piso_m"]), float(piso["altura_livre_m"])
                for zona in piso["zonas"]:
                    retangulo = [float(v) for v in zona["retangulo_local_m"]]
                    area = (retangulo[2] - retangulo[0]) * (retangulo[3] - retangulo[1])
                    base = {"zona": zona["id"], "_edificio": token}
                    enterrada = min(altura, max(0.0, -cota))
                    for lado, comprimento in _arestas_do_envelope(retangulo, envelope):
                        if enterrada > 0:
                            superficies.append(dict(
                                base, tipo="parede_enterrada",
                                area_m2=comprimento * enterrada))
                        livre = altura - enterrada
                        if livre <= 0:
                            continue
                        bruta = comprimento * livre
                        orientacao = _gira(lado, rotacao)
                        if fracao > 0:
                            superficies.append(dict(
                                base, tipo="janela", orientacao=orientacao,
                                area_m2=bruta * fracao))
                        superficies.append(dict(
                            base, tipo="parede", orientacao=orientacao,
                            area_m2=bruta * (1.0 - fracao)))
                    coberta = sum(_intersecao(retangulo, laje["retangulo_local_m"])
                                  for laje in lajes if laje["zona_inferior"] == zona["id"])
                    if area - coberta > TOLERANCIA_M:
                        lado = "oeste" if (retangulo[0] + retangulo[2]) / 2.0 \
                            < envelope[0] / 2.0 else "leste"
                        superficies.append(dict(
                            base, tipo="telhado", orientacao="telhado_" + lado,
                            area_m2=(area - coberta) * fator_telhado))
                    apoiada = sum(_intersecao(retangulo, laje["retangulo_local_m"])
                                  for laje in lajes if laje["zona_superior"] == zona["id"])
                    if area - apoiada > TOLERANCIA_M:
                        if cota > TOLERANCIA_M:
                            raise ValueError(
                                "piso suspenso sem zona abaixo (cota {} m): {}".format(
                                    cota, zona["id"]))
                        superficies.append(dict(base, tipo="piso_solo",
                                                area_m2=area - apoiada))
    return _com_patches(superficies, formato)


def _com_patches(superficies, formato):
    grupos = {}
    for item in superficies:
        token = item.pop("_edificio")
        if formato and item["tipo"] in ("parede", "janela", "telhado"):
            item["patch"] = formato.format(
                edificio=token, tipo=item["tipo"], orientacao=item["orientacao"])
            grupos.setdefault(item["patch"], []).append(item)
    for itens in grupos.values():
        total = sum(i["area_m2"] for i in itens)
        if len(itens) > 1:
            for item in itens:
                item["peso"] = item["area_m2"] / total
    return superficies


def main():
    analisador = argparse.ArgumentParser(description=__doc__)
    analisador.add_argument("arquitetura", help="arquitetura-parametrica-0.2 (JSON)")
    analisador.add_argument("--janela", type=float, default=FRACAO_JANELA_PADRAO)
    analisador.add_argument("--inclinacao", type=float, default=0.0)
    analisador.add_argument("--rotacao", type=float, default=0.0)
    analisador.add_argument("--formato-patch")
    args = analisador.parse_args()
    with open(args.arquitetura) as arquivo:
        dados = json.load(arquivo)
    with open(arq.PARAMETROS) as arquivo:
        parametros = json.load(arquivo)["parametros"]
    arq.valida(json.loads(json.dumps(dados)), parametros)
    opcoes = {"fracao_janela_parede": args.janela, "inclinacao_telhado_graus": args.inclinacao,
              "rotacao_graus": args.rotacao}
    if args.formato_patch:
        opcoes["formato_patch"] = args.formato_patch
    print(json.dumps(deriva(dados, opcoes), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
