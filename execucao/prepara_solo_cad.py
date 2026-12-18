#!/usr/bin/env python3
"""Prepara, a partir de um caso CAD E4 ainda sem rodar, uma copia em que o chao
deixa de ser ``fixedValue`` e passa a trocar calor com uma zona-reservatorio.

Passos (o caso de origem nao e tocado):
  1. copia o caso; recusa destino existente ou origem ja decomposta;
  2. a malha so separa rua e calcada na pegada do STL (x de -12 a 12 m);
     as faixas de rua (7 m) e calcada (2,5 m) de geometria/parametros.json
     que atravessam o dominio estavam em ``terreno_grama``. topoSet +
     createPatch passam essas faces para ``rua_asfalto`` e ``calcada``; as
     celulas nao mudam (--sem-faixas pula este passo);
  3. T dos tres patches vira externalCoupledTemperature (mesmo bloco das casas);
  4. boundaryRadiationProperties por material (termica/materiais.json);
  5. wallHeatFlux e medias por patch passam a cobrir o chao;
  6. acrescenta a casa ``solo`` ao caso_quadrantes.json e regenera o contrato.

Hipotese: as propriedades dos materiais sao de conhecimento geral
(PENDENTE-d101-modelo-termico-solo). Rua (24 x 7 m) e calcadas existem so na
pegada do STL; o resto do chao e grama.

Uso: prepara_solo_cad.py <caso_origem> <caso_destino> [--temperatura-profunda K]
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(RAIZ, "termica"))
sys.path.insert(0, os.path.join(RAIZ, "malha"))
import adiciona_solo
import confere_malha
import materiais

MATERIAL_DO_PATCH = (("rua_asfalto", "asfalto"), ("calcada", "concreto"),
                     ("terreno_grama", "grama"))
BLOCO_T = ("    {nome}\n    {{\n        type externalCoupledTemperature;\n"
           "        outputTemperature wall;\n        htcRefTemperature cell;\n"
           "        value uniform {valor};\n    }}\n")
MEDIA = ("    media_{nome}\n    {{\n        type            surfaceFieldValue;\n"
         "        libs            ( fieldFunctionObjects );\n"
         "        regionType      patch;\n        name            {nome};\n"
         "        operation       areaAverage;\n"
         "        fields          ( qr wallHeatFlux T );\n"
         "        writeControl    writeTime;\n        writeFields     false;\n    }}\n")


def parametros():
    with open(os.path.join(RAIZ, "geometria", "parametros.json")) as arquivo:
        p = json.load(arquivo)["parametros"]
    return p["rua_pista_m"]["valor"], p["calcada_m"]["valor"]


def dicionarios_de_faixas(xmin, xmax, pista, calcada):
    """O 0,001 m evita que o centro de face em 3,5 m caia nas duas faixas: o
    empate fica com a rua."""
    meia, e = pista / 2.0, 0.001
    x0, x1 = xmin - 1.0, xmax + 1.0
    cabeca = ("FoamFile\n{{\n    version 2.0;\n    format ascii;\n"
              "    class dictionary;\n    object {};\n}}\n"
              "// gerado por execucao/prepara_solo_cad.py\n")
    acoes = []
    for nome, caixas in (("set_rua_asfalto", [(-meia, meia)]),
                         ("set_calcada", [(-meia - calcada, -meia - e),
                                          (meia + e, meia + calcada)])):
        for k, (y0, y1) in enumerate(caixas):
            acao = "new" if k == 0 else "add"
            acoes.append("    {{ name {n}; type faceSet; action new; source patchToFace; "
                         "patch terreno_grama; }}".format(n="t_tmp"))
            acoes.append("    {{ name t_tmp; type faceSet; action subset; source boxToFace; "
                         "box ({:g} {:.6g} -0.1) ({:g} {:.6g} 0.1); }}".format(x0, y0, x1, y1))
            acoes.append("    {{ name {n}; type faceSet; action {a}; source faceToFace; "
                         "set t_tmp; }}".format(n=nome, a=acao))
    topo = cabeca.format("topoSetDict") + "actions\n(\n" + "\n".join(acoes) + "\n);\n"
    cria = cabeca.format("createPatchDict") + "pointSync false;\npatches\n(\n"
    for nome in ("rua_asfalto", "calcada"):
        cria += ("    {{\n        name {n};\n        patchInfo {{ type wall; "
                 "inGroups (wall); }}\n        constructFrom set;\n"
                 "        set set_{n};\n    }}\n").format(n=nome)
    return topo, cria + ");\n"


def roda(caso, *comando):
    with open(os.path.join(caso, "log." + comando[0]), "w") as log:
        subprocess.check_call(list(comando) + ["-case", caso], stdout=log,
                              stderr=subprocess.STDOUT)


def divide_faixas(caso):
    pm = os.path.join(caso, "constant", "polyMesh")
    xs = [p[0] for p in confere_malha.le_pontos(pm)]
    pista, calcada = parametros()
    topo, cria = dicionarios_de_faixas(min(xs), max(xs), pista, calcada)
    for nome, conteudo in (("topoSetDict.solo", topo), ("createPatchDict.solo", cria)):
        with open(os.path.join(caso, "system", nome), "w") as arquivo:
            arquivo.write(conteudo)
    roda(caso, "topoSet", "-dict", "system/topoSetDict.solo")
    roda(caso, "createPatch", "-dict", "system/createPatchDict.solo", "-overwrite")
    shutil.rmtree(os.path.join(pm, "sets"), ignore_errors=True)


def troca_bloco_t(caso, valor, garagens=()):
    caminho = os.path.join(caso, "0", "T")
    with open(caminho) as arquivo:
        texto = arquivo.read()
    antigo = ("    terreno_grama { type fixedValue; value uniform 293.15; }\n"
              "    rua_asfalto { type fixedValue; value uniform 293.15; }\n"
              "    \"(calcada|garagem_.*)\" { type fixedValue; value uniform 293.15; }\n")
    if texto.count(antigo) != 1:
        raise ValueError("bloco de T do chao nao reconhecido em 0/T")
    garagens = tuple(garagens)
    novo = "".join(BLOCO_T.format(nome=nome, valor=valor)
                   for nome in ("terreno_grama", "rua_asfalto", "calcada") + tuple(garagens))
    with open(caminho, "w") as arquivo:
        arquivo.write(texto.replace(antigo, novo))


def troca_radiacao(caso, catalogo, patches_material):
    caminho = os.path.join(caso, "constant", "boundaryRadiationProperties")
    with open(caminho) as arquivo:
        texto = arquivo.read()
    padrao = re.compile(
        r'"\(terreno_grama\|rua_asfalto\|calcada\|garagem_\.\*\)"\s*'
        r'\{\s*type opaqueDiffusive;\s*wallAbsorptionEmissionModel\s*'
        r'\{[^{}]*\}\s*\}', re.S)
    if len(padrao.findall(texto)) != 1:
        raise ValueError("bloco de radiacao do chao nao reconhecido")
    novo = ""
    for patch, material in patches_material:
        m = catalogo["materiais"][material]
        novo += ('{p}\n{{\n    type opaqueDiffusive;\n    wallAbsorptionEmissionModel\n'
                 '    {{ type multiBandAbsorption; emissivity ({e:g}); '
                 'absorptivity ({a:g}); }}\n}}\n').format(
                     p=patch, e=m["emissividade"], a=m["absortancia_solar"])
    texto = padrao.sub(novo.rstrip(), texto)
    with open(caminho, "w") as arquivo:
        arquivo.write(texto)


def troca_controle(caso, patches_material):
    caminho = os.path.join(caso, "system", "controlDict")
    with open(caminho) as arquivo:
        texto = arquivo.read()
    antigo = '        patches         ( "casa_.*" );\n'
    if texto.count(antigo) != 1:
        raise ValueError("qParede nao reconhecido no controlDict")
    texto = texto.replace(
        antigo, '        patches         ( "casa_.*" {} );\n'.format(
            " ".join(p for p, _ in patches_material)))
    extra = "".join(MEDIA.format(nome=n) for n, _ in patches_material)
    ancoras = ("    media_casa_A_parede_norte__cobertura\n",
               "    media_casa_A_parede_norte\n")
    encontradas = [a for a in ancoras if texto.count(a) == 1]
    if len(encontradas) != 1:
        raise ValueError("ancora das medias nao encontrada ou ambigua no controlDict")
    ancora = encontradas[0]
    texto = texto.replace(ancora, extra + ancora)
    with open(caminho, "w") as arquivo:
        arquivo.write(texto)


def aplica_opcoes_fisicas(caso, fracao_evaporativa_grama, absortancia_telhado):
    """Aplica hipoteses opt-in ao caso novo, depois de gerar o contrato.

    A fracao evaporativa remove a parcela indicada da radiacao solar absorvida
    pela grama como fluxo latente no balanco de zonas. A absortancia altera
    telhas e a laje exposta; nenhuma delas e medida deste quarteirao.
    """
    if not (0.0 <= fracao_evaporativa_grama <= 1.0):
        raise ValueError("fracao evaporativa fora de [0, 1]")
    if absortancia_telhado is not None and not (0.0 < absortancia_telhado <= 1.0):
        raise ValueError("absortancia do telhado fora de (0, 1]")
    if fracao_evaporativa_grama:
        caminho = os.path.join(caso, "caso_quadrantes.json")
        with open(caminho) as arquivo:
            contrato = json.load(arquivo)
        for casa in contrato["casas"]:
            if casa["nome"] != "solo":
                continue
            for zona in casa["zonas"]:
                if zona.get("material") == "grama":
                    zona["componentes"][0]["fracao_evaporativa_solar"] = (
                        fracao_evaporativa_grama)
        with open(caminho, "w") as arquivo:
            json.dump(contrato, arquivo, indent=2, sort_keys=True)
            arquivo.write("\n")
    if absortancia_telhado is not None:
        caminho = os.path.join(caso, "constant", "boundaryRadiationProperties")
        with open(caminho) as arquivo:
            texto = arquivo.read()
        padrao = re.compile(
            r'((?:"casa_\.\*(?:telhado|laje_cobertura)\.\*"|'
            r'"casa_\.\*laje_cobertura\.\*")[\s\S]*?absorptivity \()0\.60(\);)')
        texto, n = padrao.subn(r"\g<1>{:g}\g<2>".format(absortancia_telhado), texto)
        if n != 2:
            raise ValueError("esperava duas absortancias de cobertura, achei {}".format(n))
        with open(caminho, "w") as arquivo:
            arquivo.write(texto)


def prepara(origem, destino, temperatura_profunda, faixas=True,
            fracao_evaporativa_grama=0.0, absortancia_telhado=None):
    origem, destino = os.path.abspath(origem), os.path.abspath(destino)
    if os.path.exists(destino):
        raise ValueError("destino ja existe: " + destino)
    if any(n.startswith("processor") for n in os.listdir(origem)):
        raise ValueError("origem ja decomposta")
    catalogo = materiais.carrega()
    shutil.copytree(origem, destino)
    if faixas:
        divide_faixas(destino)
    garagens = sorted(nome for nome, _, n in confere_malha.le_boundary(
        os.path.join(destino, "constant", "polyMesh")) if nome.startswith("garagem_") and n)
    patches_material = MATERIAL_DO_PATCH + tuple((nome, "concreto") for nome in garagens)
    troca_bloco_t(destino, "{:.15g}".format(temperatura_profunda), garagens)
    troca_radiacao(destino, catalogo, patches_material)
    troca_controle(destino, patches_material)
    subprocess.check_call(
        [sys.executable, os.path.join(RAIZ, "termica", "adiciona_solo.py"), destino]
        + ["{}={}".format(p, m) for p, m in patches_material]
        + ["--temperatura-profunda", repr(temperatura_profunda)])
    aplica_opcoes_fisicas(destino, fracao_evaporativa_grama, absortancia_telhado)
    subprocess.check_call([
        sys.executable, os.path.join(RAIZ, "verificacao", "termica", "gera_contrato_cpp.py"),
        destino])
    areas = adiciona_solo.areas_dos_patches(destino, [p for p, _ in patches_material])
    total = sum(areas.values())
    manifesto = {
        "versao": 1, "origem": origem,
        "temperatura_profunda_K": temperatura_profunda,
        "catalogo": catalogo["versao"],
        "patches": {p: {"material": m, "area_m2": areas[p]} for p, m in patches_material},
        "area_total_m2": total,
        "faixas_de_rua_e_calcada": faixas,
        "fracao_evaporativa_solar_grama": fracao_evaporativa_grama,
        "absortancia_telhado": absortancia_telhado,
        "limitacao": "faixas retas; garagem acoplada como concreto/calcada",
    }
    with open(os.path.join(destino, "solo_cad.json"), "x") as arquivo:
        json.dump(manifesto, arquivo, indent=2, sort_keys=True)
        arquivo.write("\n")
    print(json.dumps(manifesto["patches"], sort_keys=True))
    print("Preparado: " + destino)


def main():
    analisador = argparse.ArgumentParser(description=__doc__)
    analisador.add_argument("origem")
    analisador.add_argument("destino")
    analisador.add_argument("--temperatura-profunda", type=float, default=293.15)
    analisador.add_argument("--sem-faixas", action="store_true")
    analisador.add_argument("--fracao-evaporativa-grama", type=float, default=0.0,
                            help="HIPOTESE opt-in: parcela [0,1] da radiacao solar da grama como latente")
    analisador.add_argument("--absortancia-telhado", type=float,
                            help="HIPOTESE opt-in: absortancia de telha e laje de cobertura")
    args = analisador.parse_args()
    prepara(args.origem, args.destino, args.temperatura_profunda, not args.sem_faixas,
            args.fracao_evaporativa_grama, args.absortancia_telhado)


if __name__ == "__main__":
    main()
