#!/usr/bin/env python3
"""Matriz de composicoes termicas e invariantes.

Monta, so em memoria, composicoes sinteticas (terreo so, porao + terreo,
completa, sem sotao...) pelo mesmo caminho que o usuario usa
(``composicao_termica.compoe``) e confere o que vale para qualquer uma:
validacao, forma do contrato, balanco de ar de cada zona, solo analitico,
independencia da ordem das listas e recusa das composicoes invalidas.
"""
import copy
import math
import os
import sys
import unittest

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../.."))
for sub in ("termica", "geometria", "verificacao/termica",
            "microclimaQuarteiraoCpp/execucao"):
    sys.path.insert(0, os.path.join(RAIZ, sub))
import composicao_termica as comp
import adiciona_sotao
import gera_contrato_cpp
import gera_geometria
import identificadores_e4 as ids
import materiais
import modelo_zona
import multizona_quadrantes
import testa_composicao_generica as sintetica

T_SOLO = 290.15
T_EXT = 303.15
PREDIO, CASA_B, CASA_C = "predio-17", "casa-b", "casa-c"
SOLO_PATCHES = [
    {"patch": "terreno_grama", "material": "grama", "area_m2": 9000.0},
    {"patch": "rua_asfalto", "material": "asfalto", "area_m2": 4000.0},
    {"patch": "calcada", "material": "concreto", "area_m2": 1500.0},
]


def arquitetura(edificios=(PREDIO, CASA_B, CASA_C), porao=True, sotao_b=True):
    dados = sintetica.composicao()
    dados["edificios"] = [e for e in dados["edificios"]
                          if e["id"].split(":")[1] in edificios]
    for edificio in dados["edificios"]:
        for apt in edificio["apartamentos"]:
            if not porao and apt["id"].endswith("predio-17/inferior"):
                apt["pisos"] = [p for p in apt["pisos"] if not p["id"].endswith("/porao")]
                apt["componentes_verticais"] = []
            if not sotao_b and apt["id"].endswith("casa-b/principal"):
                apt["pisos"] = [p for p in apt["pisos"] if not p["id"].endswith("/sotao")]
                apt["componentes_verticais"] = []
    return dados


def area_do_piso(dados, zona_id):
    for edificio in dados["edificios"]:
        for apt in edificio["apartamentos"]:
            for piso in apt["pisos"]:
                for zona in piso["zonas"]:
                    if zona["id"] == zona_id:
                        x0, y0, x1, y1 = zona["retangulo_local_m"]
                        return (x1 - x0) * (y1 - y0)
    raise KeyError(zona_id)


