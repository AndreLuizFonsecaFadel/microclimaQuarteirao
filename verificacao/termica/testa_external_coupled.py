#!/usr/bin/env python3
"""Teste do protocolo de arquivos externalCoupled D72, sem iniciar o solver."""
import os
import shutil
import sys
import tempfile


RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(RAIZ, "termica"))
import acopla_externo_interno as acopla
import external_coupled_python as externo
import gera_contrato_d101
import multizona_quadrantes


def testa_abertura_na_zona_d101():
    """A abertura deve atingir o no semantico, nao um alias por casa."""
    zona_id = "zona:a/terreo/noroeste"
    contrato = gera_contrato_d101.gera(
        {"zonas": [{"id": zona_id, "volume_ar_m3": 100.0}],
         "entidades": []},
        [{"zona": zona_id, "tipo": "parede", "orientacao": "norte",
          "area_m2": 10.0, "patch": "parede-a"}])
    dados = {
        "por_patch": {"janela-a": {"zona_d101": zona_id}},
        "vazoes": {"janela-a": 0.1},
        "temperatura_externa": {"janela-a": 320.0}}
    externo.aplica_ventilacao_aberturas(contrato, dados)
    zona = contrato["casas"][0]["zonas"][0]
    abertura = zona["condicoes_zona"]["ventilacao_aberturas"]
    if abertura["renovacoes_residuais_h"] != 0.0:
        raise AssertionError("abertura D101 deve substituir ACH de fundo")
    resultado = multizona_quadrantes.resolve(contrato["casas"][0])
    zona_saida = resultado["zonas"][0]
    if zona_saida["vazao_infiltracao_kg_s"] != 0.0:
        raise AssertionError("ACH nao foi removido somente no no aberto")
    if abs(zona_saida["vazao_aberturas_entrando_kg_s"] - 0.1) > 1e-12:
        raise AssertionError("vazao nao foi registrada no no D101")
    temperatura = externo.temperatura_zona({"casas": [resultado]}, zona_id)
    if temperatura <= 300.0:
        raise AssertionError("entrada quente nao atingiu o no D101")
    apelido = {"casas": [{"nome": "A", "zonas": [
        {"nome": "terreo_q1", "temperatura_ar_interno_C": 31.0}]}]}
    if externo.temperatura_zona(apelido, zona_id) != 304.15:
        raise AssertionError("apelido legado nao voltou ao ID D101")


def testa_abertura_interna_no_alias_legado():
    """Porta/escada sem patch devem chegar aos aliases E4 corretos."""
    a = "zona:c/terreo/sudoeste"
    b = "zona:c/superior/sudoeste"
    contrato = {"casas": [{"nome": "C", "zonas": [
        {"nome": "terreo_q0", "condicoes_zona": {}},
        {"nome": "superior_q0", "condicoes_zona": {}}]}]}
    externo.aplica_ventilacao_aberturas(contrato, {
        "por_patch": {}, "vazoes": {}, "temperatura_externa": {},
        "rede": {"aberturas_internas": [{"nome": "escada",
            "zona_a": a, "zona_b": b, "vazao_a_para_b_kg_s": .25}]}})
    aresta = contrato["casas"][0]["aberturas_ar"][0]
    if aresta["zona_a"] != "terreo_q0" or aresta["zona_b"] != "superior_q0":
        raise AssertionError("aresta interna nao alcançou aliases E4")


def patches_esperados():
    patches = []
    for casa in acopla.CASAS:
        if casa == "C":
            patches += [acopla.nome_patch_parede(casa, ori, zona)
                        for zona in ("terreo", "superior")
                        for ori in acopla.ORIENTACOES]
        else:
            patches += [acopla.nome_patch_parede(casa, ori)
                        for ori in acopla.ORIENTACOES]
        patches += ["casa_{}_{}".format(casa, parte)
                    for parte in acopla.partes_cobertura(casa)]
    return patches


def main():
    tmp = tempfile.mkdtemp(prefix="teste_externalCoupled_D72_")
    try:
        patches = patches_esperados()
        blocos = [(patch, 2) for patch in patches]
        geometria = os.path.join(tmp, "patchFaces")
        with open(geometria, "w") as f:
            f.write("// Group: casasCoupled\n")
            for patch in patches:
                f.write("// Patch: region0 {}\n2\n(\n4(0 1 2 3)\n".format(patch))
                f.write("4(4 5 6 7)\n)\n")
        if externo.le_blocos_geometria(geometria) != blocos:
            raise AssertionError("ordem/contagem da geometria")
        with open(os.path.join(tmp, "T.out"), "w") as f:
            f.write("# Values: area Twall qDot htc\n")
            for patch in patches:
                f.write("1 310 30 3\n3 314 50 5\n")
        with open(os.path.join(tmp, "qr.out"), "w") as f:
            for patch in patches:
                f.write("-80 0\n-120 0\n")
        dados_t = externo.le_linhas_numericas(os.path.join(tmp, "T.out"), 4)
        dados_qr = externo.le_linhas_numericas(os.path.join(tmp, "qr.out"), 2)
        medias = externo.calcula_medias(blocos, dados_t, dados_qr, 1)
        primeira = medias[patches[0]]
        if abs(primeira["temperatura_patch_K"] - 313.0) > 1e-12:
            raise AssertionError("media de temperatura nao ponderada por area")
        if abs(primeira["qDot_parede_para_fluido_W_m2"] - 45.0) > 1e-12:
            raise AssertionError("media qDot")
        if abs(primeira["qr_W_m2"] + 110.0) > 1e-12:
            raise AssertionError("media qr")
        primario = [[-20.0, 0.0], [-60.0, 0.0]] * len(patches)
        medias_solares = externo.calcula_medias(
            blocos, dados_t, dados_qr, 1, primario)
        if abs(medias_solares[patches[0]]["qprimaryRad_W_m2"] + 50.0) > 1e-12:
            raise AssertionError("media solar direta nao ponderada por area")
        resultado = externo.processa_troca(
            tmp, blocos,
            os.path.join(RAIZ, "termica", "caso_permanente_15h.json"),
            298.15, 0.20, 1, os.path.join(tmp, "resultados"))
        if len(resultado["casas"]) != 4:
            raise AssertionError("quatro casas nao resolvidas")
        casa_c = next(c for c in resultado["casas"] if c["nome"] == "C")
        if len(casa_c["zonas"]) != 2:
            raise AssertionError("duas zonas de C nao preservadas")
        linhas = externo.le_linhas_numericas(os.path.join(tmp, "T.in"), 3)
        if len(linhas) != 2 * len(patches):
            raise AssertionError("T.in nao tem uma linha por face")
        if any(linha[1:] != [0.0, 1.0] for linha in linhas):
            raise AssertionError("retorno nao equivale a fixedValue")
        testa_abertura_na_zona_d101()
        testa_abertura_interna_no_alias_legado()
        print("OK: protocolo D72, ponderacao, 27 patches, duas zonas e T.in")
    finally:
        shutil.rmtree(tmp)
    return 0


if __name__ == "__main__":
    sys.exit(main())
