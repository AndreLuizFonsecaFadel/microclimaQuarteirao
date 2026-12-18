#!/usr/bin/env python3
"""Resolve os balanços permanente e transiente de zonas térmicas (D69-D78).

Contrato por componente da envoltória:
  entrada externa: T, h convectivo, irradiância solar e fluxo infravermelho;
  incógnitas: temperaturas das faces externa e interna;
  saída: temperaturas e fluxos que permitem atualizar o contorno do CFD.

A radiação interna usa um nó de temperatura radiante média definido por
conservação exata: soma(A*epsilon*sigma*(Tsi^4 - Tmrt^4)) = 0.

Uso:
    python3 termica/modelo_zona.py
    python3 termica/modelo_zona.py --entrada ARQ --saida ARQ

Python 3.6, somente biblioteca padrão.
"""
import argparse
import copy
import hashlib
import json
import math
import os
import sys


RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
ENTRADA_PADRAO = os.path.join(RAIZ, "termica", "caso_permanente_15h.json")
SAIDA_PADRAO = os.path.join(RAIZ, "termica", "resultado_permanente_15h.json")
sys.path.insert(0, os.path.join(RAIZ, "termica"))
import forcantes_solares
SIGMA = 5.670374419e-8


def md5(caminho):
    h = hashlib.md5()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(65536), b""):
            h.update(bloco)
    return h.hexdigest()


def resolve_linear(a, b):
    """Eliminacao de Gauss com pivotamento parcial; matrizes pequenas."""
    n = len(b)
    m = [list(a[i]) + [b[i]] for i in range(n)]
    for k in range(n):
        piv = max(range(k, n), key=lambda i: abs(m[i][k]))
        if abs(m[piv][k]) < 1e-14:
            raise ValueError("jacobiana singular")
        if piv != k:
            m[k], m[piv] = m[piv], m[k]
        for i in range(k + 1, n):
            fator = m[i][k] / m[k][k]
            if fator == 0.0:
                continue
            for j in range(k, n + 1):
                m[i][j] -= fator * m[k][j]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        x[i] = (m[i][n] - sum(m[i][j] * x[j] for j in range(i + 1, n))) / m[i][i]
    return x


def norma(v):
    return max(abs(q) for q in v)


def temperatura_radiante_quarta(componentes, tsi):
    pesos = [c["area_m2"] * c["emissividade_interna"] for c in componentes]
    return sum(pesos[i] * tsi[i] ** 4 for i in range(len(tsi))) / sum(pesos)


def prepara_solar_interno(componentes, zona):
    transmitido = sum(c["area_m2"] * c["irradiancia_solar_W_m2"] *
                      c["transmitancia_solar"] for c in componentes)
    para_ar = transmitido * zona["fracao_solar_transmitida_direta_ao_ar"]
    para_superficies = transmitido - para_ar
    opacos = [i for i, c in enumerate(componentes) if c["tipo"] != "janela"]
    if zona["distribuicao_solar_interna"] != "proporcional_area_opaca":
        raise ValueError("distribuicao solar interna nao implementada")
    area = sum(componentes[i]["area_m2"] for i in opacos)
    depositado = [0.0] * len(componentes)
    for i in opacos:
        depositado[i] = para_superficies / area
    return transmitido, para_ar, depositado


def fluxos_externos(c, t_superficie):
    """Fluxos positivos do ambiente externo para a face da envoltoria.

    No modo acoplado, a conveccao e a radiacao solar absorvida chegam prontas
    das medias de patch do OpenFOAM. O modo sintetico D69 permanece como
    fallback para os testes analiticos e para o piso em contato com o solo.
    """
    if "fluxo_conveccao_externo_para_superficie_W_m2" in c:
        q_conv = c["fluxo_conveccao_externo_para_superficie_W_m2"]
    else:
        q_conv = c["h_externo_W_m2K"] * (c["temperatura_externa_K"] -
                                           t_superficie)
    if "fluxo_solar_absorvido_externo_W_m2" in c:
        q_solar = c["fluxo_solar_absorvido_externo_W_m2"]
    else:
        q_solar = (c["absortancia_solar_externa"] *
                   c["irradiancia_solar_W_m2"])
    # HIPOTESE opt-in: gramado irrigado converte uma fracao da radiacao solar
    # absorvida em fluxo latente. Nao e Penman--Monteith: nao usa umidade,
    # vento, agua disponivel nem fechamento completo de energia.
    q_solar -= c.get("fracao_evaporativa_solar", 0.0) * max(0.0, q_solar)
    q_lw = c.get("fluxo_lw_externo_W_m2", 0.0)
    if "temperatura_ceu_K" in c:
        q_lw += (c.get("emissividade_externa", 0.9) * SIGMA *
                 (c["temperatura_ceu_K"] ** 4 - t_superficie ** 4))
    return q_conv, q_solar, q_lw