def superficies(dados):
    """Envoltoria coerente com a arquitetura: o que existe decide o que se declara."""
    zonas = []
    for edificio in dados["edificios"]:
        for apt in edificio["apartamentos"]:
            for piso in apt["pisos"]:
                zonas.extend(z["id"] for z in piso["zonas"])
    existe = set(zonas)
    z = lambda nome: "zona:" + nome

    def parede(zona, orientacao, patch, area, peso=1.0):
        return {"zona": z(zona), "tipo": "parede", "orientacao": orientacao,
                "area_m2": area, "patch": patch, "peso": peso}

    def telhado(zona, patch, area, lado="oeste"):
        return {"zona": z(zona), "tipo": "telhado", "orientacao": "telhado_" + lado,
                "area_m2": area, "patch": patch}

    def piso_solo(zona):
        return {"zona": z(zona), "tipo": "piso_solo", "area_m2": area_do_piso(dados, z(zona))}

    itens = []
    if z(PREDIO + "/terreo/corredor-1") in existe:
        com_porao = z(PREDIO + "/porao/unico") in existe
        itens += [
            parede(PREDIO + "/terreo/corredor-1", "norte", PREDIO + "_terreo_norte", 40.0),
            {"zona": z(PREDIO + "/terreo/corredor-1"), "tipo": "janela",
             "orientacao": "norte", "area_m2": 6.0, "patch": PREDIO + "_janela_norte"},
            parede(PREDIO + "/terreo/sala-1", "sul", PREDIO + "_terreo_sul", 60.0, 0.5),
            parede(PREDIO + "/terreo/sala-2", "sul", PREDIO + "_terreo_sul", 60.0, 0.5),
            parede(PREDIO + "/andar-1/corredor-1", "norte", PREDIO + "_andar1_norte", 40.0),
            parede(PREDIO + "/andar-1/sala-1", "oeste", PREDIO + "_andar1_oeste", 30.0),
            parede(PREDIO + "/andar-1/sala-2", "leste", PREDIO + "_andar1_leste", 30.0),
            telhado(PREDIO + "/sotao/unico", PREDIO + "_telhado", 90.0)]
        if com_porao:
            itens += [piso_solo(PREDIO + "/porao/unico"),
                      {"zona": z(PREDIO + "/porao/unico"), "tipo": "parede_enterrada",
                       "area_m2": 36.0}]
        else:
            itens += [piso_solo(PREDIO + "/terreo/" + n)
                      for n in ("corredor-1", "sala-1", "sala-2")]
    if z(CASA_B + "/terreo/unico") in existe:
        itens += [parede(CASA_B + "/terreo/unico", "sul", CASA_B + "_parede", 30.0),
                  piso_solo(CASA_B + "/terreo/unico")]
        itens.append(telhado(CASA_B + "/sotao/unico", CASA_B + "_telhado", 40.0, "leste")
                     if z(CASA_B + "/sotao/unico") in existe else
                     telhado(CASA_B + "/terreo/unico", CASA_B + "_telhado", 40.0, "leste"))
    if z(CASA_C + "/terreo/unico") in existe:
        itens += [parede(CASA_C + "/terreo/unico", "oeste", CASA_C + "_parede", 30.0),
                  telhado(CASA_C + "/terreo/unico", CASA_C + "_telhado", 60.0, "leste"),
                  piso_solo(CASA_C + "/terreo/unico")]
    return itens


def monta(edificios=(PREDIO, CASA_B, CASA_C), porao=True, sotao_b=True):
    dados = arquitetura(edificios, porao, sotao_b)
    doc = {"versao": comp.VERSAO, "arquitetura": dados, "temperatura_ceu_K": 293.15,
           "solo": {"temperatura_profunda_K": T_SOLO,
                    "patches": copy.deepcopy(SOLO_PATCHES)},
           "superficies": superficies(dados)}
    if porao and PREDIO in edificios:
        doc["condicoes_zonas"] = {"zona:predio-17/porao/unico": {"renovacoes_ar_h": 0.0}}
    return doc


MATRIZ = {
    "completa": dict(),
    "so_terreo": dict(edificios=(CASA_C,)),
    "predio_sem_porao": dict(edificios=(PREDIO,), porao=False),
    "predio_com_porao": dict(edificios=(PREDIO,)),
    "casa_b_sem_sotao": dict(edificios=(CASA_B,), sotao_b=False),
    "casa_b_com_sotao": dict(edificios=(CASA_B,)),
}


def estatico(contrato, t=T_EXT):
    """Contrato sem fluxos do CFD: faces externas a ``t``, sem sol."""
    c = copy.deepcopy(contrato)
    for casa in c["casas"]:
        for zona in casa["zonas"]:
            for k in zona["componentes"]:
                k["temperatura_externa_K"] = t if k["orientacao"] != "solo" else T_SOLO
                k["irradiancia_solar_W_m2"] = 0.0
                k["fluxo_lw_externo_W_m2"] = 0.0
                if "patch_cfd" in k and k["orientacao"] == "terreno":
                    k["temperatura_externa_K"] = T_SOLO
    return c


def resolve(casa):
    return multizona_quadrantes.resolve(copy.deepcopy(casa))


