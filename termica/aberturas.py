#!/usr/bin/env python3
"""Lei opt-in para fluxo de ar por abertura e rede de pressao.

Convencao: vazao positiva vai de ``a`` para ``b``. A lei e de orificio
incompressivel; ela e o nucleo que o futuro adaptador CFD devera alimentar com
a diferenca de pressao entre a zona bem misturada e a face externa. Nao altera
casos sem uma abertura declarada.
"""
from __future__ import division

import math


def vazao_massa_orificio(delta_p_Pa, area_m2, cd, rho_kg_m3):
    """Devolve kg/s; sinal de ``delta_p_Pa`` define a direcao a -> b."""
    if not all(math.isfinite(x) for x in
               (delta_p_Pa, area_m2, cd, rho_kg_m3)):
        raise ValueError("parametro de abertura nao finito")
    if area_m2 <= 0.0 or cd <= 0.0 or cd > 1.0 or rho_kg_m3 <= 0.0:
        raise ValueError("area, Cd ou densidade invalidos")
    if delta_p_Pa == 0.0:
        return 0.0
    sinal = 1.0 if delta_p_Pa > 0.0 else -1.0
    return sinal * cd * area_m2 * math.sqrt(2.0 * rho_kg_m3 * abs(delta_p_Pa))


def potencias_sensiveis(mdot_kg_s, cp_J_kgK, temperatura_a_K,
                         temperatura_b_K):
    """Potencia convectiva conservativa aplicada a a e b, em W.

    Para fluxo a -> b, o ar de a chega em b a ``temperatura_a_K``. A
    aproximacao de volumes bem misturados usa potencias opostas, portanto a
    soma e exatamente zero. O fechamento de massa/pressao fica fora desta lei.
    """
    if not all(math.isfinite(x) for x in
               (mdot_kg_s, cp_J_kgK, temperatura_a_K, temperatura_b_K)):
        raise ValueError("estado de abertura nao finito")
    if cp_J_kgK <= 0.0:
        raise ValueError("cp invalido")
    if mdot_kg_s >= 0.0:
        q_b = mdot_kg_s * cp_J_kgK * (temperatura_a_K - temperatura_b_K)
    else:
        q_b = (-mdot_kg_s) * cp_J_kgK * (temperatura_a_K - temperatura_b_K)
    return -q_b, q_b


def _resolve_linear(a, b):
    """Eliminacao de Gauss pequena; evita dependencia numerica opcional."""
    n = len(b)
    matriz = [list(linha) + [b[i]] for i, linha in enumerate(a)]
    for coluna in range(n):
        pivo = max(range(coluna, n), key=lambda i: abs(matriz[i][coluna]))
        if abs(matriz[pivo][coluna]) < 1e-14:
            raise ValueError("jacobiana singular da rede de pressao")
        matriz[coluna], matriz[pivo] = matriz[pivo], matriz[coluna]
        fator = matriz[coluna][coluna]
        matriz[coluna] = [x / fator for x in matriz[coluna]]
        for i in range(n):
            if i != coluna:
                fator = matriz[i][coluna]
                matriz[i] = [matriz[i][j] - fator * matriz[coluna][j]
                             for j in range(n + 1)]
    return [matriz[i][-1] for i in range(n)]


