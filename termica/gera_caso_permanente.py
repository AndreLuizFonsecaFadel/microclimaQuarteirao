#!/usr/bin/env python3
"""Gera o contrato do modelo de zonas termicas (D69, D73-D78).

Le a geometria parametrica, confere as areas totais contra o artefato
familias/quarteirao/cenarios/E4/geometria.json e divide paredes/telhado por
orientacao. As condicoes externas sinteticas sao somente um teste de software;
na aplicacao fisica elas serao substituidas por medias de patches do OpenFOAM.

Uso:
    python3 termica/gera_caso_permanente.py
    python3 termica/gera_caso_permanente.py --conferir

Python 3.6, somente biblioteca padrao.
"""
import hashlib
import json
import math
import os
import sys


RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
ARQ_SAIDA = os.path.join(RAIZ, "termica", "caso_permanente_15h.json")


def le_json(relativo):
    with open(os.path.join(RAIZ, relativo)) as f:
        return json.load(f)


def md5(relativo):
    h = hashlib.md5()
    with open(os.path.join(RAIZ, relativo), "rb") as f:
        for bloco in iter(lambda: f.read(65536), b""):
            h.update(bloco)
    return h.hexdigest()


def resistencia(elemento):
    total = 0.0
    for camada in elemento["camadas"]:
        if "resistencia_m2K_W" in camada:
            total += camada["resistencia_m2K_W"]
        else:
            total += camada["espessura_m"] / camada["condutividade_W_mK"]
    return total


def capacidade_areal(elemento):
    total = 0.0
    for camada in elemento["camadas"]:
        if "espessura_m" not in camada:
            continue
        if "capacidade_volumetrica_J_m3K" not in camada:
            raise ValueError("capacidade volumetrica ausente na camada " +
                             camada["nome"])
        total += (camada["espessura_m"] *
                  camada["capacidade_volumetrica_J_m3K"])
    if total <= 0.0:
        raise ValueError("capacidade areal nao positiva no elemento")
    return total


def componente(nome, tipo, orientacao, area, elemento, condicao, temperatura_externa):
    return {
        "nome": nome,
        "tipo": tipo,
        "orientacao": orientacao,
        "area_m2": round(area, 8),
        "resistencia_condutiva_m2K_W": round(resistencia(elemento), 10),
        "capacidade_areal_J_m2K": round(capacidade_areal(elemento), 6),
        "h_interno_W_m2K": elemento["h_interno_W_m2K"],
        "emissividade_interna": elemento["emissividade_interna"],
        "emissividade_externa": elemento.get("emissividade_externa", 0.90),
        "absortancia_solar_externa": elemento["absortancia_solar_externa"],
        "transmitancia_solar": elemento["transmitancia_solar"],
        "temperatura_externa_K": temperatura_externa,
        "h_externo_W_m2K": condicao["h_externo_W_m2K"],
        "irradiancia_solar_W_m2": condicao["irradiancia_solar_W_m2"],
        "fluxo_lw_externo_W_m2": condicao["fluxo_lw_externo_W_m2"]
    }


def componentes_externos(paredes_brutas, area_janelas_total, cobertura,
                         area_cobertura_total, area_inclinada, area_piso_solo,
                         elementos, por_orientacao, temperaturas,
                         incluir_cobertura=True, incluir_piso=True):
    area_paredes_total = sum(paredes_brutas.values())
    componentes = []
    for orientacao in ("norte", "sul", "leste", "oeste"):
        fracao = paredes_brutas[orientacao] / area_paredes_total
        area_janela = area_janelas_total * fracao
        area_opaca = paredes_brutas[orientacao] - area_janela
        componentes.append(componente("parede_" + orientacao, "parede", orientacao,
                                      area_opaca, elementos["parede"],
                                      por_orientacao[orientacao],
                                      temperaturas["ar_externo_K"]))
        componentes.append(componente("janela_" + orientacao, "janela", orientacao,
                                      area_janela, elementos["janela"],
                                      por_orientacao[orientacao],
                                      temperaturas["ar_externo_K"]))

    if incluir_cobertura:
        if cobertura == "laje_exposta":
            componentes.append(componente("laje_cobertura", "laje_cobertura",
                                          "cobertura_horizontal", area_cobertura_total,
                                          elementos["laje_cobertura"],
                                          por_orientacao["cobertura_horizontal"],
                                          temperaturas["ar_externo_K"]))
        else:
            for orientacao in ("telhado_leste", "telhado_oeste"):
                componentes.append(componente(orientacao, "telhado", orientacao,
                                              area_inclinada, elementos["telhado"],
                                              por_orientacao[orientacao],
                                              temperaturas["ar_externo_K"]))
    if incluir_piso:
        componentes.append(componente("piso_solo", "piso", "solo", area_piso_solo,
                                      elementos["piso"], por_orientacao["solo"],
                                      temperaturas["solo_profundo_K"]))
    return componentes