def parametros_transiente(estado_anterior, delta_t_s, nome):
    if (estado_anterior is None) != (delta_t_s is None):
        raise ValueError("estado anterior e delta_t_s devem ser informados juntos")
    if delta_t_s is None:
        return None
    if delta_t_s <= 0.0:
        raise ValueError("delta_t_s deve ser positivo")
    if "zonas" in estado_anterior:
        if not estado_anterior["zonas"]:
            raise ValueError("estado anterior sem zonas em " + nome)
    elif ("temperatura_ar_interno_K" not in estado_anterior or
          "superficies" not in estado_anterior):
        raise ValueError("estado anterior incompleto em " + nome)
    return estado_anterior


def capacidade_areal(c, nome):
    valor = c.get("capacidade_areal_J_m2K")
    if valor is None or valor <= 0.0:
        raise ValueError("capacidade areal ausente ou nao positiva em " + nome)
    return valor


def ventilacao_zona(zona, casa, temperatura_fundo_K):
    """Devolve a renovacao de fundo e entradas por aberturas.

    A abertura fornece somente fluxos de entrada: o fluxo de saida leva a
    propria temperatura da zona e ja esta implicito pelo fechamento de massa.
    Por padrao ela substitui a renovacao de fundo (ACH), evitando dupla
    contagem. Um contrato pode declarar explicitamente uma renovacao residual.
    """
    cond = zona["condicoes_zona"] if "condicoes_zona" in zona else zona
    dados = cond.get("ventilacao_aberturas")
    ach = cond["renovacoes_ar_h"]
    entradas = []
    if dados is not None:
        if not isinstance(dados, dict):
            raise ValueError("ventilacao_aberturas deve ser objeto")
        if dados.get("substitui_renovacao_de_fundo", True):
            ach = dados.get("renovacoes_residuais_h", 0.0)
        for entrada in dados.get("entradas", []):
            mdot = entrada.get("vazao_kg_s")
            temp = entrada.get("temperatura_K")
            if (not isinstance(mdot, (int, float)) or
                    not isinstance(temp, (int, float)) or
                    not math.isfinite(mdot) or not math.isfinite(temp) or
                    mdot < 0.0 or temp <= 0.0):
                raise ValueError("entrada de ventilacao invalida")
            entradas.append((float(mdot), float(temp)))
    if (not isinstance(ach, (int, float)) or not math.isfinite(ach) or
            ach < 0.0):
        raise ValueError("renovacoes residuais invalidas")
    # Em uma casa multizona, a renovacao de fundo e proporcional ao volume do
    # no, nao ao volume agregado da casa. O caso de zona unica nao possui este
    # campo e conserva o volume da casa.
    volume = (zona["volume_ar_m3"] if "volume_ar_m3" in zona
              else casa["volume_ar_m3"])
    mdot_fundo = ach * volume * cond["rho_ar_kg_m3"] / 3600.0
    return mdot_fundo, temperatura_fundo_K, entradas