def residuo_do_ar(casa, resultado):
    """Balanco de energia do ar de cada zona, recalculado do resultado (W)."""
    sup = {z["nome"]: {s["nome"]: s for s in z["superficies"]} for z in resultado["zonas"]}
    tar = {z["nome"]: z["temperatura_ar_interno_K"] for z in resultado["zonas"]}
    saida = {}
    for zona in casa["zonas"]:
        cond = zona["condicoes_zona"]
        if "temperatura_ar_imposta_K" in cond:
            continue
        q = cond["ganho_interno_convectivo_W"]
        externas = [k for k in zona["componentes"] if k["orientacao"] != "solo"]
        for k in zona["componentes"]:
            q += k["area_m2"] * k["h_interno_W_m2K"] * (
                sup[zona["nome"]][k["nome"]]["temperatura_face_interna_K"] - tar[zona["nome"]])
        for lig in casa["acoplamentos_interzonais"]:
            for lado, h in (("zona_a", "h_zona_a_W_m2K"), ("zona_b", "h_zona_b_W_m2K")):
                if lig[lado] == zona["nome"]:
                    q += lig["area_m2"] * lig[h] * (
                        sup[zona["nome"]][lig["nome"]]["temperatura_face_interna_K"]
                        - tar[zona["nome"]])
        mdot = (cond["renovacoes_ar_h"] * zona["volume_ar_m3"] * cond["rho_ar_kg_m3"] / 3600.0)
        if mdot > 0:
            area = sum(k["area_m2"] for k in externas)
            t_ext = sum(k["area_m2"] * k["temperatura_externa_K"] for k in externas) / area
            q += mdot * cond["cp_ar_J_kgK"] * (t_ext - tar[zona["nome"]])
        saida[zona["nome"]] = q
    return saida


class TestaValidacao(unittest.TestCase):
    def doc(self):
        return monta(edificios=(PREDIO, CASA_B))

    def recusa(self, alteracao, trecho):
        doc = self.doc()
        alteracao(doc)
        with self.assertRaises(ValueError) as erro:
            comp.compoe(doc)
        self.assertIn(trecho, str(erro.exception))

    def test_aceita_a_base(self):
        comp.compoe(self.doc())

    def test_chaves_e_versao(self):
        self.recusa(lambda d: d.update({"extra": 1}), "chaves")
        self.recusa(lambda d: d.pop("solo"), "chaves")
        self.recusa(lambda d: d.update({"versao": "x"}), "versao")

    def test_solo_exige_temperatura_valida_sem_padrao(self):
        self.recusa(lambda d: d["solo"].pop("temperatura_profunda_K"), "solo")
        self.recusa(lambda d: d["solo"].update({"temperatura_profunda_K": 20.0}), "fora de")
        self.recusa(lambda d: d["solo"].update({"temperatura_profunda_K": float("nan")}),
                    "invalido")

    def test_patch_de_solo(self):
        self.recusa(lambda d: d["solo"]["patches"][0].update({"material": "granito"}),
                    "material desconhecido")
        self.recusa(lambda d: d["solo"]["patches"].append(dict(d["solo"]["patches"][0])),
                    "repetido")
        self.recusa(lambda d: d["solo"]["patches"][0].update({"patch": "Terreno Grama"}),
                    "slug")
        self.recusa(lambda d: d["solo"]["patches"].append(
            {"patch": "terreno-grama", "material": "grama", "area_m2": 1.0}), "colidem")
        self.recusa(lambda d: d["solo"]["patches"][0].update({"area_m2": 0.0}), "invalido")

    def test_superficies_invalidas(self):
        self.recusa(lambda d: d["superficies"][0].update({"zona": "zona:nada/x/y"}),
                    "inexistente")
        self.recusa(lambda d: d["superficies"][0].update({"tipo": "vidro"}), "desconhecido")
        self.recusa(lambda d: d["superficies"][0].update({"area_m2": -1.0}), "invalido")
        self.recusa(lambda d: d["superficies"][0].pop("orientacao"), "sem orientacao")
        self.recusa(lambda d: d["superficies"][0].update({"patch": "terreno_grama"}),
                    "patch de solo")
        self.recusa(lambda d: d["superficies"].append(
            {"zona": "zona:predio-17/porao/unico", "tipo": "piso_solo", "area_m2": 1.0,
             "orientacao": "sul"}), "nao tem orientacao")

    def test_zona_sem_superficie(self):
        self.recusa(lambda d: d.update({"superficies": [
            s for s in d["superficies"] if s["zona"] != "zona:casa-b/sotao/unico"]}),
            "zona sem superficie")

    def test_zona_enterrada_com_renovacao(self):
        self.recusa(lambda d: d.pop("condicoes_zonas"), "so toca o solo")

    def test_condicoes_invalidas(self):
        self.recusa(lambda d: d["condicoes_zonas"].update({"zona:nada/x/y": {}}), "inexistente")
        self.recusa(lambda d: d["condicoes_zonas"]["zona:predio-17/porao/unico"].update(
            {"volume": 3}), "invalidas")
        self.recusa(lambda d: d["condicoes_zonas"]["zona:predio-17/porao/unico"].update(
            {"renovacoes_ar_h": -1.0}), "negativo")

    def test_pesos_do_patch_somam_um(self):
        self.recusa(lambda d: [s.update({"peso": 0.4}) for s in d["superficies"]
                               if s.get("patch") == "predio-17_terreo_sul"], "pesos")

    def test_edificio_solo_e_reservado(self):
        def renomeia(d):
            d["arquitetura"]["edificios"][1]["id"] = "edificio:solo"
        with self.assertRaises(ValueError):
            comp.compoe(self._com(renomeia))

    def _com(self, alteracao):
        doc = self.doc()
        alteracao(doc)
        return doc

    def test_patch_de_solo_em_dois_edificios(self):
        # dois edificios nao dividem o patch de um deles
        def altera(d):
            for s in d["superficies"]:
                if s.get("patch") == "casa-b_parede":
                    s["patch"] = "predio-17_terreo_norte"
        self.recusa(altera, "patch")