def gera_casa(nome, info, p, termica, condicoes, medido):
    largura = p["casa_largura_m"]
    profundidade = p["casa_profundidade_m"]
    pe = p["pe_direito_m"]
    pavimentos = info["pavimentos"]
    h_beiral = pavimentos * (pe + p["espessura_laje_m"])
    flecha = p["inclinacao_telhado"] * largura / 2.0
    cobertura = info.get("cobertura", "telhado_2_aguas")
    area_empena = 0.0 if cobertura == "laje_exposta" else 0.5 * largura * flecha

    paredes_brutas = {
        "norte": largura * h_beiral + area_empena,
        "sul": largura * h_beiral + area_empena,
        "leste": profundidade * h_beiral,
        "oeste": profundidade * h_beiral
    }
    area_piso_total = largura * profundidade * pavimentos
    area_janelas_total = termica["zona"]["fracao_janela_area_piso"] * area_piso_total
    area_paredes_total = sum(paredes_brutas.values())
    if area_janelas_total >= area_paredes_total:
        raise ValueError("area de janelas excede paredes na casa " + nome)

    area_inclinada = profundidade * math.sqrt((largura / 2.0) ** 2 + flecha ** 2)
    area_cobertura_total = largura * profundidade if cobertura == "laje_exposta" else 2.0 * area_inclinada
    patch_cobertura = "casa_{}_{}".format(
        nome, "laje_cobertura" if cobertura == "laje_exposta" else "telhado")
    area_piso_solo = largura * profundidade

    tolerancia = 1e-5
    comparacoes = {
        "paredes": (area_paredes_total, medido["casa_{}_paredes".format(nome)]["area_m2"]),
        "cobertura": (area_cobertura_total, medido[patch_cobertura]["area_m2"]),
        "piso": (area_piso_solo, medido["casa_{}_piso".format(nome)]["area_m2"])
    }
    for parte, valores in comparacoes.items():
        if abs(valores[0] - valores[1]) > tolerancia:
            raise ValueError("area {} da casa {} diverge do artefato: {} vs {}".format(
                parte, nome, valores[0], valores[1]))

    elementos = termica["elementos"]
    por_orientacao = condicoes["condicoes_por_orientacao"]
    base = {
        "nome": nome,
        "pavimentos": pavimentos,
        "cobertura": cobertura,
        "volume_ar_m3": round(largura * profundidade * pe * pavimentos, 8),
        "area_piso_total_m2": round(area_piso_total, 8),
        "area_janelas_total_m2": round(area_janelas_total, 8),
        "controle_geometrico": {
            "fonte_medida": "familias/quarteirao/cenarios/E4/geometria.json",
            "paredes_medidas_m2": comparacoes["paredes"][1],
            "cobertura_medido_m2": comparacoes["cobertura"][1],
            "tipo_cobertura": cobertura,
            "piso_medido_m2": comparacoes["piso"][1],
            "areas_recompostas_conferidas": True
        }
    }
    if nome != "C":
        base["condicoes_zona"] = termica["zona"]
        base["componentes"] = componentes_externos(
            paredes_brutas, area_janelas_total, cobertura, area_cobertura_total,
            area_inclinada, area_piso_solo, elementos, por_orientacao,
            condicoes["temperaturas"])
        return base

    # D73-D74: o sobrado C tem duas zonas. As empenas pertencem somente ao
    # pavimento superior; metade da area virtual total de janelas vai para
    # cada pavimento e e redistribuida por suas areas brutas de fachada.
    paredes_terreo = {
        "norte": largura * (pe + p["espessura_laje_m"]),
        "sul": largura * (pe + p["espessura_laje_m"]),
        "leste": profundidade * (pe + p["espessura_laje_m"]),
        "oeste": profundidade * (pe + p["espessura_laje_m"])
    }
    paredes_superior = {
        "norte": largura * (pe + p["espessura_laje_m"]) + area_empena,
        "sul": largura * (pe + p["espessura_laje_m"]) + area_empena,
        "leste": profundidade * (pe + p["espessura_laje_m"]),
        "oeste": profundidade * (pe + p["espessura_laje_m"])
    }
    janelas_por_zona = area_janelas_total / 2.0
    volume_zona = largura * profundidade * pe
    base["modelo_zonas"] = "duas_zonas_acopladas_D73_D74"
    base["corte_pavimentos_z_m"] = termica["sobrado_duas_zonas"][
        "corte_pavimentos_z_m"]
    base["zonas"] = [
        {
            "nome": "terreo",
            "volume_ar_m3": round(volume_zona, 8),
            "condicoes_zona": termica["zona"],
            "componentes": componentes_externos(
                paredes_terreo, janelas_por_zona, cobertura,
                area_cobertura_total, area_inclinada, area_piso_solo,
                elementos, por_orientacao, condicoes["temperaturas"],
                incluir_cobertura=False, incluir_piso=True)
        },
        {
            "nome": "superior",
            "volume_ar_m3": round(volume_zona, 8),
            "condicoes_zona": termica["zona"],
            "componentes": componentes_externos(
                paredes_superior, janelas_por_zona, cobertura,
                area_cobertura_total, area_inclinada, area_piso_solo,
                elementos, por_orientacao, condicoes["temperaturas"],
                incluir_cobertura=True, incluir_piso=False)
        }
    ]
    laje = termica["sobrado_duas_zonas"]["laje_intermediaria"]
    base["acoplamentos_interzonais"] = [{
        "nome": "laje_intermediaria",
        "zona_a": "terreo",
        "zona_b": "superior",
        "area_m2": round(largura * profundidade, 8),
        "resistencia_condutiva_m2K_W": round(resistencia(laje), 10),
        "capacidade_areal_J_m2K": round(capacidade_areal(laje), 6),
        "h_zona_a_W_m2K": laje["h_lado_inferior_W_m2K"],
        "h_zona_b_W_m2K": laje["h_lado_superior_W_m2K"],
        "emissividade_zona_a": laje["emissividade_lado_inferior"],
        "emissividade_zona_b": laje["emissividade_lado_superior"]
    }]
    base["troca_ar_interzonal_kg_s"] = termica["sobrado_duas_zonas"][
        "troca_ar_interzonal_kg_s"]
    base["controle_geometrico"]["paredes_por_zona_m2"] = {
        "terreo": round(sum(paredes_terreo.values()), 8),
        "superior": round(sum(paredes_superior.values()), 8)
    }
    base["controle_geometrico"]["janelas_por_zona_m2"] = round(
        janelas_por_zona, 8)
    return base


