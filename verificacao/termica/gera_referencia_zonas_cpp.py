#!/usr/bin/env python3
"""Gera a referencia do solver de zonas que o teste C++ compara com o Python.

Roda o oraculo (termica/multizona_quadrantes.py: resolve) sobre as casas reais
do contrato da rodada D93, em regime permanente e em cadeias transientes que
imitam o acoplamento (fluxos do CFD, estado de um passo alimentando o proximo),
mais variantes e casos de erro. Grava entradas e saidas em texto.

Formato (uma linha por registro, valores com %.17g, "-" = ausente):
  caso <id> <perm|trans> <dt|-> <tolerancia> <max_iter>
  casa <nome> <troca_ar_interzonal_kg_s>
  zona <nome> <volume> <renov_h> <rho> <cp> <ganho_W> <frac_ar> <distribuicao>
  arfixo <t_ar_imposta_K>                     (opcional; pertence a ultima zona)
  comp <nome> <tipo> <orientacao> <area> <t_ext> <resist> <h_int> <e_int>
       <irradiancia> <transmitancia> <cap> <f_conv> <f_solar> <absort>
       <h_ext> <f_lw> <t_ceu> <e_ext>          (pertence a ultima zona)
  lig <nome> <zona_a> <zona_b> <area> <resist> <cap> <h_a> <h_b> <e_a> <e_b>
  est <zona> <t_ar>                           (estado anterior; so em trans)
  esup <nome> <t_face_ext|-> <t_face_int|->   (pertence a ultima est)
  res erro | res ok <residuo_max> <iteracoes>
  rzona <nome> <t_ar>
  rsup <nome> <t_face_ext|-> <t_face_int>     (pertence a ultima rzona)
  rlig <nome> <zona_a> <zona_b> <potencia_a_para_b_W>
  fim
Uso: python3 gera_referencia_zonas_cpp.py [caso_quadrantes.json]
"""
import copy
import json
import os
import random
import sys
import types

RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), "../.."))
sys.path.insert(0, os.path.join(RAIZ, "termica"))
import modelo_zona
import multizona_quadrantes

SAIDA = os.path.join(RAIZ, "microclimaQuarteiraoCpp", "testes", "dados",
                     "referencia_zonas.txt")
CONTRATO = os.path.join(RAIZ, "workspace", "D93_quadrantes_24h_preparado",
                        "caso_quadrantes.json")
ERROS = (ValueError, KeyError, ZeroDivisionError)


def _resolve_contador():
    """Copia do oraculo que registra cada recuo da busca linear."""
    fonte = open(os.path.join(RAIZ, "termica", "multizona_quadrantes.py")).read()
    alvo = "            passo *= 0.5\n"
    assert fonte.count(alvo) == 1
    fonte = fonte.replace(alvo, alvo + "            RECUOS.append(passo)\n")
    mod = types.ModuleType("multizona_contador")
    mod.RECUOS = []
    exec(compile(fonte, "multizona_contador", "exec"), mod.__dict__)
    return mod


CONTADOR = _resolve_contador()
RECUOS_POR_CASO = {}


def recuos(casa, estado, dt):
    """Quantas vezes a busca linear dividiu o passo ao resolver o caso."""
    del CONTADOR.RECUOS[:]
    try:
        CONTADOR.resolve(copy.deepcopy(casa), estado_anterior=estado,
                         delta_t_s=dt)
    except ERROS:
        pass
    return len(CONTADOR.RECUOS)


def perturba(casa, semente):
    """Casa com parametros fisicos sorteados em +-2 ordens de grandeza."""
    r = random.Random(semente)
    c = copy.deepcopy(casa)

    def fator():
        return 10 ** r.uniform(-2, 2)

    for z in c["zonas"]:
        for k in z["componentes"]:
            k["resistencia_condutiva_m2K_W"] *= fator()
            k["h_interno_W_m2K"] *= fator()
            if r.random() < 0.5:
                k["capacidade_areal_J_m2K"] *= fator()
            k["temperatura_externa_K"] = r.uniform(200, 330)
            if "patch_cfd" in k:
                k["fluxo_conveccao_externo_para_superficie_W_m2"] = (
                    r.uniform(-1500, 1500))
                k["fluxo_solar_absorvido_externo_W_m2"] = r.uniform(0, 1500)
                k["temperatura_ceu_K"] = r.uniform(200, 300)
    for lig in c["acoplamentos_interzonais"]:
        lig["resistencia_condutiva_m2K_W"] *= fator()
    return c