class TestaContrato(unittest.TestCase):
    def test_matriz_compoe_e_resolve(self):
        for nome, args in sorted(MATRIZ.items()):
            contrato = comp.compoe(monta(**args))
            for casa in contrato["casas"]:
                resolve(casa)
            nomes = [z["nome"] for c in contrato["casas"] for z in c["zonas"]]
            self.assertEqual(len(nomes), len(set(nomes)), nome)
            self.assertEqual(sum(1 for c in contrato["casas"] if c["nome"] == "solo"), 1, nome)
            for casa in contrato["casas"]:
                self.assertEqual(sorted(z["fatia"] for z in casa["zonas"]),
                                 list(range(len(casa["zonas"]))), nome)
            for patch, pesos in contrato["pesos_declarados"].items():
                self.assertAlmostEqual(sum(pesos), 1.0, places=12, msg=(nome, patch))

    def test_cada_patch_de_solo_tem_uma_zona_de_um_componente(self):
        contrato = comp.compoe(monta())
        solo = next(c for c in contrato["casas"] if c["nome"] == "solo")
        self.assertEqual(len(solo["zonas"]), len(SOLO_PATCHES))
        for zona in solo["zonas"]:
            self.assertEqual(len(zona["componentes"]), 1)
            self.assertEqual(zona["condicoes_zona"]["temperatura_ar_imposta_K"], T_SOLO)
            self.assertEqual(zona["condicoes_zona"]["renovacoes_ar_h"], 0.0)
            k = zona["componentes"][0]
            mat = materiais.propriedades(zona["material"])
            self.assertEqual(k["resistencia_condutiva_m2K_W"],
                             mat["resistencia_condutiva_m2K_W"])
            self.assertEqual(k["absortancia_solar_externa"], mat["absortancia_solar"])
            self.assertIn(k["patch_cfd"], [p["patch"] for p in SOLO_PATCHES])

    def test_area_de_solo_do_predio_acompanha_a_arquitetura(self):
        # com porao o contato com o solo e o do porao; sem porao, o do terreo
        a = comp.compoe(monta(edificios=(PREDIO,)))
        b = comp.compoe(monta(edificios=(PREDIO,), porao=False))

        def area_solo(contrato):
            casa = next(c for c in contrato["casas"] if c["nome"] == PREDIO)
            return sum(k["area_m2"] for z in casa["zonas"] for k in z["componentes"]
                       if k["orientacao"] == "solo" and k["tipo"] == "piso")
        self.assertAlmostEqual(area_solo(a), 80.0)
        self.assertAlmostEqual(area_solo(b), 16.0 + 32.0 + 32.0)

    def test_independe_da_ordem_das_listas(self):
        doc = monta()
        inverso = copy.deepcopy(doc)
        inverso["superficies"].reverse()
        inverso["solo"]["patches"].reverse()
        inverso["arquitetura"]["edificios"].reverse()
        a, b = comp.compoe(doc), comp.compoe(inverso)

        def por_nome(contrato):
            saida = {}
            for casa in contrato["casas"]:
                r = resolve(estatico_casa(casa))
                for z in r["zonas"]:
                    saida[(casa["nome"], z["nome"])] = z["temperatura_ar_interno_K"]
            return saida
        ta, tb = por_nome(a), por_nome(b)
        self.assertEqual(set(ta), set(tb))
        for chave in ta:
            self.assertAlmostEqual(ta[chave], tb[chave], places=7, msg=str(chave))
        self.assertEqual(a["pesos_declarados"], b["pesos_declarados"])

    def test_texto_do_contrato_cpp_so_fixa_o_ar_do_solo(self):
        contrato = comp.compoe(monta())
        linhas = gera_contrato_cpp.linhas_contrato(contrato)
        self.assertEqual(sum(1 for l in linhas if l.startswith("arfixo ")), len(SOLO_PATCHES))
        for i, linha in enumerate(linhas):
            if linha.startswith("arfixo "):
                self.assertTrue(linhas[i - 1].startswith(("fatia ", "zona zona__solo__")))
                self.assertEqual(float(linha.split()[1]), T_SOLO)
        patches = {k["patch_cfd"] for c in contrato["casas"] for z in c["zonas"]
                   for k in z["componentes"] if "patch_cfd" in k}
        self.assertEqual(sum(1 for l in linhas if l.startswith("cfd ")),
                         sum(1 for c in contrato["casas"] for z in c["zonas"]
                             for k in z["componentes"] if "patch_cfd" in k))
        for patch in patches:
            self.assertIn("pesos " + patch, [l.rsplit(" ", len(contrato["pesos_declarados"][patch]))[0]
                                              for l in linhas if l.startswith("pesos ")])

    def test_laje_usa_propriedades_declaradas(self):
        doc = monta(edificios=(PREDIO,))
        props = {"resistencia_condutiva_m2K_W": 0.2, "capacidade_areal_J_m2K": 1.0e5,
                 "h_zona_a_W_m2K": 4.0, "h_zona_b_W_m2K": 4.0,
                 "emissividade_zona_a": 0.8, "emissividade_zona_b": 0.8}
        doc["propriedades_interfaces"] = {"laje": props}
        contrato = comp.compoe(doc)
        casa = next(c for c in contrato["casas"] if c["nome"] == PREDIO)
        lajes = [l for l in casa["acoplamentos_interzonais"] if "laje" in l["entidade_cad_id"]]
        self.assertTrue(lajes)
        for lig in lajes:
            self.assertEqual(lig["resistencia_condutiva_m2K_W"], 0.2)
        paredes = [l for l in casa["acoplamentos_interzonais"] if "parede" in l["entidade_cad_id"]]
        self.assertTrue(paredes)
        self.assertNotEqual(paredes[0]["resistencia_condutiva_m2K_W"], 0.2)
        doc["propriedades_interfaces"]["laje"] = dict(props, extra=1)
        with self.assertRaises(ValueError):
            comp.compoe(doc)


