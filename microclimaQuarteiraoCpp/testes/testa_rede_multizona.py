#!/usr/bin/env python3
"""Teste estrutural, serializacao e extracao somente-leitura da D93."""
from __future__ import print_function

import copy
import json
import os
import sys
import tempfile

RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(RAIZ, "execucao"))
import extrai_inventario_semantico as inventario
import valida_rede_multizona as valida
import compara_inventarios_semanticos as compara


def falha(condicao, mensagem):
    if not condicao:
        raise AssertionError(mensagem)


def main():
    fixture = os.path.join(RAIZ, "testes", "dados", "rede_multizona", "uma_zona.json")
    base = valida.carrega(fixture)
    falha(base["zonas"][0]["id"] == "zona:teste/terreo/sala", "id da zona")
    mutado = copy.deepcopy(base)
    mutado["entidades"][0]["id"] = base["zonas"][0]["id"]
    try:
        valida.valida(mutado)
        raise AssertionError("id duplicado aceito")
    except ValueError:
        pass

    casos = {
        "uma_zona": 1,
        "duas_zonas": 2,
        "quatro_quadrantes": 4,
        "dois_pisos": 2,
        "dois_apartamentos": 2,
        "vinte_zonas": 20
    }
    diretorio_casos = os.path.join(RAIZ, "contratos", "casos")
    for nome, numero_zonas in sorted(casos.items()):
        contrato = valida.carrega(os.path.join(diretorio_casos, nome + ".json"))
        falha(len(contrato["zonas"]) == numero_zonas, nome + ": numero de zonas")
        falha(set(contrato["camadas"]) == set(["entradas", "grandezas_derivadas", "estado", "resultados"]),
              nome + ": separacao de camadas")
        grafo_a = valida.serializa_grafo(contrato)
        embaralhado = copy.deepcopy(contrato)
        embaralhado["zonas"].reverse()
        embaralhado["entidades"].reverse()
        grafo_b = valida.serializa_grafo(embaralhado)
        falha(grafo_a == grafo_b, nome + ": grafo depende da ordem de listas")
        topologia = json.loads(grafo_a)
        falha(len(topologia["nos"]) == numero_zonas + 1, nome + ": nos do grafo")
        falha(all("patch" not in no["id"] for no in topologia["nos"]),
              nome + ": patch usado como identidade")
        falha(all("_q" not in no["id"] for no in topologia["nos"]),
              nome + ": quadrante usado como identidade")
    dois_pisos = valida.carrega(os.path.join(diretorio_casos, "dois_pisos.json"))
    falha(any(e["tipo"] == "escada" and e["papel_ventilatorio"] == "vertical"
              for e in dois_pisos["entidades"]), "escada vertical ausente")
    dois_apartamentos = valida.carrega(os.path.join(diretorio_casos, "dois_apartamentos.json"))
    falha(len(dois_apartamentos["apartamentos"]) == 2, "dois apartamentos ausentes")

    manifesto_e4 = os.path.join(RAIZ, "..", "geometria", "manifestos",
                                 "E4_salome_cumeeira1m.json")
    malha_e4 = os.path.join(RAIZ, "..", "workspace", "alternativa_salome_tetra_D93",
                             "openfoam_gmsh_cumeeira1m_078_semantico_v1", "constant", "polyMesh")
    falha(os.path.isfile(manifesto_e4), "manifesto canonico E4 ausente")
    falha(os.path.isdir(malha_e4), "malha Gmsh E4 ausente")
    e4 = valida.carrega(manifesto_e4)
    vinculos_e4 = [v for e in e4["entidades"] for v in e.get("vinculos_malha", [])]
    patches_e4 = set(v["patch_openfoam"] for v in vinculos_e4)
    falha(len(vinculos_e4) == 62 and len(patches_e4) == 62,
          "manifesto E4 deve cobrir os 62 patches")
    patches_malha_e4 = set(n for n, inicio, quantidade in
                           inventario.confere_malha.le_boundary(malha_e4))
    falha(patches_e4 == patches_malha_e4,
          "manifesto E4 deve cobrir exatamente os patches da malha")
    cumeeiras = set(["casa_A_telhado_cumeeira", "casa_B_telhado_cumeeira",
                     "casa_C_telhado_cumeeira"])
    falha(cumeeiras <= patches_e4, "cumeeiras ausentes do manifesto")
    falha(sum(1 for e in e4["entidades"] if e["papel_termico"] == "dominio_externo") == 12,
          "contexto CFD incompleto")
    inventario_e4 = inventario.extrai(e4, malha_e4)
    medico_e4 = [v for e in inventario_e4["entidades"] for v in e["vinculos_malha"]]
    falha(set(v["patch_openfoam"] for v in medico_e4) == patches_e4,
          "patch do manifesto ausente na malha")
    areas_cumeeira = dict((v["patch_openfoam"], v["area_m2"]) for v in medico_e4
                          if v["patch_openfoam"] in cumeeiras)
    falha(all(abs(areas_cumeeira[n] - 12.0) < 1e-9 for n in cumeeiras),
          "areas das cumeeiras devem ser medidas na malha")
    e4_invertido = copy.deepcopy(e4)
    e4_invertido["entidades"].reverse()
    falha(inventario.canonico(inventario.extrai(e4, malha_e4)) ==
          inventario.canonico(inventario.extrai(e4_invertido, malha_e4)),
          "inventario E4 depende da ordem de entidades")

    salome = os.path.join(RAIZ, "..", "workspace", "alternativa_salome_tetra_D93",
                          "gate_minimo_openfoam_v3", "inventario_semantico.json")
    falha(os.path.isfile(salome), "inventario minimo SALOME ausente")
    salome_dados = compara.carrega(salome)
    referencia = os.path.join(RAIZ, "testes", "dados", "rede_multizona", "inventario_d93_snappy.json")
    with open(referencia) as arquivo:
        dados_referencia_d93 = compara.valida(json.load(arquivo))
    falha(salome_dados["origem_malha"] == "SALOME-OpenFOAM", "origem SALOME")
    vinculo_salome = salome_dados["entidades"][0]["vinculos_malha"][0]
    falha(vinculo_salome["grupo_fisico_salome"] == "salome_parede_teste",
          "grupo fisico SALOME")
    falha(vinculo_salome["patch_openfoam"] == "salome_parede_teste",
          "patch OpenFOAM SALOME")
    falha(salome_dados["entidades"][0]["zonas_conectadas"] == ["zona:teste/terreo/sala"],
          "zona SALOME")
    falha(salome_dados["entidades"][0]["papel_termico"] == "envoltoria_externa",
          "papel termico SALOME")
    comparacao_minima = compara.compara(salome_dados, dados_referencia_d93)
    falha(not comparacao_minima["estrutura_equivalente"],
          "gate minimo nao pode ser equivalente a D93")
    falha(len(comparacao_minima["somente_a"]) == 1, "entidade minima SALOME")
    falha(len(comparacao_minima["somente_b"]) == 75, "entidades D93 nao cobertas")

    equivalente = copy.deepcopy(salome_dados)
    equivalente["entidades"][0]["vinculos_malha"][0]["patch_openfoam"] = "outro-nome"
    equivalente["entidades"][0]["vinculos_malha"][0]["area_m2"] = 4.5
    comparacao_patch = compara.compara(salome_dados, equivalente)
    falha(comparacao_patch["estrutura_equivalente"],
          "patch e area nao devem ser identidade estrutural")
    falha(comparacao_patch["divergencias"][0]["diferenca_area_m2"] == 0.5,
          "diferenca de area registrada")
    falha(comparacao_patch["mapeamentos_patch"][0]["medidas_b"][0]["patch_openfoam"] == "outro-nome",
          "mapeamento de patch registrado")

    salome_d93 = os.path.join(RAIZ, "..", "workspace", "alternativa_salome_tetra_D93",
                              "openfoam_gmsh_janelas_semantico_v1", "inventario_semantico.json")
    falha(os.path.isfile(salome_d93), "inventario SALOME D93 ausente")
    salome_d93_dados = compara.carrega(salome_d93)
    comparacao_d93 = compara.compara(salome_d93_dados, dados_referencia_d93)
    falha(comparacao_d93["estrutura_equivalente"], "estrutura SALOME D93")
    falha(len(comparacao_d93["entidades_correspondentes"]) == 75,
          "cobertura semantica SALOME D93")
    falha(not comparacao_d93["somente_a"] and not comparacao_d93["somente_b"],
          "entidades exclusivas entre origens")
    falha(len(comparacao_d93["divergencias"]) == 47,
          "evidencias de area e patch SALOME D93")
    falha(all(set(item["campos"]) <= set(["area_m2", "vinculos_malha"])
              for item in comparacao_d93["divergencias"]),
          "divergencia estrutural SALOME D93")
    salome_d93_invertido = copy.deepcopy(salome_d93_dados)
    salome_d93_invertido["entidades"].reverse()
    falha(compara.compara(salome_d93_invertido, dados_referencia_d93) == comparacao_d93,
          "comparacao de inventario depende da ordem de entidades")

    caso = os.path.join(RAIZ, "..", "workspace", "D93_quadrantes_24h_preparado")
    falha(os.path.isdir(caso), "caso D93 preservado ausente")
    documento = inventario.manifesto_d93(caso)
    saida_a = inventario.canonico(inventario.extrai(documento, os.path.join(caso, "constant", "polyMesh")))
    falha(len(documento["zonas"]) == 20, "zonas D93")
    documento["entidades"].reverse()
    saida_b = inventario.canonico(inventario.extrai(documento, os.path.join(caso, "constant", "polyMesh")))
    falha(saida_a == saida_b, "serializacao depende da ordem das entidades")
    with open(referencia) as arquivo:
        falha(arquivo.read() == saida_a, "inventario D93 diverge da referencia")
    dados = json.loads(saida_a)
    falha(dados["contrato_id"] == "rede:d93-snappy", "contrato D93")
    falha(len(dados["entidades"]) == 75, "entidades D93")
    falha(sum(len(e["vinculos_malha"]) for e in dados["entidades"]) == 47,
          "patches termicos D93")
    for entidade in dados["entidades"]:
        falha("_q" not in entidade["id"], "quadrante usado como identidade")
    with tempfile.NamedTemporaryFile(mode="w", delete=False) as arquivo:
        arquivo.write(saida_a)
        temporario = arquivo.name
    try:
        with open(temporario) as arquivo:
            falha(arquivo.read() == saida_a, "serializacao nao reprodutivel")
    finally:
        os.unlink(temporario)
    print("ok")


if __name__ == "__main__":
    main()