def calcula():
    geometria = le_json("geometria/parametros.json")
    termica = le_json("termica/parametros_zona.json")
    condicoes = le_json("termica/condicoes_teste_15h.json")
    artefato = le_json("familias/quarteirao/cenarios/E4/geometria.json")
    p = {k: v["valor"] for k, v in geometria["parametros"].items()}
    casas_info = {k: v for k, v in geometria["casas"].items() if isinstance(v, dict)}
    casas = []
    for nome in ("A", "B", "C", "D"):
        casas.append(gera_casa(nome, casas_info[nome], p, termica, condicoes,
                               artefato["superficies"]))
    return {
        "versao": 2,
        "metodologia": "D69, D73, D74, D75, D76 e D78",
        "estado": condicoes["estado"],
        "gerado_por": "termica/gera_caso_permanente.py",
        "fontes": {
            "geometria/parametros.json": md5("geometria/parametros.json"),
            "familias/quarteirao/cenarios/E4/geometria.json": md5("familias/quarteirao/cenarios/E4/geometria.json"),
            "termica/parametros_zona.json": md5("termica/parametros_zona.json"),
            "termica/condicoes_teste_15h.json": md5("termica/condicoes_teste_15h.json")
        },
        "instante": condicoes["instante"],
        "vento": condicoes["vento"],
        "modelo_solar": condicoes["modelo_solar"],
        "casas": casas
    }


def texto_json(dados):
    return json.dumps(dados, indent=2, sort_keys=True) + "\n"


def main():
    conferir = len(sys.argv) == 2 and sys.argv[1] == "--conferir"
    if len(sys.argv) > 2 or (len(sys.argv) == 2 and not conferir):
        raise SystemExit("uso: {} [--conferir]".format(sys.argv[0]))
    texto = texto_json(calcula())
    if conferir:
        if not os.path.isfile(ARQ_SAIDA):
            print("DEFASADO: arquivo ausente " + ARQ_SAIDA)
            return 1
        with open(ARQ_SAIDA) as f:
            atual = f.read()
        if atual != texto:
            print("DEFASADO: regenerar com python3 termica/gera_caso_permanente.py")
            return 1
        print("OK: caso permanente e fontes conferem")
        return 0
    with open(ARQ_SAIDA, "w") as f:
        f.write(texto)
    print("gerado " + ARQ_SAIDA)
    return 0


if __name__ == "__main__":
    sys.exit(main())