def estatico_casa(casa):
    c = estatico({"casas": [casa]})["casas"][0]
    return c


class TestaSotao(unittest.TestCase):
    def test_volume_do_prisma_e_o_do_sotao_do_e4(self):
        parametros = gera_geometria.le_parametros()
        casas = gera_geometria.le_casas()
        dimensoes = gera_geometria.dimensoes(parametros)
        for nome in ("A", "B", "C"):
            geo = gera_geometria.casa_geometria(nome, casas[nome], parametros, dimensoes)
            v = comp.volume_telhado_duas_aguas(
                geo["x1"] - geo["x0"], geo["yb"] - geo["ya"], geo["r"], geo["sv"],
                adiciona_sotao.CUMEEIRA_LARGURA_M)
            self.assertAlmostEqual(v, adiciona_sotao.volume_sotao(geo), places=9)
            self.assertAlmostEqual(v, 72.0, places=9)

    def test_volume_invalido(self):
        for args in ((9, 12, 1.5, 0.5, 1.0), (9, 12, -1, 5, 1.0), (9, 0, 1, 5, 1.0),
                     (9, 12, 1, 5, 0.0)):
            with self.assertRaises(ValueError):
                comp.volume_telhado_duas_aguas(*args)

    def test_volume_declarado_substitui_o_da_arquitetura(self):
        doc = monta(edificios=(CASA_B,))
        zona = "zona:casa-b/sotao/unico"
        base = comp.compoe(doc)
        doc["volumes_zonas"] = {zona: 72.0}
        novo = comp.compoe(doc)

        def volume(contrato):
            return next(z["volume_ar_m3"] for c in contrato["casas"] for z in c["zonas"]
                        if z["nome"] == ids.nome_execucao(zona))
        self.assertEqual(volume(base), 54.0)
        self.assertEqual(volume(novo), 72.0)
        doc["volumes_zonas"] = {zona: -1.0}
        with self.assertRaises(ValueError):
            comp.compoe(doc)
        doc["volumes_zonas"] = {"zona:nada/x/y": 1.0}
        with self.assertRaises(ValueError):
            comp.compoe(doc)

    def test_sotao_com_e_sem_cobertura_acima(self):
        # O telhado vai para o sotao se ele existe; senao, para o terreo
        com = comp.compoe(monta(edificios=(CASA_B,)))
        sem = comp.compoe(monta(edificios=(CASA_B,), sotao_b=False))

        def donos_do_telhado(contrato):
            return sorted(z["nome"].split("__")[-2] for c in contrato["casas"]
                          for z in c["zonas"] for k in z["componentes"] if k["tipo"] == "telhado")
        self.assertEqual(donos_do_telhado(com), ["sotao"])
        self.assertEqual(donos_do_telhado(sem), ["terreo"])