def resolve_casa_zona_unica(casa, tolerancia=1e-7, max_iter=60,
                            estado_anterior=None, delta_t_s=None):
    comp = casa["componentes"]
    zona = casa["condicoes_zona"]
    n = len(comp)
    estado = parametros_transiente(estado_anterior, delta_t_s, casa["nome"])
    area_total = sum(c["area_m2"] for c in comp)
    t_ext_ar = (sum(c["area_m2"] * c["temperatura_externa_K"] for c in comp
                    if c["orientacao"] != "solo") /
                sum(c["area_m2"] for c in comp if c["orientacao"] != "solo"))
    mdot, t_fundo, entradas_aberturas = ventilacao_zona(zona, casa, t_ext_ar)
    solar_transmitido, solar_ar, solar_depositado = prepara_solar_interno(comp, zona)

    # x = [T_ar, T_so(0..n-1), T_si(0..n-1)]
    if estado is None:
        x = [t_ext_ar]
        x += [c["temperatura_externa_K"] +
              c.get("fluxo_solar_absorvido_externo_W_m2",
                    c["absortancia_solar_externa"] *
                    c["irradiancia_solar_W_m2"]) /
              max(c["h_externo_W_m2K"], 1e-9) for c in comp]
        x += [t_ext_ar] * n
        anterior_t_ar = None
        anterior_superficies = {}
    else:
        anterior_t_ar = estado["temperatura_ar_interno_K"]
        anterior_superficies = estado["superficies"]
        if any(c["nome"] not in anterior_superficies for c in comp):
            raise ValueError("estado anterior incompleto em " + casa["nome"])
        x = [anterior_t_ar]
        x += [anterior_superficies[c["nome"]]["temperatura_face_externa_K"]
              for c in comp]
        x += [anterior_superficies[c["nome"]]["temperatura_face_interna_K"]
              for c in comp]

    def residuos(v):
        t_ar = v[0]
        tso = v[1:1 + n]
        tsi = v[1 + n:1 + 2 * n]
        tmrt4 = temperatura_radiante_quarta(comp, tsi)
        r_ext = []
        r_int = []
        q_conv_zona = 0.0
        for i, c in enumerate(comp):
            q_cond = (tso[i] - tsi[i]) / c["resistencia_condutiva_m2K_W"]
            q_conv_ext, q_sol_abs, q_lw_ext = fluxos_externos(c, tso[i])
            q_conv = c["h_interno_W_m2K"] * (tsi[i] - t_ar)
            q_rad = c["emissividade_interna"] * SIGMA * (
                tsi[i] ** 4 - tmrt4)
            residuo_ext = q_conv_ext + q_sol_abs + q_lw_ext - q_cond
            residuo_int = q_cond + solar_depositado[i] - q_conv - q_rad
            if estado is not None:
                c_areal = capacidade_areal(c, c["nome"])
                anterior = anterior_superficies[c["nome"]]
                residuo_ext -= (0.5 * c_areal *
                                (tso[i] - anterior[
                                    "temperatura_face_externa_K"]) /
                                delta_t_s)
                residuo_int -= (0.5 * c_areal *
                                (tsi[i] - anterior[
                                    "temperatura_face_interna_K"]) /
                                delta_t_s)
            r_ext.append(residuo_ext)
            r_int.append(residuo_int)
            q_conv_zona += c["area_m2"] * q_conv
        q_vent = mdot * zona["cp_ar_J_kgK"] * (t_fundo - t_ar)
        q_aberturas = sum(m * zona["cp_ar_J_kgK"] * (t - t_ar)
                          for m, t in entradas_aberturas)
        r_zona_W = (q_conv_zona + q_vent + q_aberturas + zona["ganho_interno_convectivo_W"] +
                    solar_ar)
        if estado is not None:
            capacidade_ar = (casa["volume_ar_m3"] *
                             zona["rho_ar_kg_m3"] * zona["cp_ar_J_kgK"])
            r_zona_W -= capacidade_ar * (t_ar - anterior_t_ar) / delta_t_s
        return [r_zona_W / area_total] + r_ext + r_int

    convergiu = False
    historico = []
    for it in range(max_iter):
        r = residuos(x)
        nr = norma(r)
        historico.append(nr)
        if nr < tolerancia:
            convergiu = True
            break
        h = 1e-3
        jac = []
        for i in range(len(r)):
            jac.append([0.0] * len(x))
        for j in range(len(x)):
            xp = list(x)
            xp[j] += h
            rp = residuos(xp)
            for i in range(len(r)):
                jac[i][j] = (rp[i] - r[i]) / h
        dx = resolve_linear(jac, [-q for q in r])
        passo = 1.0
        aceito = False
        while passo >= 1.0 / 1024.0:
            candidato = [x[i] + passo * dx[i] for i in range(len(x))]
            if min(candidato) > 180.0 and max(candidato) < 500.0:
                if norma(residuos(candidato)) < nr:
                    x = candidato
                    aceito = True
                    break
            passo *= 0.5
        if not aceito:
            raise ValueError("Newton nao reduziu o residuo na casa {}: {}".format(
                casa["nome"], nr))
    if not convergiu:
        raise ValueError("modelo nao convergiu na casa {}: residuo {}".format(
            casa["nome"], historico[-1]))

    t_ar = x[0]
    tso = x[1:1 + n]
    tsi = x[1 + n:1 + 2 * n]
    tmrt4 = temperatura_radiante_quarta(comp, tsi)
    tmrt = tmrt4 ** 0.25
    superf = []
    q_conv_total = 0.0
    q_rad_total = 0.0
    for i, c in enumerate(comp):
        q_cond = (tso[i] - tsi[i]) / c["resistencia_condutiva_m2K_W"]
        q_conv_ext, q_sol_abs, q_lw_ext = fluxos_externos(c, tso[i])
        q_conv = c["h_interno_W_m2K"] * (tsi[i] - t_ar)
        q_rad = c["emissividade_interna"] * SIGMA * (tsi[i] ** 4 - tmrt4)
        q_conv_total += c["area_m2"] * q_conv
        q_rad_total += c["area_m2"] * q_rad
        superf.append({
            "nome": c["nome"],
            "tipo": c["tipo"],
            "orientacao": c["orientacao"],
            "area_m2": c["area_m2"],
            "temperatura_face_externa_K": tso[i] if estado is not None else round(tso[i], 6),
            "temperatura_face_externa_C": round(tso[i] - 273.15, 6),
            "temperatura_face_interna_K": tsi[i] if estado is not None else round(tsi[i], 6),
            "temperatura_face_interna_C": round(tsi[i] - 273.15, 6),
            "fluxo_conducao_para_interior_W_m2": round(q_cond, 8),
            "fluxo_conveccao_externo_para_superficie_W_m2": round(q_conv_ext, 8),
            "fluxo_solar_absorvido_externo_W_m2": round(q_sol_abs, 8),
            "fluxo_lw_externo_para_superficie_W_m2": round(q_lw_ext, 8),
            "fluxo_conveccao_para_ar_interno_W_m2": round(q_conv, 8),
            "fluxo_lw_para_no_radiante_W_m2": round(q_rad, 8),
            "fluxo_solar_transmitido_W": round(c["area_m2"] *
                                                c["irradiancia_solar_W_m2"] *
                                                c["transmitancia_solar"], 8),
            "fluxo_solar_depositado_interno_W_m2": round(solar_depositado[i], 8)
        })
    q_vent = mdot * zona["cp_ar_J_kgK"] * (t_fundo - t_ar)
    q_aberturas = sum(m * zona["cp_ar_J_kgK"] * (t - t_ar)
                      for m, t in entradas_aberturas)
    balanco_zona = (q_conv_total + q_vent + q_aberturas + zona["ganho_interno_convectivo_W"] +
                    solar_ar)
    armazenamento_ar = 0.0
    armazenamento_superficies = 0.0
    if estado is not None:
        capacidade_ar = (casa["volume_ar_m3"] *
                         zona["rho_ar_kg_m3"] * zona["cp_ar_J_kgK"])
        armazenamento_ar = (capacidade_ar *
                            (t_ar - anterior_t_ar) / delta_t_s)
        for i, c in enumerate(comp):
            c_areal = capacidade_areal(c, c["nome"])
            anterior = anterior_superficies[c["nome"]]
            armazenamento_superficies += (
                c["area_m2"] * 0.5 * c_areal / delta_t_s *
                ((tso[i] - anterior["temperatura_face_externa_K"]) +
                 (tsi[i] - anterior["temperatura_face_interna_K"])))
    return {
        "nome": casa["nome"],
        "convergiu": convergiu,
        "iteracoes_newton": len(historico) - 1,
        "residuo_maximo_final_W_m2": historico[-1],
        "temperatura_ar_interno_K": t_ar if estado is not None else round(t_ar, 6),
        "temperatura_ar_interno_C": round(t_ar - 273.15, 6),
        "temperatura_radiante_media_K": round(tmrt, 6),
        "temperatura_radiante_media_C": round(tmrt - 273.15, 6),
        "vazao_infiltracao_kg_s": round(mdot, 10),
        "vazao_aberturas_entrando_kg_s": round(sum(m for m, t in entradas_aberturas), 10),
        "solar_transmitido_janelas_W": round(solar_transmitido, 8),
        "balanco": {
            "conveccao_superficies_para_ar_W": round(q_conv_total, 8),
            "infiltracao_para_ar_W": round(q_vent, 8),
            "aberturas_para_ar_W": round(q_aberturas, 8),
            "ganhos_internos_convectivos_W": zona["ganho_interno_convectivo_W"],
            "solar_direto_para_ar_W": round(solar_ar, 8),
            "armazenamento_ar_W": round(armazenamento_ar, 8),
            "residuo_zona_W": round(balanco_zona - armazenamento_ar, 10),
            "residuo_radiacao_interna_W": round(q_rad_total, 10)
        },
        "armazenamento_envoltoria_W": round(armazenamento_superficies, 8),
        "superficies": superf
    }