def resolve_rede_pressao(zonas, aberturas, aberturas_internas=(),
                         tolerancia_kg_s=1e-9, max_iter=50):
    """Fecha a massa de uma rede de zonas bem misturadas.

    ``zonas`` e uma sequencia de nomes. Cada item de ``aberturas`` declara
    ``nome``, ``zona``, ``pressao_externa_Pa``, ``area_m2``, ``cd`` e
    ``rho_kg_m3``. A pressao de cada zona e a incognita; a vazao devolvida e
    positiva quando entra do exterior na zona. A pressao externa deve vir da
    face CFD no adaptador, nao de uma constante escondida neste nucleo.

    ``aberturas_internas`` contem ``nome``, ``zona_a``, ``zona_b``, ``area_m2``,
    ``cd`` e ``rho_kg_m3``. Sua vazao e positiva de A para B. Todas as arestas
    participam da mesma iteracao de Newton; portas e escadas nao exigem uma
    logica especial no solucionador.
    """
    nomes = list(zonas)
    if not nomes or len(set(nomes)) != len(nomes):
        raise ValueError("zonas invalidas na rede de pressao")
    por_zona = dict((nome, []) for nome in nomes)
    vistos = set()
    for abertura in aberturas:
        nome = abertura.get("nome")
        zona = abertura.get("zona")
        if (not nome or nome in vistos or zona not in por_zona):
            raise ValueError("abertura externa invalida")
        vistos.add(nome)
        for chave in ("pressao_externa_Pa", "area_m2", "cd", "rho_kg_m3"):
            if chave not in abertura or not math.isfinite(abertura[chave]):
                raise ValueError("abertura externa sem " + chave)
        # valida os parametros geometricos tambem no ponto de pressao nula
        vazao_massa_orificio(0.0, abertura["area_m2"], abertura["cd"],
                             abertura["rho_kg_m3"])
        por_zona[zona].append(abertura)
    internas = []
    for abertura in aberturas_internas:
        nome = abertura.get("nome")
        a, b = abertura.get("zona_a"), abertura.get("zona_b")
        if (not nome or nome in vistos or a not in por_zona or b not in por_zona
                or a == b):
            raise ValueError("abertura interna invalida")
        vistos.add(nome)
        for chave in ("area_m2", "cd", "rho_kg_m3"):
            if chave not in abertura or not math.isfinite(abertura[chave]):
                raise ValueError("abertura interna sem " + chave)
        vazao_massa_orificio(0.0, abertura["area_m2"], abertura["cd"],
                             abertura["rho_kg_m3"])
        internas.append(abertura)
    if not aberturas:
        raise ValueError("rede sem abertura externa")
    # Cada componente precisa de uma referencia externa; sem isso suas
    # pressoes podem ser transladadas juntas e o problema nao e determinado.
    alcan = set(a["zona"] for a in aberturas)
    mudou = True
    while mudou:
        mudou = False
        for abertura in internas:
            a, b = abertura["zona_a"], abertura["zona_b"]
            if a in alcan and b not in alcan:
                alcan.add(b)
                mudou = True
            elif b in alcan and a not in alcan:
                alcan.add(a)
                mudou = True
    if set(nomes) != alcan:
        raise ValueError("componente da rede sem abertura externa")

    def balancos(pressoes):
        resultado = [0.0] * len(nomes)
        for iz, (zona, p_zona) in enumerate(zip(nomes, pressoes)):
            for abertura in por_zona[zona]:
                resultado[iz] += vazao_massa_orificio(
                    abertura["pressao_externa_Pa"] - p_zona,
                    abertura["area_m2"], abertura["cd"],
                    abertura["rho_kg_m3"])
        for abertura in internas:
            ia = nomes.index(abertura["zona_a"])
            ib = nomes.index(abertura["zona_b"])
            fluxo = vazao_massa_orificio(
                pressoes[ia] - pressoes[ib], abertura["area_m2"],
                abertura["cd"], abertura["rho_kg_m3"])
            resultado[ia] -= fluxo
            resultado[ib] += fluxo
        return resultado

    # A media das pressões de face e um chute neutro e determinista.
    p_medio = sum(a["pressao_externa_Pa"] for a in aberturas) / float(len(aberturas))
    p = [sum(a["pressao_externa_Pa"] for a in por_zona[nome]) /
         float(len(por_zona[nome])) if por_zona[nome] else p_medio for nome in nomes]
    for _ in range(max_iter):
        r = balancos(p)
        if max(abs(x) for x in r) < tolerancia_kg_s:
            break
        jac = []
        for i in range(len(p)):
            linha = []
            for j in range(len(p)):
                h = 1e-3
                pp = list(p)
                pp[j] += h
                linha.append((balancos(pp)[i] - r[i]) / h)
            jac.append(linha)
        dp = _resolve_linear(jac, [-x for x in r])
        norma = max(abs(x) for x in r)
        passo = 1.0
        while passo >= 1.0 / 1024.0:
            candidato = [p[i] + passo * dp[i] for i in range(len(p))]
            if max(abs(x) for x in balancos(candidato)) < norma:
                p = candidato
                break
            passo *= 0.5
        else:
            raise ValueError("Newton da rede de pressao nao reduziu o residuo")
    else:
        raise ValueError("rede de pressao nao convergiu")

    saida = []
    for abertura in aberturas:
        iz = nomes.index(abertura["zona"])
        fluxo = vazao_massa_orificio(
            abertura["pressao_externa_Pa"] - p[iz], abertura["area_m2"],
            abertura["cd"], abertura["rho_kg_m3"])
        saida.append({"nome": abertura["nome"], "zona": abertura["zona"],
                      "vazao_entrando_kg_s": fluxo})
    saida_interna = []
    for abertura in internas:
        ia = nomes.index(abertura["zona_a"])
        ib = nomes.index(abertura["zona_b"])
        fluxo = vazao_massa_orificio(
            p[ia] - p[ib], abertura["area_m2"], abertura["cd"],
            abertura["rho_kg_m3"])
        saida_interna.append({"nome": abertura["nome"],
                              "zona_a": abertura["zona_a"],
                              "zona_b": abertura["zona_b"],
                              "vazao_a_para_b_kg_s": fluxo})
    return {"pressoes_zona_Pa": dict(zip(nomes, p)), "aberturas": saida,
            "aberturas_internas": saida_interna}