class TestaInvariantes(unittest.TestCase):
    def test_equilibrio_isotermico(self):
        # Tudo a T: nada pode se mover
        for nome, args in sorted(MATRIZ.items()):
            contrato = comp.compoe(monta(**args))
            for casa in contrato["casas"]:
                iso = copy.deepcopy(casa)
                for zona in iso["zonas"]:
                    cond = zona["condicoes_zona"]
                    for k in zona["componentes"]:
                        k["temperatura_externa_K"] = T_SOLO
                        k["irradiancia_solar_W_m2"] = 0.0
                        k["fluxo_lw_externo_W_m2"] = 0.0
                    if "temperatura_ar_imposta_K" in cond:
                        cond["temperatura_ar_imposta_K"] = T_SOLO
                r = resolve(iso)
                for zona in r["zonas"]:
                    self.assertAlmostEqual(zona["temperatura_ar_interno_K"], T_SOLO,
                                           places=6, msg=(nome, casa["nome"], zona["nome"]))

    def test_balanco_de_energia_do_ar_em_toda_zona(self):
        for nome, args in sorted(MATRIZ.items()):
            contrato = estatico(comp.compoe(monta(**args)))
            for casa in contrato["casas"]:
                resultado = resolve(casa)
                for zona, q in residuo_do_ar(casa, resultado).items():
                    self.assertLess(abs(q), 1e-3, (nome, casa["nome"], zona, q))

    def test_potencia_das_ligacoes_antissimetrica_e_conserva(self):
        # O que sai de uma zona pela interface entra na outra: a soma das
        # potencias com sinal por zona fecha com o balanco ja conferido acima;
        # aqui, a potencia reportada bate com (face_a - face_b) / R
        contrato = estatico(comp.compoe(monta()))
        for casa in contrato["casas"]:
            r = resolve(casa)
            faces = {z["nome"]: {s["nome"]: s["temperatura_face_interna_K"]
                                 for s in z["superficies"]} for z in r["zonas"]}
            for lig, x in zip(casa["acoplamentos_interzonais"], r["acoplamentos_interzonais"]):
                esperado = lig["area_m2"] * (faces[lig["zona_a"]][lig["nome"]]
                                             - faces[lig["zona_b"]][lig["nome"]]
                                             ) / lig["resistencia_condutiva_m2K_W"]
                self.assertAlmostEqual(x["potencia_a_para_b_W"], esperado, places=6)

    def test_porao_fica_entre_o_solo_e_o_terreo(self):
        contrato = estatico(comp.compoe(monta(edificios=(PREDIO,))))
        casa = next(c for c in contrato["casas"] if c["nome"] == PREDIO)
        r = resolve(casa)
        t = {z["nome"]: z["temperatura_ar_interno_K"] for z in r["zonas"]}
        porao = t[ids.nome_execucao("zona:predio-17/porao/unico")]
        terreo = t[ids.nome_execucao("zona:predio-17/terreo/sala-1")]
        self.assertGreater(porao, T_SOLO)
        self.assertLess(porao, terreo)

    def test_porao_sem_laje_seguiria_o_solo(self):
        # Se o porao nao troca nada com o terreo, ele fica no solo (so ha o solo)
        contrato = estatico(comp.compoe(monta(edificios=(PREDIO,))))
        casa = next(c for c in contrato["casas"] if c["nome"] == PREDIO)
        casa["acoplamentos_interzonais"] = [
            l for l in casa["acoplamentos_interzonais"] if "porao" not in l["zona_a"]
            and "porao" not in l["zona_b"]]
        r = resolve(casa)
        porao = next(z for z in r["zonas"] if "porao" in z["nome"])
        self.assertAlmostEqual(porao["temperatura_ar_interno_K"], T_SOLO, places=6)

    def test_solo_permanente_analitico(self):
        # Fluxo absorvido q no patch: Ts - Tdeep = q (R + 1/h_interno)
        contrato = comp.compoe(monta(edificios=(CASA_C,)))
        solo = next(c for c in contrato["casas"] if c["nome"] == "solo")
        q = 450.0
        for zona in solo["zonas"]:
            k = zona["componentes"][0]
            k["fluxo_conveccao_externo_para_superficie_W_m2"] = 0.0
            k["fluxo_solar_absorvido_externo_W_m2"] = q
            k["fluxo_lw_externo_W_m2"] = 0.0
        r = resolve(solo)
        for zona, z in zip(solo["zonas"], r["zonas"]):
            k = zona["componentes"][0]
            esperado = q * (k["resistencia_condutiva_m2K_W"] + 1.0 / k["h_interno_W_m2K"])
            self.assertAlmostEqual(z["superficies"][0]["temperatura_face_externa_K"] - T_SOLO,
                                   esperado, places=5)
            self.assertAlmostEqual(z["temperatura_ar_interno_K"], T_SOLO, places=9)

    def test_materiais_distintos_dao_superficies_distintas(self):
        # Mesmo fluxo, materiais diferentes: a resposta segue o material
        contrato = comp.compoe(monta(edificios=(CASA_C,)))
        solo = next(c for c in contrato["casas"] if c["nome"] == "solo")
        for zona in solo["zonas"]:
            k = zona["componentes"][0]
            k["fluxo_conveccao_externo_para_superficie_W_m2"] = 0.0
            k["fluxo_solar_absorvido_externo_W_m2"] = 300.0
            k["fluxo_lw_externo_W_m2"] = 0.0
        r = resolve(solo)
        ts = {zona["material"]: z["superficies"][0]["temperatura_face_externa_K"]
              for zona, z in zip(solo["zonas"], r["zonas"])}
        self.assertGreater(ts["grama"], ts["concreto"])   # R maior: aquece mais


if __name__ == "__main__":
    unittest.main()