def componente_laje_interzonal(ligacao, zona):
    sufixo = "a" if zona == ligacao["zona_a"] else "b"
    return {
        "nome": ligacao["nome"],
        "tipo": "laje_intermediaria",
        "orientacao": "interzonal",
        "area_m2": ligacao["area_m2"],
        "h_interno_W_m2K": ligacao["h_zona_{}_W_m2K".format(sufixo)],
        "emissividade_interna": ligacao[
            "emissividade_zona_{}".format(sufixo)],
        "irradiancia_solar_W_m2": 0.0,
        "transmitancia_solar": 0.0
    }


def resolve_casa_multizona(casa, tolerancia=1e-7, max_iter=60,
                           estado_anterior=None, delta_t_s=None):
    """Resolve duas zonas ligadas por uma laje conservativa (D73-D74)."""
    zonas = casa["zonas"]
    ligacoes = casa["acoplamentos_interzonais"]
    if len(zonas) != 2 or len(ligacoes) != 1:
        raise ValueError("modelo atual requer duas zonas e uma ligacao na casa " +
                         casa["nome"])
    estado = parametros_transiente(estado_anterior, delta_t_s, casa["nome"])
    lig = ligacoes[0]
    nomes_zonas = [z["nome"] for z in zonas]
    if set(nomes_zonas) != set((lig["zona_a"], lig["zona_b"])):
        raise ValueError("zonas da laje nao conferem na casa " + casa["nome"])
    ia = nomes_zonas.index(lig["zona_a"])
    ib = nomes_zonas.index(lig["zona_b"])
    if (ia, ib) != (0, 1):
        raise ValueError("zonas devem estar ordenadas como zona_a, zona_b")

    comps = [z["componentes"] for z in zonas]
    interfaces = [componente_laje_interzonal(lig, z["nome"]) for z in zonas]
    completos = [comps[i] + [interfaces[i]] for i in range(2)]
    ns = [len(c) for c in comps]
    areas_internas = [sum(c["area_m2"] for c in completos[i]) for i in range(2)]
    t_ext = []
    mdot = []
    solar = []
    estado_zonas = {}
    if estado is not None:
        estado_zonas = estado.get("zonas", {})
        if any(z["nome"] not in estado_zonas for z in zonas):
            raise ValueError("estado anterior sem as duas zonas em " +
                             casa["nome"])
    for i, zona in enumerate(zonas):
        externos_ar = [c for c in comps[i] if c["orientacao"] != "solo"]
        t_ext.append(sum(c["area_m2"] * c["temperatura_externa_K"]
                         for c in externos_ar) /
                     sum(c["area_m2"] for c in externos_ar))
        cond = zona["condicoes_zona"]
        fundo, _, entradas = ventilacao_zona(zona, casa, t_ext[-1])
        mdot.append(fundo)
        zona["_entradas_aberturas"] = entradas
        solar.append(prepara_solar_interno(completos[i], cond))

    # x = Tar(2), Tso/Tsi dos componentes externos de cada zona e uma
    # temperatura por lado da laje intermediaria.
    off_tso = [2, 2 + 2 * ns[0]]
    off_tsi = [off_tso[0] + ns[0], off_tso[1] + ns[1]]
    off_laje = 2 + 2 * ns[0] + 2 * ns[1]
    if estado is None:
        x = [t_ext[0], t_ext[1]]
    else:
        x = [estado_zonas[z["nome"]]["temperatura_ar_interno_K"]
             for z in zonas]
    for iz in range(2):
        if estado is None:
            x += [c["temperatura_externa_K"] +
                  c.get("fluxo_solar_absorvido_externo_W_m2",
                        c["absortancia_solar_externa"] *
                        c["irradiancia_solar_W_m2"]) /
                  max(c["h_externo_W_m2K"], 1e-9) for c in comps[iz]]
            x += [t_ext[iz]] * ns[iz]
        else:
            prev_surf = estado_zonas[zonas[iz]["nome"]]["superficies"]
            if any(c["nome"] not in prev_surf for c in comps[iz]):
                raise ValueError("estado anterior incompleto em " +
                                 zonas[iz]["nome"])
            x += [prev_surf[c["nome"]]["temperatura_face_externa_K"]
                  for c in comps[iz]]
            x += [prev_surf[c["nome"]]["temperatura_face_interna_K"]
                  for c in comps[iz]]
    if estado is None:
        x += [t_ext[0], t_ext[1]]
    else:
        x += [estado_zonas[z["nome"]]["superficies"][lig["nome"]][
            "temperatura_face_interna_K"] for z in zonas]

    def separa(v, iz):
        return (v[off_tso[iz]:off_tso[iz] + ns[iz]],
                v[off_tsi[iz]:off_tsi[iz] + ns[iz]])

    def residuos(v):
        tares = v[0:2]
        faces_laje = v[off_laje:off_laje + 2]
        q_laje_a_b = ((faces_laje[0] - faces_laje[1]) /
                      lig["resistencia_condutiva_m2K_W"])
        r_zonas = []
        r_superficies = []
        for iz in range(2):
            zona = zonas[iz]
            tso, tsi = separa(v, iz)
            todas_tsi = tsi + [faces_laje[iz]]
            tmrt4 = temperatura_radiante_quarta(completos[iz], todas_tsi)
            r_ext = []
            r_int = []
            q_conv_zona = 0.0
            depositado = solar[iz][2]
            anteriores = (estado_zonas[zonas[iz]["nome"]]["superficies"]
                          if estado is not None else {})
            for j, c in enumerate(comps[iz]):
                q_cond = (tso[j] - tsi[j]) / c["resistencia_condutiva_m2K_W"]
                q_conv_ext, q_sol_abs, q_lw_ext = fluxos_externos(c, tso[j])
                q_conv = c["h_interno_W_m2K"] * (tsi[j] - tares[iz])
                q_rad = (c["emissividade_interna"] * SIGMA *
                         (tsi[j] ** 4 - tmrt4))
                residuo_ext = q_conv_ext + q_sol_abs + q_lw_ext - q_cond
                residuo_int = q_cond + depositado[j] - q_conv - q_rad
                if estado is not None:
                    c_areal = capacidade_areal(c, c["nome"])
                    anterior = anteriores[c["nome"]]
                    residuo_ext -= (0.5 * c_areal *
                                    (tso[j] - anterior[
                                        "temperatura_face_externa_K"]) /
                                    delta_t_s)
                    residuo_int -= (0.5 * c_areal *
                                    (tsi[j] - anterior[
                                        "temperatura_face_interna_K"]) /
                                    delta_t_s)
                r_ext.append(residuo_ext)
                r_int.append(residuo_int)
                q_conv_zona += c["area_m2"] * q_conv

            ci = interfaces[iz]
            q_conv_i = ci["h_interno_W_m2K"] * (faces_laje[iz] - tares[iz])
            q_rad_i = (ci["emissividade_interna"] * SIGMA *
                       (faces_laje[iz] ** 4 - tmrt4))
            q_da_laje = -q_laje_a_b if iz == ia else q_laje_a_b
            r_interface = q_da_laje + depositado[-1] - q_conv_i - q_rad_i
            q_conv_zona += ci["area_m2"] * q_conv_i

            cond = zonas[iz]["condicoes_zona"]
            q_vent = mdot[iz] * cond["cp_ar_J_kgK"] * (t_ext[iz] - tares[iz])
            q_aberturas = sum(m * cond["cp_ar_J_kgK"] * (t - tares[iz])
                              for m, t in zonas[iz].get(
                                  "_entradas_aberturas", []))
            mdot_inter = casa.get("troca_ar_interzonal_kg_s", 0.0)
            outro = 1 - iz
            q_inter_ar = (mdot_inter * cond["cp_ar_J_kgK"] *
                          (tares[outro] - tares[iz]))
            r_zona = (q_conv_zona + q_vent + q_aberturas + q_inter_ar +
                      cond["ganho_interno_convectivo_W"] + solar[iz][1])
            if estado is not None:
                anterior_laje = anteriores[
                    lig["nome"]]["temperatura_face_interna_K"]
                cap_laje = capacidade_areal(lig, lig["nome"])
                r_interface -= (0.5 * cap_laje *
                                (faces_laje[iz] - anterior_laje) /
                                delta_t_s)
            r_superficies += r_ext + r_int + [r_interface]
            if estado is not None:
                cond_zona = zona["condicoes_zona"]
                capacidade_ar = (zona["volume_ar_m3"] *
                                 cond_zona["rho_ar_kg_m3"] *
                                 cond_zona["cp_ar_J_kgK"])
                r_zona -= (capacidade_ar *
                           (tares[iz] - estado_zonas[zona["nome"]][
                               "temperatura_ar_interno_K"]) / delta_t_s)
            r_zonas.append(r_zona / areas_internas[iz])
        return r_zonas + r_superficies

    convergiu = False
    historico = []
    for it in range(max_iter):
        r = residuos(x)
        nr = norma(r)
        historico.append(nr)
        if nr < tolerancia:
            convergiu = True
            break
        h = 1e-3
        jac = [[0.0] * len(x) for i in range(len(r))]
        for j in range(len(x)):
            xp = list(x)
            xp[j] += h
            rp = residuos(xp)
            for i in range(len(r)):
                jac[i][j] = (rp[i] - r[i]) / h
        dx = resolve_linear(jac, [-q for q in r])
        passo = 1.0
        aceito = False
        while passo >= 1.0 / 1024.0:
            candidato = [x[i] + passo * dx[i] for i in range(len(x))]
            if min(candidato) > 180.0 and max(candidato) < 500.0:
                if norma(residuos(candidato)) < nr:
                    x = candidato
                    aceito = True
                    break
            passo *= 0.5
        if not aceito:
            raise ValueError("Newton nao reduziu o residuo na casa " + casa["nome"])
    if not convergiu:
        raise ValueError("modelo multizona nao convergiu na casa {}: residuo {}".format(
            casa["nome"], historico[-1]))

    tares = x[0:2]
    faces_laje = x[off_laje:off_laje + 2]
    q_laje_a_b = ((faces_laje[0] - faces_laje[1]) /
                  lig["resistencia_condutiva_m2K_W"])
    saida_zonas = []
    for iz in range(2):
        zona = zonas[iz]
        tso, tsi = separa(x, iz)
        todas_tsi = tsi + [faces_laje[iz]]
        tmrt4 = temperatura_radiante_quarta(completos[iz], todas_tsi)
        tmrt = tmrt4 ** 0.25
        superf = []
        q_conv_total = 0.0
        q_rad_total = 0.0
        depositado = solar[iz][2]
        for j, c in enumerate(comps[iz]):
            q_cond = (tso[j] - tsi[j]) / c["resistencia_condutiva_m2K_W"]
            q_conv_ext, q_sol_abs, q_lw_ext = fluxos_externos(c, tso[j])
            q_conv = c["h_interno_W_m2K"] * (tsi[j] - tares[iz])
            q_rad = (c["emissividade_interna"] * SIGMA *
                     (tsi[j] ** 4 - tmrt4))
            q_conv_total += c["area_m2"] * q_conv
            q_rad_total += c["area_m2"] * q_rad
            superf.append({
                "nome": c["nome"], "tipo": c["tipo"],
                "orientacao": c["orientacao"], "area_m2": c["area_m2"],
                "temperatura_face_externa_K": tso[j] if estado is not None else round(tso[j], 6),
                "temperatura_face_externa_C": round(tso[j] - 273.15, 6),
                "temperatura_face_interna_K": tsi[j] if estado is not None else round(tsi[j], 6),
                "temperatura_face_interna_C": round(tsi[j] - 273.15, 6),
                "fluxo_conducao_para_interior_W_m2": round(q_cond, 8),
                "fluxo_conveccao_externo_para_superficie_W_m2": round(q_conv_ext, 8),
                "fluxo_solar_absorvido_externo_W_m2": round(q_sol_abs, 8),
                "fluxo_lw_externo_para_superficie_W_m2": round(q_lw_ext, 8),
                "fluxo_conveccao_para_ar_interno_W_m2": round(q_conv, 8),
                "fluxo_lw_para_no_radiante_W_m2": round(q_rad, 8),
                "fluxo_solar_transmitido_W": round(
                    c["area_m2"] * c["irradiancia_solar_W_m2"] *
                    c["transmitancia_solar"], 8),
                "fluxo_solar_depositado_interno_W_m2": round(depositado[j], 8)
            })

        ci = interfaces[iz]
        q_conv_i = ci["h_interno_W_m2K"] * (faces_laje[iz] - tares[iz])
        q_rad_i = (ci["emissividade_interna"] * SIGMA *
                   (faces_laje[iz] ** 4 - tmrt4))
        q_da_laje = -q_laje_a_b if iz == ia else q_laje_a_b
        q_conv_total += ci["area_m2"] * q_conv_i
        q_rad_total += ci["area_m2"] * q_rad_i
        superf.append({
            "nome": lig["nome"], "tipo": "laje_intermediaria",
            "orientacao": "interzonal", "area_m2": ci["area_m2"],
            "temperatura_face_interna_K": (faces_laje[iz] if estado is not None
                                            else round(faces_laje[iz], 6)),
            "temperatura_face_interna_C": round(faces_laje[iz] - 273.15, 6),
            "fluxo_conducao_da_laje_para_zona_W_m2": round(q_da_laje, 8),
            "fluxo_conveccao_para_ar_interno_W_m2": round(q_conv_i, 8),
            "fluxo_lw_para_no_radiante_W_m2": round(q_rad_i, 8),
            "fluxo_solar_depositado_interno_W_m2": round(depositado[-1], 8)
        })
        cond = zonas[iz]["condicoes_zona"]
        q_vent = mdot[iz] * cond["cp_ar_J_kgK"] * (t_ext[iz] - tares[iz])
        q_aberturas = sum(m * cond["cp_ar_J_kgK"] * (t - tares[iz])
                          for m, t in zonas[iz].get("_entradas_aberturas", []))
        mdot_inter = casa.get("troca_ar_interzonal_kg_s", 0.0)
        q_inter_ar = (mdot_inter * cond["cp_ar_J_kgK"] *
                      (tares[1 - iz] - tares[iz]))
        balanco = (q_conv_total + q_vent + q_aberturas + q_inter_ar +
                   cond["ganho_interno_convectivo_W"] + solar[iz][1])
        armazenamento_ar = 0.0
        armazenamento_superficies = 0.0
        if estado is not None:
            anterior_zona = estado_zonas[zona["nome"]]
            capacidade_ar = (zona["volume_ar_m3"] *
                             cond["rho_ar_kg_m3"] * cond["cp_ar_J_kgK"])
            armazenamento_ar = (
                capacidade_ar *
                (tares[iz] - anterior_zona["temperatura_ar_interno_K"]) /
                delta_t_s)
            anteriores = anterior_zona["superficies"]
            for j, c in enumerate(comps[iz]):
                c_areal = capacidade_areal(c, c["nome"])
                anterior = anteriores[c["nome"]]
                armazenamento_superficies += (
                    c["area_m2"] * 0.5 * c_areal / delta_t_s *
                    ((tso[j] - anterior["temperatura_face_externa_K"]) +
                     (tsi[j] - anterior["temperatura_face_interna_K"])))
            anterior_laje = anteriores[lig["nome"]][
                "temperatura_face_interna_K"]
            armazenamento_superficies += (
                lig["area_m2"] * 0.5 *
                capacidade_areal(lig, lig["nome"]) / delta_t_s *
                (faces_laje[iz] - anterior_laje))
        saida_zonas.append({
            "nome": zonas[iz]["nome"], "convergiu": convergiu,
            "temperatura_ar_interno_K": (tares[iz] if estado is not None
                                         else round(tares[iz], 6)),
            "temperatura_ar_interno_C": round(tares[iz] - 273.15, 6),
            "temperatura_radiante_media_K": round(tmrt, 6),
            "temperatura_radiante_media_C": round(tmrt - 273.15, 6),
            "vazao_infiltracao_kg_s": round(mdot[iz], 10),
            "vazao_aberturas_entrando_kg_s": round(sum(
                m for m, t in zona.get("_entradas_aberturas", [])), 10),
            "solar_transmitido_janelas_W": round(solar[iz][0], 8),
            "balanco": {
                "conveccao_superficies_para_ar_W": round(q_conv_total, 8),
                "infiltracao_para_ar_W": round(q_vent, 8),
                "aberturas_para_ar_W": round(q_aberturas, 8),
                "troca_ar_interzonal_para_ar_W": round(q_inter_ar, 8),
                "ganhos_internos_convectivos_W": cond["ganho_interno_convectivo_W"],
                "solar_direto_para_ar_W": round(solar[iz][1], 8),
                "armazenamento_ar_W": round(armazenamento_ar, 8),
                "residuo_zona_W": round(balanco - armazenamento_ar, 10),
                "residuo_radiacao_interna_W": round(q_rad_total, 10)
            },
            "armazenamento_envoltoria_W": round(
                armazenamento_superficies, 8),
            "superficies": superf
        })
    return {
        "nome": casa["nome"], "modelo_zonas": casa["modelo_zonas"],
        "convergiu": convergiu, "iteracoes_newton": len(historico) - 1,
        "residuo_maximo_final_W_m2": historico[-1],
        "troca_ar_interzonal_kg_s": casa.get("troca_ar_interzonal_kg_s", 0.0),
        "zonas": saida_zonas,
        "acoplamentos_interzonais": [{
            "nome": lig["nome"], "zona_a": lig["zona_a"],
            "zona_b": lig["zona_b"], "area_m2": lig["area_m2"],
            "fluxo_zona_a_para_zona_b_W_m2": round(q_laje_a_b, 8),
            "potencia_zona_a_para_zona_b_W": round(
                q_laje_a_b * lig["area_m2"], 8),
            "potencia_da_laje_para_zona_a_W": round(
                -q_laje_a_b * lig["area_m2"], 8),
            "potencia_da_laje_para_zona_b_W": round(
                q_laje_a_b * lig["area_m2"], 8),
            "residuo_conservacao_W": round(
                -q_laje_a_b * lig["area_m2"] +
                q_laje_a_b * lig["area_m2"], 12)
        }]
    }