def com_fluxo(casa, q):
    """Fluxo convectivo uniforme q (W/m2) nas superficies ligadas ao CFD."""
    c2 = copy.deepcopy(casa)
    for z in c2["zonas"]:
        for c in z["componentes"]:
            if "patch_cfd" in c:
                c["fluxo_conveccao_externo_para_superficie_W_m2"] = q
    return c2


def f(v):
    return "-" if v is None else "%.17g" % v


def linhas_casa(casa, com_cfd=False):
    out = ["casa %s %s" % (casa["nome"],
                           f(casa.get("troca_ar_interzonal_kg_s", 0.0)))]
    for z in casa["zonas"]:
        cz = z["condicoes_zona"]
        out.append("zona %s %s %s %s %s %s %s %s" % (
            z["nome"], f(z["volume_ar_m3"]), f(cz["renovacoes_ar_h"]),
            f(cz["rho_ar_kg_m3"]), f(cz["cp_ar_J_kgK"]),
            f(cz["ganho_interno_convectivo_W"]),
            f(cz["fracao_solar_transmitida_direta_ao_ar"]),
            cz["distribuicao_solar_interna"]))
        if "fatia" in z:
            out.append("fatia %d" % z["fatia"])
        if "temperatura_ar_imposta_K" in cz:
            out.append("arfixo %s" % f(cz["temperatura_ar_imposta_K"]))
        for c in z["componentes"]:
            out.append("comp %s %s %s %s" % (
                c["nome"], c["tipo"], c["orientacao"], " ".join(f(c.get(k)) for k in (
                    "area_m2", "temperatura_externa_K",
                    "resistencia_condutiva_m2K_W", "h_interno_W_m2K",
                    "emissividade_interna", "irradiancia_solar_W_m2",
                    "transmitancia_solar", "capacidade_areal_J_m2K",
                    "fluxo_conveccao_externo_para_superficie_W_m2",
                    "fluxo_solar_absorvido_externo_W_m2",
                    "absortancia_solar_externa", "h_externo_W_m2K",
                    "fluxo_lw_externo_W_m2", "temperatura_ceu_K",
                    "emissividade_externa"))))
            if c.get("fracao_evaporativa_solar", 0.0):
                out.append("latente %s" % f(c["fracao_evaporativa_solar"]))
            if com_cfd and "patch_cfd" in c:
                out.append("cfd %s" % c["patch_cfd"])
    for lig in casa["acoplamentos_interzonais"]:
        out.append("lig %s %s %s %s" % (
            lig["nome"], lig["zona_a"], lig["zona_b"], " ".join(f(lig.get(k)) for k in (
                "area_m2", "resistencia_condutiva_m2K_W",
                "capacidade_areal_J_m2K", "h_zona_a_W_m2K", "h_zona_b_W_m2K",
                "emissividade_zona_a", "emissividade_zona_b"))))
    for a in casa.get("aberturas_ar", []):
        out.append("abertura %s %s %s %s" % (
            a["nome"], a["zona_a"], a["zona_b"], f(a["vazao_massa_kg_s"])))
    return out


def linhas_estado(estado):
    out = []
    for nome, z in estado["zonas"].items():
        out.append("est %s %s" % (nome, f(z["temperatura_ar_interno_K"])))
        for sup, t in z["superficies"].items():
            out.append("esup %s %s %s" % (
                sup, f(t.get("temperatura_face_externa_K")),
                f(t.get("temperatura_face_interna_K"))))
    return out


