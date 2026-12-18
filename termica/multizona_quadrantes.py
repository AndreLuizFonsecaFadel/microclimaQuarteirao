#!/usr/bin/env python3
"""Nucleo experimental de zonas com interfaces termicas conservativas."""
import math

import modelo_zona as modelo


def resolve(casa, estado_anterior=None, delta_t_s=None, tolerancia=1e-6,
            max_iter=60):
    zonas = casa["zonas"]
    ligacoes = casa["acoplamentos_interzonais"]
    if not zonas:
        raise ValueError("casa sem zonas")
    nomes = [z["nome"] for z in zonas]
    if len(set(nomes)) != len(nomes):
        raise ValueError("nomes de zona duplicados")
    estado = modelo.parametros_transiente(
        estado_anterior, delta_t_s, casa["nome"])
    anteriores = estado["zonas"] if estado is not None else {}
    if estado is not None and set(anteriores) != set(nomes):
        raise ValueError("estado anterior nao corresponde as zonas")
    if casa.get("troca_ar_interzonal_kg_s", 0.0) != 0:
        raise ValueError("troca de ar interzonal nao implementada")
    aberturas_ar = casa.get("aberturas_ar", [])
    aberturas_por_zona = dict((nome, []) for nome in nomes)
    nomes_aberturas = set()
    for abertura in aberturas_ar:
        nome = abertura["nome"]
        a, b = abertura["zona_a"], abertura["zona_b"]
        mdot = abertura["vazao_massa_kg_s"]
        if (not nome or nome in nomes_aberturas or a not in aberturas_por_zona or
                b not in aberturas_por_zona or a == b or not math.isfinite(mdot)):
            raise ValueError("abertura de ar invalida: " + nome)
        nomes_aberturas.add(nome)
        aberturas_por_zona[a].append((b, mdot))
        aberturas_por_zona[b].append((a, mdot))

    vizinhos = [[] for z in zonas]
    vistos = set()
    for lig in ligacoes:
        nome = lig["nome"]
        if nome in vistos:
            raise ValueError("nome de interface duplicado: " + nome)
        vistos.add(nome)
        a, b = lig["zona_a"], lig["zona_b"]
        if a not in nomes or b not in nomes or a == b:
            raise ValueError("interface liga zonas invalidas: " + nome)
        if (lig["area_m2"] <= 0 or
                lig["resistencia_condutiva_m2K_W"] <= 0):
            raise ValueError("interface com area ou resistencia invalida: " + nome)
        modelo.capacidade_areal(lig, nome)
        for zona in (a, b):
            iz = nomes.index(zona)
            vizinhos[iz].append((lig, modelo.componente_laje_interzonal(lig, zona)))

    x = []
    dados = []
    for iz, zona in enumerate(zonas):
        componentes = zona["componentes"]
        interfaces = vizinhos[iz]
        nomes_comp = [c["nome"] for c in componentes]
        if len(set(nomes_comp + [lig["nome"] for lig, _ in interfaces])) != (
                len(nomes_comp) + len(interfaces)):
            raise ValueError("nomes de superficies duplicados em " + zona["nome"])
        externos = [c for c in componentes if c["orientacao"] != "solo"]
        area_ext = sum(c["area_m2"] for c in externos)
        t_imposta = zona["condicoes_zona"].get("temperatura_ar_imposta_K")
        if t_imposta is not None and not (
                math.isfinite(t_imposta) and 180.0 < t_imposta < 500.0):
            raise ValueError("temperatura de ar imposta invalida em " + zona["nome"])
        if area_ext > 0:
            t_ext = sum(c["area_m2"] * c["temperatura_externa_K"]
                        for c in externos) / area_ext
        elif t_imposta is not None:
            t_ext = t_imposta
        elif componentes and zona["condicoes_zona"]["renovacoes_ar_h"] == 0:
            # zona enterrada sem renovacao: a T externa nao entra no balanco
            area_solo = sum(c["area_m2"] for c in componentes)
            t_ext = sum(c["area_m2"] * c["temperatura_externa_K"]
                        for c in componentes) / area_solo
        else:
            raise ValueError("zona sem superficie externa: " + zona["nome"])
        todas = componentes + [ci for _, ci in interfaces]
        area = sum(c["area_m2"] for c in todas)
        if area <= 0 or zona["volume_ar_m3"] <= 0:
            raise ValueError("area ou volume nao positivo em " + zona["nome"])
        cond = zona["condicoes_zona"]
        solar = modelo.prepara_solar_interno(todas, cond)
        mdot_fundo, t_fundo, entradas_aberturas = modelo.ventilacao_zona(
            zona, casa, t_ext)
        anterior = anteriores.get(zona["nome"])
        if anterior is not None:
            faces = anterior["superficies"]
            if any(c["nome"] not in faces for c in todas):
                raise ValueError("estado anterior incompleto em " + zona["nome"])
        else:
            faces = {}
        it = len(x)
        x.append(anterior["temperatura_ar_interno_K"] if anterior else t_ext)
        ext, interno, inter = [], [], []
        for c in componentes:
            modelo.capacidade_areal(c, c["nome"])
            ext.append(len(x))
            x.append(faces[c["nome"]]["temperatura_face_externa_K"]
                     if anterior else c["temperatura_externa_K"])
            interno.append(len(x))
            x.append(faces[c["nome"]]["temperatura_face_interna_K"]
                     if anterior else t_ext)
        for lig, ci in interfaces:
            inter.append(len(x))
            x.append(faces[lig["nome"]]["temperatura_face_interna_K"]
                     if anterior else t_ext)
        dados.append({"it": it, "ext": ext, "interno": interno, "inter": inter,
                      "componentes": componentes, "interfaces": interfaces,
                      "todas": todas, "area": area, "t_ext": t_ext,
                      "solar": solar, "anterior": anterior,
                      "t_imposta": t_imposta, "mdot_fundo": mdot_fundo,
                      "t_fundo": t_fundo,
                      "entradas_aberturas": entradas_aberturas})

    indices = {}
    for iz, dado in enumerate(dados):
        for j, (lig, ci) in enumerate(dado["interfaces"]):
            indices[(lig["nome"], nomes[iz])] = dado["inter"][j]

    def residuos(v):
        r = [0.0] * len(v)
        for iz, zona in enumerate(zonas):
            d = dados[iz]
            tar = v[d["it"]]
            temperaturas = ([v[i] for i in d["interno"]] +
                            [v[i] for i in d["inter"]])
            tmrt4 = modelo.temperatura_radiante_quarta(d["todas"], temperaturas)
            q_ar = 0.0
            ant = d["anterior"]
            for j, c in enumerate(d["componentes"]):
                tso, tsi = v[d["ext"][j]], v[d["interno"][j]]
                qcond = (tso - tsi) / c["resistencia_condutiva_m2K_W"]
                convext, solar, lw = modelo.fluxos_externos(c, tso)
                conv = c["h_interno_W_m2K"] * (tsi - tar)
                rad = c["emissividade_interna"] * modelo.SIGMA * (tsi ** 4 - tmrt4)
                rext = convext + solar + lw - qcond
                rint = qcond + d["solar"][2][j] - conv - rad
                if ant is not None:
                    anterior = ant["superficies"][c["nome"]]
                    cap = 0.5 * modelo.capacidade_areal(c, c["nome"]) / delta_t_s
                    rext -= cap * (tso - anterior["temperatura_face_externa_K"])
                    rint -= cap * (tsi - anterior["temperatura_face_interna_K"])
                r[d["ext"][j]] = rext
                r[d["interno"][j]] = rint
                q_ar += c["area_m2"] * conv
            for j, (lig, ci) in enumerate(d["interfaces"]):
                ii = d["inter"][j]
                outro = lig["zona_b"] if nomes[iz] == lig["zona_a"] else lig["zona_a"]
                face = v[ii]
                qcond = (v[indices[(lig["nome"], outro)]] - face) / (
                    lig["resistencia_condutiva_m2K_W"])
                conv = ci["h_interno_W_m2K"] * (face - tar)
                rad = ci["emissividade_interna"] * modelo.SIGMA * (face ** 4 - tmrt4)
                ri = qcond + d["solar"][2][len(d["componentes"]) + j] - conv - rad
                if ant is not None:
                    anterior = ant["superficies"][lig["nome"]]["temperatura_face_interna_K"]
                    ri -= (0.5 * modelo.capacidade_areal(lig, lig["nome"]) *
                           (face - anterior) / delta_t_s)
                r[ii] = ri
                q_ar += ci["area_m2"] * conv
            cond = zona["condicoes_zona"]
            if d["t_imposta"] is not None:
                r[d["it"]] = tar - d["t_imposta"]
                continue
            q_ar += (d["mdot_fundo"] * cond["cp_ar_J_kgK"] *
                     (d["t_fundo"] - tar))
            q_ar += sum(mdot * cond["cp_ar_J_kgK"] * (temperatura - tar)
                        for mdot, temperatura in d["entradas_aberturas"])
            for outro, mdot_abertura in aberturas_por_zona[zona["nome"]]:
                # A abertura transfere energia oposta nas duas zonas,
                # independentemente do sinal que codifica sua direcao A->B.
                q_ar += (abs(mdot_abertura) * cond["cp_ar_J_kgK"] *
                         (v[dados[nomes.index(outro)]["it"]] - tar))
            q_ar += cond["ganho_interno_convectivo_W"] + d["solar"][1]
            if ant is not None:
                cap = zona["volume_ar_m3"] * cond["rho_ar_kg_m3"] * cond["cp_ar_J_kgK"]
                q_ar -= cap * (tar - ant["temperatura_ar_interno_K"]) / delta_t_s
            r[d["it"]] = q_ar / d["area"]
        return r

    for it in range(max_iter):
        r = residuos(x)
        nr = modelo.norma(r)
        if nr < tolerancia:
            break
        jac = [[0.0] * len(x) for _ in x]
        for j in range(len(x)):
            xp = list(x)
            xp[j] += 1e-3
            rp = residuos(xp)
            for i in range(len(x)):
                jac[i][j] = (rp[i] - r[i]) / 1e-3
        dx = modelo.resolve_linear(jac, [-v for v in r])
        passo = 1.0
        while passo >= 1.0 / 1024.0:
            candidato = [x[i] + passo * dx[i] for i in range(len(x))]
            if (min(candidato) > 180.0 and max(candidato) < 500.0 and
                    modelo.norma(residuos(candidato)) < nr):
                x = candidato
                break
            passo *= 0.5
        else:
            raise ValueError("Newton nao reduziu o residuo em " + casa["nome"])
    else:
        raise ValueError("modelo multizona nao convergiu em " + casa["nome"])
    if not all(math.isfinite(v) for v in x):
        raise ValueError("temperatura nao finita")

    resultado = []
    for iz, zona in enumerate(zonas):
        d = dados[iz]
        tar = x[d["it"]]
        superficies = []
        for j, c in enumerate(d["componentes"]):
            superficies.append({"nome": c["nome"],
                                "temperatura_face_externa_K": x[d["ext"][j]],
                                "temperatura_face_interna_K": x[d["interno"][j]]})
        for j, (lig, ci) in enumerate(d["interfaces"]):
            superficies.append({"nome": lig["nome"],
                                "temperatura_face_interna_K": x[d["inter"][j]]})
        resultado.append({
            "nome": zona["nome"], "temperatura_ar_interno_K": tar,
            "temperatura_ar_interno_C": tar - 273.15,
            "vazao_infiltracao_kg_s": d["mdot_fundo"],
            "vazao_aberturas_entrando_kg_s": sum(
                mdot for mdot, temperatura in d["entradas_aberturas"]),
            "superficies": superficies})
    fluxos = []
    for lig in ligacoes:
        a = x[indices[(lig["nome"], lig["zona_a"])]]
        b = x[indices[(lig["nome"], lig["zona_b"])]]
        potencia = lig["area_m2"] * (a - b) / lig["resistencia_condutiva_m2K_W"]
        fluxos.append({"nome": lig["nome"], "zona_a": lig["zona_a"],
                       "zona_b": lig["zona_b"], "potencia_a_para_b_W": potencia})
    return {"nome": casa["nome"], "zonas": resultado,
            "acoplamentos_interzonais": fluxos,
            "residuo_maximo_final_W_m2": nr, "iteracoes_newton": it}