def resolve_casa(casa, tolerancia=1e-7, max_iter=60,
                 estado_anterior=None, delta_t_s=None):
    if "zonas" in casa:
        return resolve_casa_multizona(
            casa, tolerancia, max_iter, estado_anterior, delta_t_s)
    return resolve_casa_zona_unica(
        casa, tolerancia, max_iter, estado_anterior, delta_t_s)


def calcula_dados(caso, identificacao_entrada="dados em memoria",
                  entrada_md5=None):
    return {
        "versao": 2,
        "metodologia": "D69, D73, D74, D75 e D76",
        "estado": "verificacao numerica com entrada sintetica; nao e resultado fisico",
        "gerado_por": "termica/modelo_zona.py",
        "entrada": identificacao_entrada,
        "entrada_md5": entrada_md5,
        "instante": caso["instante"],
        "vento": caso["vento"],
        "casas": [resolve_casa(casa) for casa in caso["casas"]]
    }


def extrai_estado_temico(resultado):
    estado = {"casas": {}}
    for casa in resultado["casas"]:
        destino = {}
        if "zonas" in casa:
            destino["zonas"] = {}
            for zona in casa["zonas"]:
                destino["zonas"][zona["nome"]] = {
                    "temperatura_ar_interno_K":
                        zona["temperatura_ar_interno_K"],
                    "superficies": {
                        s["nome"]: {
                            chave: s[chave]
                            for chave in (
                                "temperatura_face_externa_K",
                                "temperatura_face_interna_K")
                            if chave in s
                        }
                        for s in zona["superficies"]
                    }
                }
        else:
            destino = {
                "temperatura_ar_interno_K":
                    casa["temperatura_ar_interno_K"],
                "superficies": {
                    s["nome"]: {
                        chave: s[chave]
                        for chave in (
                            "temperatura_face_externa_K",
                            "temperatura_face_interna_K")
                        if chave in s
                    }
                    for s in casa["superficies"]
                }
            }
        estado["casas"][casa["nome"]] = destino
    return estado