def caso(out, ident, casa, estado=None, dt=None, tol=1e-6, max_iter=60,
         recuos_min=None):
    """Grava um caso e devolve o resultado do Python (None se deu erro).

    recuos_min: o caso existe para exercitar a busca linear; aborta o gerador
    se ela recuar menos que isso (caso que nao testa o que diz testar).
    """
    if recuos_min is not None:
        n = recuos(casa, estado, dt)
        if n < recuos_min:
            raise SystemExit("%s: %d recuos, esperado >= %d"
                             % (ident, n, recuos_min))
        RECUOS_POR_CASO[ident] = n
    out.append("caso %s %s %s %s %d" % (
        ident, "trans" if estado is not None else "perm", f(dt), f(tol),
        max_iter))
    out.extend(linhas_casa(casa))
    if estado is not None:
        out.extend(linhas_estado(estado))
    try:
        res = multizona_quadrantes.resolve(
            copy.deepcopy(casa), estado_anterior=estado, delta_t_s=dt,
            tolerancia=tol, max_iter=max_iter)
    except ERROS:
        out.append("res erro")
        out.append("fim")
        return None
    out.append("res ok %s %d" % (f(res["residuo_maximo_final_W_m2"]),
                                 res["iteracoes_newton"]))
    for z in res["zonas"]:
        out.append("rzona %s %s" % (z["nome"], f(z["temperatura_ar_interno_K"])))
        for s in z["superficies"]:
            out.append("rsup %s %s %s" % (
                s["nome"], f(s.get("temperatura_face_externa_K")),
                f(s["temperatura_face_interna_K"])))
    for x in res["acoplamentos_interzonais"]:
        out.append("rlig %s %s %s %s" % (
            x["nome"], x["zona_a"], x["zona_b"], f(x["potencia_a_para_b_W"])))
    out.append("fim")
    return res


def estado_de(res):
    return modelo_zona.extrai_estado_temico({"casas": [res]})["casas"][
        res["nome"]]


def acopla(casa, rng, t_ceu):
    """Imita external_coupled_quadrantes.processa: fluxos vindos do CFD."""
    c2 = copy.deepcopy(casa)
    for z in c2["zonas"]:
        for c in z["componentes"]:
            if "patch_cfd" not in c:
                continue
            solar = rng.uniform(0.0, 600.0)
            qdot = rng.uniform(-150.0, 150.0)
            alfa = c["absortancia_solar_externa"]
            irr = max(0.0, solar / alfa) if alfa > 0 else 0.0
            c["irradiancia_solar_W_m2"] = irr
            c["fluxo_solar_absorvido_externo_W_m2"] = alfa * irr
            c["fluxo_conveccao_externo_para_superficie_W_m2"] = -qdot
            c["temperatura_ceu_K"] = t_ceu
            c["temperatura_externa_K"] += rng.uniform(-8.0, 12.0)
    return c2


