#!/usr/bin/env python3
"""Atualiza ganhos solares de janelas virtuais para um tempo de simulacao."""
import math
import datetime


ORIENTACOES = {
    "norte": (0.0, 1.0, 0.0),
    "sul": (0.0, -1.0, 0.0),
    "leste": (1.0, 0.0, 0.0),
    "oeste": (-1.0, 0.0, 0.0)
}


def _posicao_solar(instante, tempo_s):
    ano, mes, dia_mes = [int(x) for x in instante["data"].split("-")]
    dia = datetime.date(ano, mes, dia_mes).timetuple().tm_yday
    declinacao_dia = dia + tempo_s / 86400.0
    m = 6.24004 + 0.0172 * declinacao_dia
    equacao_tempo = -7.659 * math.sin(m) + 9.863 * math.sin(2 * m + 3.5932)
    hora = instante["hora_local"].split(":")
    hora_local = (int(hora[0]) + int(hora[1]) / 60.0 +
                  (int(hora[2]) + tempo_s) / 3600.0) % 24.0
    meridiano_local = 15.0 * instante["fuso_utc_h"]
    hora_solar = (hora_local + equacao_tempo / 60.0 +
                  (instante["longitude_graus"] - meridiano_local) / 15.0)
    declinacao = math.radians(
        23.45 * math.sin(math.radians(360.0 * (284.0 + declinacao_dia) / 365.0)))
    angulo_horario = math.radians(15.0 * (hora_solar - 12.0))
    latitude = math.radians(instante["latitude_graus"])
    seno_altitude = (math.cos(latitude) * math.cos(declinacao) *
                     math.cos(angulo_horario) +
                     math.sin(latitude) * math.sin(declinacao))
    altitude = max(math.asin(max(-1.0, min(1.0, seno_altitude))), 1e-3)
    denominador = math.cos(altitude) * math.cos(latitude)
    argumento = ((math.sin(altitude) * math.sin(latitude) -
                  math.sin(declinacao)) / denominador)
    azimute = math.acos(max(-1.0, min(1.0, argumento)))
    if angulo_horario < 0.0:
        azimute += 2.0 * (math.pi - azimute)
    direcao = (
        math.cos(altitude) * math.sin(azimute),
        math.cos(altitude) * math.cos(azimute),
        -math.sin(altitude))
    return altitude, direcao


def irradiancia_superficie(instante, modelo, orientacao, tempo_s):
    altitude, direcao = _posicao_solar(instante, tempo_s)
    direto_normal = modelo["A_W_m2"] / math.exp(
        modelo["B"] / math.sin(altitude))
    normal = ORIENTACOES[orientacao]
    cos_zenital = normal[2]
    cos_incidente = sum(direcao[i] * normal[i] for i in range(3))
    direto = direto_normal * max(0.0, -cos_incidente)
    if abs(cos_zenital) < 1e-12:
        if cos_incidente > -0.2:
            y = 0.55 + 0.437 * cos_incidente + 0.313 * cos_incidente ** 2
        else:
            y = 0.45
        difuso_celeste = modelo["C"] * y * direto_normal
    else:
        difuso_celeste = (modelo["C"] * direto_normal *
                          0.5 * (1.0 + cos_zenital))
    refletido = (direto_normal *
                 (modelo["C"] + math.sin(altitude)) *
                 modelo["refletancia_solo"] *
                 0.5 * (1.0 - cos_zenital))
    return max(0.0, direto + difuso_celeste + refletido)


def aplica(caso, tempo_s):
    if tempo_s < 0.0:
        raise ValueError("tempo_s nao pode ser negativo")
    if "modelo_solar" not in caso:
        raise ValueError("entrada transiente sem modelo_solar")
    modelo = caso["modelo_solar"]
    instante = caso["instante"]
    base = {
        ori: irradiancia_superficie(instante, modelo, ori, 0.0)
        for ori in ORIENTACOES
    }
    atual = {
        ori: irradiancia_superficie(instante, modelo, ori, tempo_s)
        for ori in ORIENTACOES
    }
    razoes = {}
    for ori in ORIENTACOES:
        if base[ori] <= 0.0:
            raise ValueError("irradiancia-base nula para janela " + ori)
        razoes[ori] = atual[ori] / base[ori]

    for casa in caso["casas"]:
        zonas = casa.get("zonas")
        componentes = (casa["componentes"] if zonas is None else
                       [c for zona in zonas for c in zona["componentes"]])
        for componente in componentes:
            if componente["tipo"] == "janela":
                orientacao = componente["orientacao"]
                irradiancia_base = componente.setdefault(
                    "_irradiancia_solar_base_W_m2",
                    componente["irradiancia_solar_W_m2"])
                componente["irradiancia_solar_W_m2"] = (
                    irradiancia_base * razoes[orientacao])
    caso["tempo_transiente_s"] = tempo_s
    return razoes