def calcula_dados_transiente(caso, estado_anterior, delta_t_s, tempo_s=0.0):
    if delta_t_s <= 0.0:
        raise ValueError("delta_t_s deve ser positivo")
    caso = copy.deepcopy(caso)
    if caso.get("janelas_reais") and "acoplamento_externo" in caso:
        razoes_solares = None
    else:
        razoes_solares = forcantes_solares.aplica(caso, tempo_s)
    anteriores = estado_anterior.get("casas", {})
    if any(casa["nome"] not in anteriores for casa in caso["casas"]):
        raise ValueError("estado anterior nao contem todas as casas")
    saida = {
        "versao": 1,
        "metodologia": "D78; Euler implicito nas capacidades termicas",
        "estado": "piloto transiente de verificacao; parametros hipoteticos",
        "delta_t_s": delta_t_s,
        "tempo_transiente_s": tempo_s,
        "razoes_irradiancia_janelas": razoes_solares,
        "instante": caso["instante"],
        "vento": caso["vento"],
        "casas": [
            resolve_casa(
                casa, tolerancia=1e-6,
                estado_anterior=anteriores[casa["nome"]],
                delta_t_s=delta_t_s)
            for casa in caso["casas"]
        ]
    }
    return saida


def calcula(entrada):
    with open(entrada) as f:
        caso = json.load(f)
    return calcula_dados(caso, os.path.relpath(entrada, RAIZ), md5(entrada))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--entrada", default=ENTRADA_PADRAO)
    parser.add_argument("--saida", default=SAIDA_PADRAO)
    args = parser.parse_args()
    resultado = calcula(os.path.abspath(args.entrada))
    with open(args.saida, "w") as f:
        json.dump(resultado, f, indent=2, sort_keys=True)
        f.write("\n")
    for casa in resultado["casas"]:
        if "zonas" in casa:
            for zona in casa["zonas"]:
                print("casa {} {}: T_ar={:.3f} C, T_rad={:.3f} C, residuo={:.3e} W/m2".format(
                    casa["nome"], zona["nome"], zona["temperatura_ar_interno_C"],
                    zona["temperatura_radiante_media_C"],
                    casa["residuo_maximo_final_W_m2"]))
        else:
            print("casa {}: T_ar={:.3f} C, T_rad={:.3f} C, residuo={:.3e} W/m2".format(
                casa["nome"], casa["temperatura_ar_interno_C"],
                casa["temperatura_radiante_media_C"],
                casa["residuo_maximo_final_W_m2"]))
    print("gerado " + os.path.abspath(args.saida))
    return 0


if __name__ == "__main__":
    sys.exit(main())