def main():
    contrato = json.load(open(sys.argv[1] if len(sys.argv) > 1 else CONTRATO))
    rng = random.Random(20261201)
    out = []
    n = 0

    def ident(rotulo):
        nonlocal n
        n += 1
        return "%03d_%s" % (n, rotulo)

    for base in contrato["casas"]:
        nome = base["nome"]
        res = caso(out, ident(nome + "_permanente_bruto"), base)
        estado = estado_de(res)
        for passo, dt in enumerate((0.05, 1.0, 30.0, 300.0)):
            entrada = acopla(base, rng, contrato["temperatura_ceu_K"] -
                             rng.uniform(0, 15))
            res = caso(out, ident("%s_trans_passo%d" % (nome, passo)),
                       entrada, estado, dt)
            estado = estado_de(res)
        entrada = acopla(base, rng, contrato["temperatura_ceu_K"])
        caso(out, ident(nome + "_permanente_acoplado"), entrada)

    # Variantes sobre a casa A (4 zonas), com fluxos do CFD: o contrato cru
    # ja esta em equilibrio (T uniforme) e nao exercita o Newton
    bruto = next(c for c in contrato["casas"] if c["nome"] == "A")
    a = acopla(bruto, rng, 280.0)
    res = caso(out, ident("A_base"), a)
    estado = estado_de(res)

    quente = copy.deepcopy(a)
    quente["zonas"][0]["condicoes_zona"]["ganho_interno_convectivo_W"] = 500.0
    caso(out, ident("A_ganho_interno_trans"), quente, estado, 300.0)

    sem_ar = copy.deepcopy(a)
    for z in sem_ar["zonas"]:
        z["condicoes_zona"]["renovacoes_ar_h"] = 0.0
    caso(out, ident("A_sem_renovacao_trans"), sem_ar, estado, 60.0)

    solar_ar = acopla(a, rng, 280.0)
    for z in solar_ar["zonas"]:
        z["condicoes_zona"]["fracao_solar_transmitida_direta_ao_ar"] = 0.3
        for c in z["componentes"]:
            if c["tipo"] == "janela":
                c["irradiancia_solar_W_m2"] = 500.0
    caso(out, ident("A_solar_direto_ao_ar_trans"), solar_ar, estado, 10.0)

    # Porta interna: a mesma troca sensivel deve ocorrer para os dois sinais
    # da convencao A->B. Isto protege a paridade Python/C++ da rede opt-in.
    for vazao in (0.12, -0.12):
        porta = copy.deepcopy(quente)
        porta["aberturas_ar"] = [{
            "nome": "porta_q0_q3", "zona_a": porta["zonas"][0]["nome"],
            "zona_b": porta["zonas"][3]["nome"],
            "vazao_massa_kg_s": vazao}]
        caso(out, ident("A_porta_%s" % ("ida" if vazao > 0 else "volta")),
             porta, estado, 300.0)

    invertida = copy.deepcopy(quente)
    for lig in invertida["acoplamentos_interzonais"]:
        lig["zona_a"], lig["zona_b"] = lig["zona_b"], lig["zona_a"]
        lig["h_zona_a_W_m2K"], lig["h_zona_b_W_m2K"] = (
            lig["h_zona_b_W_m2K"], lig["h_zona_a_W_m2K"])
        lig["emissividade_zona_a"], lig["emissividade_zona_b"] = (
            lig["emissividade_zona_b"], lig["emissividade_zona_a"])
    caso(out, ident("A_interfaces_invertidas_trans"), invertida, estado, 300.0)

    caso(out, ident("A_tolerancia_frouxa"), a, None, None, 1e-2)

    # Busca linear: fluxos fortes fazem o passo inteiro de Newton piorar o
    # residuo ou sair de 180-500 K, e o passo e dividido por 2. O gerador
    # confere que o recuo de fato ocorreu (recuos_min).
    for q, rec in ((500.0, 1), (2000.0, 3)):
        caso(out, ident("A_busca_linear_q%d" % q), com_fluxo(a, q),
             recuos_min=rec)
    for outra in contrato["casas"]:
        if outra["nome"] != "A":
            caso(out, ident("%s_busca_linear_q1800" % outra["nome"]),
                 com_fluxo(acopla(outra, rng, 280.0), 1800.0), recuos_min=1)
    caso(out, ident("A_busca_linear_trans"), com_fluxo(a, 4000.0), estado,
         300.0, recuos_min=1)
    # Parametros sorteados: as primeiras sementes cujo Newton converge depois
    # de >= 4 recuos (o fluxo uniforme acima so chega a 1/4 do passo)
    base_pert = acopla(bruto, random.Random(7), 280.0)
    achadas = 0
    for semente in range(1000, 1400):
        c = perturba(base_pert, semente)
        try:
            multizona_quadrantes.resolve(copy.deepcopy(c))
        except ERROS:
            continue
        if recuos(c, None, None) >= 4:
            caso(out, ident("A_busca_linear_param%d" % semente), c,
                 recuos_min=4)
            achadas += 1
            if achadas == 3:
                break
    if achadas < 3:
        raise SystemExit("so %d casos de recuo profundo" % achadas)
    # Esgotamento: 1/1024 sem reduzir o residuo e erro nos dois lados
    caso(out, ident("erro_busca_linear_esgotada_q2800"), com_fluxo(a, 2800.0),
         recuos_min=10)
    caso(out, ident("erro_busca_linear_esgotada_q-800"), com_fluxo(a, -800.0),
         recuos_min=10)
    caso(out, ident("erro_busca_linear_esgotada_trans"), com_fluxo(a, 5000.0),
         estado, 300.0, recuos_min=10)

    # Casos de erro: o Python recusa, o C++ tem de recusar tambem
    e = copy.deepcopy(a)
    e["troca_ar_interzonal_kg_s"] = 0.5
    caso(out, ident("erro_troca_ar"), e)

    e = copy.deepcopy(a)
    e["aberturas_ar"] = [{"nome": "porta", "zona_a": e["zonas"][0]["nome"],
                            "zona_b": "nao_existe", "vazao_massa_kg_s": 0.1}]
    caso(out, ident("erro_abertura_zona_invalida"), e)

    e = copy.deepcopy(a)
    e["zonas"][1]["nome"] = e["zonas"][0]["nome"]
    caso(out, ident("erro_zona_duplicada"), e)

    e = copy.deepcopy(a)
    e["acoplamentos_interzonais"][0]["zona_b"] = "nao_existe"
    caso(out, ident("erro_interface_zona_invalida"), e)

    e = copy.deepcopy(a)
    e["acoplamentos_interzonais"][0]["zona_b"] = (
        e["acoplamentos_interzonais"][0]["zona_a"])
    caso(out, ident("erro_interface_mesma_zona"), e)

    e = copy.deepcopy(a)
    e["acoplamentos_interzonais"][0]["resistencia_condutiva_m2K_W"] = 0.0
    caso(out, ident("erro_interface_resistencia"), e)

    e = copy.deepcopy(a)
    del e["acoplamentos_interzonais"][0]["capacidade_areal_J_m2K"]
    caso(out, ident("erro_interface_sem_capacidade"), e)

    e = copy.deepcopy(a)
    for c in e["zonas"][0]["componentes"]:
        c["orientacao"] = "solo"
    caso(out, ident("erro_zona_sem_superficie_externa"), e)

    e = copy.deepcopy(a)
    e["zonas"][0]["condicoes_zona"]["distribuicao_solar_interna"] = "outra"
    caso(out, ident("erro_distribuicao_solar"), e)

    e = copy.deepcopy(a)
    e["zonas"][0]["volume_ar_m3"] = 0.0
    caso(out, ident("erro_volume_nulo"), e)

    e = copy.deepcopy(a)
    del e["zonas"][0]["componentes"][0]["capacidade_areal_J_m2K"]
    caso(out, ident("erro_componente_sem_capacidade"), e)

    e = copy.deepcopy(a)
    e["zonas"][0]["componentes"][1]["nome"] = (
        e["zonas"][0]["componentes"][0]["nome"])
    caso(out, ident("erro_superficie_duplicada"), e)

    e = copy.deepcopy(estado)
    del e["zonas"][a["zonas"][0]["nome"]]
    caso(out, ident("erro_estado_sem_zona"), a, e, 1.0)

    e = copy.deepcopy(estado)
    primeira = a["zonas"][0]["componentes"][0]["nome"]
    del e["zonas"][a["zonas"][0]["nome"]]["superficies"][primeira]
    caso(out, ident("erro_estado_sem_superficie"), a, e, 1.0)

    caso(out, ident("erro_dt_nulo"), a, estado, 0.0)
    caso(out, ident("erro_max_iter_curto"), a, None, None, 1e-6, 1)

    os.makedirs(os.path.dirname(SAIDA), exist_ok=True)
    with open(SAIDA, "w") as arq:
        arq.write("\n".join(out) + "\n")
    erros = sum(1 for linha in out if linha == "res erro")
    print("recuos da busca linear por caso: %s"
          % ", ".join("%s=%d" % (k.split("_", 1)[0], v)
                      for k, v in sorted(RECUOS_POR_CASO.items())))
    print("%d casos (%d de erro), %d linhas em %s" % (n, erros, len(out), SAIDA))


if __name__ == "__main__":
    main()
