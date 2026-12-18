#!/usr/bin/env python3
"""Prepara casos externos termicos permanente ou transiente (D71-D78).

O script copia somente a malha de um caso E4 existente, separa paredes e
telhados por orientacao e escreve campos/dicionarios termicos. As propriedades
meteorologicas e de superficie continuam hipoteses do piloto D69.

Uso:
  python3 termica/prepara_caso_externo.py BASE DESTINO [--iteracoes 300]
      [--frequencia-acoplamento 20]
  python3 termica/prepara_caso_externo.py BASE DESTINO --transiente
      --duracao-s 3600 --delta-t-s 0.1 [--intervalo-sol-s 300]
      [--janelas-reais]

Requer ambiente OpenFOAM v2606 ativo para executar topoSet/createPatch.
Python 3.6, somente biblioteca padrao.
"""
import argparse
import json
import math
import os
import shutil
import subprocess
import sys


RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
CASAS = ("A", "B", "C", "D")
ORIENTACOES = ("norte", "sul", "leste", "oeste")
# Hipotese herdada do acoplador externo historico; permanece explicitamente
# registrada no contrato ate haver serie meteorologica validada.
TEMPERATURA_CEU_PADRAO_K = 298.15
sys.path.insert(0, os.path.join(RAIZ, "geometria"))
import gera_geometria as gg  # noqa: E402
import gera_janelas_piloto as janelas  # noqa: E402
import acopla_externo_interno as acopla  # noqa: E402
import configuracao_aberturas as configuracao_aberturas  # noqa: E402
CASAS_INFO = gg.le_casas()


def partes_cobertura(casa):
    if CASAS_INFO[casa].get("cobertura", "telhado_2_aguas") == "laje_exposta":
        return ("laje_cobertura",)
    return ("telhado_leste", "telhado_oeste")


def nome_patch_parede(casa, orientacao, zona=None):
    nome = "casa_{}_parede_{}".format(casa, orientacao)
    if casa == "C":
        if zona not in ("terreo", "superior"):
            raise ValueError("zona ausente para parede da casa C")
        nome += "_" + zona
    return nome


def grava(caminho, texto):
    diretorio = os.path.dirname(caminho)
    if diretorio and not os.path.isdir(diretorio):
        os.makedirs(diretorio)
    with open(caminho, "w") as f:
        f.write(texto)


def cabecalho(classe, objeto, local=None):
    linhas = [
        "FoamFile", "{", "    version 2.0;", "    format ascii;",
        "    class {};".format(classe)
    ]
    if local is not None:
        linhas.append("    location \"{}\";".format(local))
    linhas += ["    object {};".format(objeto), "}", ""]
    return "\n".join(linhas)


def valores_iniciais_zona(janelas_reais=False):
    caminho = os.path.join(RAIZ, "termica", "resultado_permanente_15h.json")
    with open(caminho) as f:
        resultado = json.load(f)
    saida = {}
    for casa in resultado["casas"]:
        contrato = None
        with open(os.path.join(RAIZ, "termica", "caso_permanente_15h.json")) as f:
            caso = json.load(f)
        for c in caso["casas"]:
            if c["nome"] == casa["nome"]:
                contrato = c
                break
        if "zonas" in casa:
            zonas_contrato = {z["nome"]: z for z in contrato["zonas"]}
            entrada = {}
            for zona in casa["zonas"]:
                por_nome = {s["nome"]: s for s in zona["superficies"]}
                comp = {s["nome"]: s for s in
                        zonas_contrato[zona["nome"]]["componentes"]}
                entrada_zona = {}
                for ori in ORIENTACOES:
                    nomes = ("parede_" + ori, "janela_" + ori)
                    area = sum(comp[n]["area_m2"] for n in nomes)
                    temp = sum(comp[n]["area_m2"] *
                               por_nome[n]["temperatura_face_externa_K"]
                               for n in nomes) / area
                    entrada_zona["parede_" + ori] = temp
                    if janelas_reais:
                        for nome in nomes:
                            entrada_zona[nome] = por_nome[nome][
                                "temperatura_face_externa_K"]
                if zona["nome"] == "superior":
                    for parte in partes_cobertura(casa["nome"]):
                        entrada_zona[parte] = por_nome[parte][
                            "temperatura_face_externa_K"]
                entrada[zona["nome"]] = entrada_zona
            saida[casa["nome"]] = entrada
        else:
            por_nome = {s["nome"]: s for s in casa["superficies"]}
            comp = {s["nome"]: s for s in contrato["componentes"]}
            entrada = {}
            for ori in ORIENTACOES:
                nomes = ("parede_" + ori, "janela_" + ori)
                area = sum(comp[n]["area_m2"] for n in nomes)
                temp = sum(comp[n]["area_m2"] *
                           por_nome[n]["temperatura_face_externa_K"]
                           for n in nomes) / area
                entrada["parede_" + ori] = temp
                if janelas_reais:
                    for nome in nomes:
                        entrada[nome] = por_nome[nome][
                            "temperatura_face_externa_K"]
            for parte in partes_cobertura(casa["nome"]):
                entrada[parte] = por_nome[parte]["temperatura_face_externa_K"]
            saida[casa["nome"]] = entrada
    return saida


def escreve_topologia(destino, janelas_reais=False, janelas_individuais=False,
                      janelas_abertas=()):
    normais_paredes = {
        "norte": "(0 -1 0)", "sul": "(0 1 0)",
        "leste": "(-1 0 0)", "oeste": "(1 0 0)"
    }
    # Normais da fronteira do fluido apontam para dentro da casa.
    incl = 0.30
    inv = 1.0 / math.sqrt(1.0 + incl * incl)
    normais_telhado = {
        "telhado_leste": "({:.10g} 0 {:.10g})".format(-incl * inv, -inv),
        "telhado_oeste": "({:.10g} 0 {:.10g})".format(incl * inv, -inv)
    }
    acoes = []
    patches = []
    for casa in CASAS:
        for ori in ORIENTACOES:
            if casa == "C":
                for zona, caixa in (
                        ("terreo", "(-1e6 -1e6 -1e6) (1e6 1e6 2.999999999)"),
                        ("superior", "(-1e6 -1e6 3) (1e6 1e6 1e6)")):
                    nome = nome_patch_parede(casa, ori, zona)
                    acoes.append("""    {{\n        name {nome}; type faceSet; action new;\n        source patchToFace; patch casa_{casa}_paredes;\n    }}\n    {{\n        name {nome}; type faceSet; action subset;\n        source normalToFace; normal {normal}; cos 0.02;\n    }}\n    {{\n        name {nome}; type faceSet; action subset;\n        source boxToFace; box {caixa};\n    }}""".format(nome=nome, casa=casa,
                   normal=normais_paredes[ori], caixa=caixa))
                    patches.append(nome)
                continue
            nome = nome_patch_parede(casa, ori)
            acoes.append("""    {{\n        name {nome}; type faceSet; action new;\n        source patchToFace; patch casa_{casa}_paredes;\n    }}\n    {{\n        name {nome}; type faceSet; action subset;\n        source normalToFace; normal {normal}; cos 0.02;\n    }}""".format(nome=nome, casa=casa, normal=normais_paredes[ori]))
            patches.append(nome)
        for ori in partes_cobertura(casa):
            if ori == "laje_cobertura":
                nome = "casa_{}_{}".format(casa, ori)
                acoes.append("""    {{
        name {nome}; type faceSet; action new;
        source patchToFace; patch {nome};
    }}""".format(nome=nome))
                patches.append(nome)
                continue
            nome = "casa_{}_{}".format(casa, ori)
            acoes.append("""    {{\n        name {nome}; type faceSet; action new;\n        source patchToFace; patch casa_{casa}_telhado;\n    }}\n    {{\n        name {nome}; type faceSet; action subset;\n        source normalToFace; normal {normal}; cos 0.02;\n    }}""".format(nome=nome, casa=casa, normal=normais_telhado[ori]))
            patches.append(nome)
    topo = cabecalho("dictionary", "topoSetDict") + "actions\n(\n" + "\n".join(acoes) + "\n);\n"
    cria = cabecalho("dictionary", "createPatchDict") + "pointSync false;\npatches\n(\n"
    for nome in patches:
        cria += """    {\n        name %s;\n        patchInfo { type wall; inGroups (casasCoupled wall); }\n        constructFrom set;\n        set %s;\n    }\n""" % (nome, nome)
    cria += ");\n"
    grava(os.path.join(destino, "system", "topoSetDict"), topo)
    grava(os.path.join(destino, "system", "createPatchDict"), cria)
    abertas = set(janelas_abertas)
    alteracoes_janelas = ""
    if janelas_reais:
        for nome in sorted(janelas.janelas(
                janelas.configura(), individuais=janelas_individuais)):
            if nome in abertas:
                tipo = "patch"
                grupos = "(janelasAbertas)"
            else:
                tipo = "wall"
                grupos = "(casasCoupled wall)"
            alteracoes_janelas += """
    %s
    {
        type %s;
        inGroups %s;
    }
""" % (nome, tipo, grupos)
    grava(os.path.join(destino, "system", "changeDictionaryDict"),
          cabecalho("dictionary", "changeDictionaryDict", "system") + """
boundary
{
    casa_D_laje_cobertura
    {
        type wall;
        inGroups (casasCoupled wall);
    }
%s}
""" % alteracoes_janelas)
    subprocess.check_call(["topoSet", "-case", destino])
    subprocess.check_call(["createPatch", "-case", destino, "-overwrite"])
    subprocess.check_call(["changeDictionary", "-case", destino, "-constant"])


def escreve_constantes(destino, transiente=False, intervalo_sol_s=300.0,
                       janelas_reais=False, hora_local_h=None):
    grava(os.path.join(destino, "constant", "g"), cabecalho(
        "uniformDimensionedVectorField", "g", "constant") +
        "dimensions [0 1 -2 0 0 0 0];\nvalue (0 0 -9.81);\n")
    grava(os.path.join(destino, "constant", "thermophysicalProperties"), cabecalho(
        "dictionary", "thermophysicalProperties", "constant") + """
thermoType
{
    type heRhoThermo; mixture pureMixture; transport const;
    thermo hConst; equationOfState perfectGas; specie specie;
    energy sensibleEnthalpy;
}
pRef 101325;
mixture
{
    specie { molWeight 28.966; }
    thermodynamics { Cp 1006.43; Hf 0; }
    transport { mu 1.846e-05; Pr 0.706414; }
}
""")
    grava(os.path.join(destino, "constant", "turbulenceProperties"), cabecalho(
        "dictionary", "turbulenceProperties", "constant") + """
simulationType RAS;
RAS
{
    RASModel kEpsilon; turbulence on; printCoeffs on;
    kEpsilonCoeffs { Cmu 0.09; C1 1.44; C2 1.92; sigmaEps 1.1111; }
}
""")
    grava(os.path.join(destino, "constant", "radiationProperties"), cabecalho(
        "dictionary", "radiationProperties", "constant") + """
radiation on;
radiationModel solarLoad;
solarLoadCoeffs
{
    sunDirectionModel constant;
    localStandardMeridian -3;
    startDay 15;
    startTime 15;
    longitude -43.19056;
    latitude -22.98833;
    gridUp (0 0 1);
    gridEast (1 0 0);

    sunLoadModel fairWeather;
    skyCloudCoverFraction 0;
    groundReflectivity 0.20;
    A 1230;
    B 0.142064516129;
    C 0.058064516129;

    spectralDistribution (1);
    solidCoupled false;
    wallCoupled true;
    useReflectedRays true;
    reflecting { nPhi 6; nTheta 6; }
    absorptionEmissionModel none;
    scatterModel none;
    sootModel none;
}
solverFreq 1;
absorptionEmissionModel none;
scatterModel none;
sootModel none;
""")
    if transiente:
        caminho = os.path.join(destino, "constant", "radiationProperties")
        with open(caminho) as f:
            texto = f.read()
        texto = texto.replace(
            "sunDirectionModel constant;",
            "sunDirectionModel tracking;\n"
            "    sunTrackingUpdateInterval {:.10g};".format(
                intervalo_sol_s))
        with open(caminho, "w") as f:
            f.write(texto)
    if hora_local_h is not None:
        caminho = os.path.join(destino, "constant", "radiationProperties")
        with open(caminho) as f:
            texto = f.read()
        if "startTime 15;" not in texto:
            raise ValueError("horario solar inicial nao encontrado")
        grava(caminho, texto.replace(
            "startTime 15;", "startTime {};".format(hora_local_h)))
    radiacao = cabecalho(
        "dictionary", "boundaryRadiationProperties", "constant") + """
".*"
{
    type transparent;
    wallAbsorptionEmissionModel
    { type multiBandAbsorption; emissivity (0); absorptivity (0); }
}
"casa_.*parede.*"
{
    type opaqueDiffusive;
    wallAbsorptionEmissionModel
    { type multiBandAbsorption; emissivity (0.90); absorptivity (0.50); }
}
"casa_.*telhado.*"
{
    type opaqueDiffusive;
    wallAbsorptionEmissionModel
    { type multiBandAbsorption; emissivity (0.90); absorptivity (0.60); }
}
"casa_.*laje_cobertura.*"
{
    type opaqueDiffusive;
    wallAbsorptionEmissionModel
    { type multiBandAbsorption; emissivity (0.90); absorptivity (0.60); }
}
"(terreno_grama|rua_asfalto|calcada|garagem_.*)"
{
    type opaqueDiffusive;
    wallAbsorptionEmissionModel
    { type multiBandAbsorption; emissivity (0.90); absorptivity (0.60); }
}
"""
    if janelas_reais:
        with open(os.path.join(RAIZ, "termica", "parametros_zona.json")) as f:
            vidro = json.load(f)["elementos"]["janela"]
        absorcao = vidro["absortancia_solar_externa"]
        if not 0.0 < absorcao <= 1.0:
            raise ValueError("absortancia solar de janela deve estar em (0, 1]")
        radiacao += """
"casa_.*_janela_.*"
{
    type opaqueDiffusive;
    wallAbsorptionEmissionModel
    { type multiBandAbsorption; emissivity (%s); absorptivity (%s); }
}
""" % (vidro["emissividade_externa"], absorcao)
    grava(os.path.join(destino, "constant", "boundaryRadiationProperties"), radiacao)


def campo(nome, dimensoes, interno, fronteira):
    return (cabecalho("volScalarField" if nome != "U" else "volVectorField", nome, "0") +
            "dimensions {};\ninternalField uniform {};\nboundaryField\n{{\n{}\n}}\n".format(
                dimensoes, interno, fronteira))


def escreve_campos(destino, temps, temperatura_ar_externo_K, janelas_reais=False,
                   janelas_individuais=False, janelas_abertas=()):
    paredes = []
    for casa in CASAS:
        if casa == "C":
            for zona in ("terreo", "superior"):
                for ori in ORIENTACOES:
                    paredes.append((nome_patch_parede(casa, ori, zona),
                                     temps[casa][zona]["parede_" + ori]))
                    if janelas_reais:
                        base = acopla.nome_patch_janela(casa, ori, zona)
                        nomes = ([base + "_1", base + "_2"] if janelas_individuais
                                 else [base])
                        paredes.extend((nome, temps[casa][zona]["janela_" + ori])
                                       for nome in nomes)
        else:
            for ori in ORIENTACOES:
                paredes.append((nome_patch_parede(casa, ori),
                                 temps[casa]["parede_" + ori]))
                if janelas_reais:
                    base = acopla.nome_patch_janela(casa, ori)
                    nomes = ([base + "_1", base + "_2"] if janelas_individuais
                             else [base])
                    paredes.extend((nome, temps[casa]["janela_" + ori])
                                   for nome in nomes)
        for ori in partes_cobertura(casa):
            valor = temps[casa]["superior"][ori] if casa == "C" else temps[casa][ori]
            paredes.append(("casa_{}_{}".format(casa, ori), valor))
    t_casas = "\n".join("""    %s
    {
        type externalCoupledTemperature;
        outputTemperature wall;
        htcRefTemperature cell;
        value uniform %.10g;
    }""" % x for x in paredes)
    t_abertas = "".join("""    {0}
    {{
        type externalCoupled;
        refValue uniform __T_AR__; refGradient uniform 0; valueFraction uniform 0;
        value uniform __T_AR__;
    }}
""".format(nome) for nome in sorted(janelas_abertas))
    t_bc = """    sul { type fixedValue; value uniform __T_AR__; }
    norte { type inletOutlet; inletValue uniform __T_AR__; value uniform __T_AR__; }
    topo { type inletOutlet; inletValue uniform __T_AR__; value uniform __T_AR__; }
    "(oeste|leste)" { type symmetry; }
    terreno_grama { type fixedValue; value uniform 303.15; }
    rua_asfalto { type fixedValue; value uniform 323.15; }
    "(calcada|garagem_.*)" { type fixedValue; value uniform 315.15; }
%s
%s
    "(casa_.*_paredes|casa_.*_telhado|casa_.*_laje_cobertura)" { type zeroGradient; }
""" % (t_casas, t_abertas)
    t_ar_texto = "{:.10g}".format(temperatura_ar_externo_K)
    t_bc = t_bc.replace("__T_AR__", t_ar_texto)
    grava(os.path.join(destino, "0", "T"), campo(
        "T", "[0 0 0 1 0 0 0]", t_ar_texto, t_bc))

    u_abertas = "".join("""    {0}
    {{
        type externalCoupled;
        refValue uniform (0 0 0); refGradient uniform (0 0 0); valueFraction uniform 1;
        value uniform (0 0 0);
    }}
""".format(nome) for nome in sorted(janelas_abertas))
    u_bc = """    sul
    {
        type atmBoundaryLayerInletVelocity;
        kappa 0.4; Cmu 0.09; flowDir (0 1 0); zDir (0 0 1);
        Uref 0.5; Zref 10; z0 uniform 0.01; d uniform 0;
        value uniform (0 0 0);
    }
    norte { type inletOutlet; inletValue uniform (0 0 0); value uniform (0 0 0); }
    topo { type fixedShearStress; tau (0 0.00083803 0); value uniform (0 0 0); }
    "(oeste|leste)" { type symmetry; }
    "(terreno_grama|rua_asfalto|calcada|garagem_.*|casa_.*)" { type noSlip; }
%s
""" % u_abertas
    grava(os.path.join(destino, "0", "U"), campo("U", "[0 1 -1 0 0 0 0]", "(0 0.5 0)", u_bc))

    k_bc = """    sul
    {
        type atmBoundaryLayerInletK;
        kappa 0.4; Cmu 0.09; flowDir (0 1 0); zDir (0 0 1);
        Uref 0.5; Zref 10; z0 uniform 0.01; d uniform 0;
        value uniform 0;
    }
    norte { type inletOutlet; inletValue uniform 0.00279344; value uniform 0.00279344; }
    topo { type zeroGradient; }
    "(oeste|leste)" { type symmetry; }
    "(terreno_grama|rua_asfalto|calcada|garagem_.*|casa_.*)"
    { type kqRWallFunction; value uniform 0.00279344; }
%s
""" % "".join("""    {0} {{ type inletOutlet; inletValue uniform 0.00279344; value uniform 0.00279344; }}
""".format(nome) for nome in sorted(janelas_abertas))
    grava(os.path.join(destino, "0", "k"), campo("k", "[0 2 -2 0 0 0 0]", "0.00279344", k_bc))

    eps_bc = """    sul
    {
        type atmBoundaryLayerInletEpsilon;
        kappa 0.4; Cmu 0.09; flowDir (0 1 0); zDir (0 0 1);
        Uref 0.5; Zref 10; z0 uniform 0.01; d uniform 0;
        value uniform 0;
    }
    norte { type inletOutlet; inletValue uniform 2.43e-5; value uniform 2.43e-5; }
    topo { type zeroGradient; }
    "(oeste|leste)" { type symmetry; }
    "(terreno_grama|rua_asfalto|calcada|garagem_.*|casa_.*)"
    { type epsilonWallFunction; Cmu 0.09; kappa 0.4; value uniform 2.43e-5; }
%s
""" % "".join("""    {0} {{ type inletOutlet; inletValue uniform 2.43e-5; value uniform 2.43e-5; }}
""".format(nome) for nome in sorted(janelas_abertas))
    grava(os.path.join(destino, "0", "epsilon"), campo("epsilon", "[0 2 -3 0 0 0 0]", "2.43e-5", eps_bc))

    nut_bc = """    "(sul|norte|topo)" { type calculated; value uniform 0; }
    "(oeste|leste)" { type symmetry; }
    terreno_grama
    { type atmNutkWallFunction; kappa 0.4; Cmu 0.09; z0 uniform 0.01; value uniform 0; }
    "(rua_asfalto|calcada|garagem_.*|casa_.*)"
    { type nutkWallFunction; value uniform 0; }
%s
""" % "".join("""    {0} {{ type calculated; value uniform 0; }}
""".format(nome) for nome in sorted(janelas_abertas))
    grava(os.path.join(destino, "0", "nut"), campo("nut", "[0 2 -1 0 0 0 0]", "0", nut_bc))

    alphat_bc = """    "(sul|norte|topo)" { type calculated; value uniform 0; }
    "(oeste|leste)" { type symmetry; }
    "(terreno_grama|rua_asfalto|calcada|garagem_.*|casa_.*)"
    { type compressible::alphatWallFunction; Prt 0.85; value uniform 0; }
%s
""" % "".join("""    {0} {{ type calculated; value uniform 0; }}
""".format(nome) for nome in sorted(janelas_abertas))
    grava(os.path.join(destino, "0", "alphat"), campo("alphat", "[1 -1 -1 0 0 0 0]", "0", alphat_bc))

    p_abertas = "".join("""    {0}
    {{
        type externalCoupled;
        refValue uniform 101325; refGradient uniform 0; valueFraction uniform 0;
        value uniform 101325;
    }}
""".format(nome) for nome in sorted(janelas_abertas))
    p_bc = """    \"(oeste|leste)\" { type symmetry; }
    \"(sul|norte|topo|terreno_grama|rua_asfalto|calcada|garagem_.*|casa_.*)\"
    { type calculated; value uniform 101325; }
%s""" % p_abertas
    grava(os.path.join(destino, "0", "p"), campo("p", "[1 -1 -2 0 0 0 0]", "101325", p_bc))
    prgh_bc = """    norte { type prghPressure; p uniform 101325; value uniform 101325; }
    "(sul|topo|terreno_grama|rua_asfalto|calcada|garagem_.*|casa_.*)"
    { type fixedFluxPressure; value uniform 101325; }
    "(oeste|leste)" { type symmetry; }
%s
""" % "".join("""    {0} {{ type fixedFluxPressure; value uniform 101325; }}
""".format(nome) for nome in sorted(janelas_abertas))
    grava(os.path.join(destino, "0", "p_rgh"), campo("p_rgh", "[1 -1 -2 0 0 0 0]", "101325", prgh_bc))


def escreve_sistema(destino, duracao, frequencia_acoplamento,
                    transiente=False, delta_t_s=1.0, janelas_reais=False,
                    janelas_abertas=()):
    grava(os.path.join(destino, "system", "setExprFieldsDict"), cabecalho(
        "dictionary", "setExprFieldsDict", "system") + r"""
expressions
(
    U
    {
        field U; dimensions [0 1 -1 0 0 0 0]; keepPatches true;
        expression
        #{ vector(0, 1, 0) * (0.0289487767895 / 0.4) * log((pos().z() + 0.01) / 0.01) #};
    }
    k
    {
        field k; dimensions [0 2 -2 0 0 0 0]; keepPatches true;
        expression #{ 0.00279343892536 + 0 * pos().z() #};
    }
    epsilon
    {
        field epsilon; dimensions [0 2 -3 0 0 0 0]; keepPatches true;
        expression #{ 2.42599918826e-5 / (0.4 * (pos().z() + 0.01)) #};
    }
);
""")
    esquema_tempo = "Euler" if transiente else "steadyState"
    fv_schemes = cabecalho(
        "dictionary", "fvSchemes", "system") + """
ddtSchemes { default steadyState; }
gradSchemes { default Gauss linear; grad(U) cellLimited Gauss linear 1; }
divSchemes
{
    default none;
    div(phi,U) bounded Gauss linearUpwind grad(U);
    energy bounded Gauss upwind;
    div(phi,h) $energy;
    div(phi,K) $energy;
    turbulence bounded Gauss limitedLinear 1;
    div(phi,k) $turbulence;
    div(phi,epsilon) $turbulence;
    div(((rho*nuEff)*dev2(T(grad(U))))) Gauss linear;
}
laplacianSchemes { default Gauss linear corrected; }
interpolationSchemes { default linear; }
snGradSchemes { default corrected; }
fluxRequired { default no; p_rgh; }
wallDist { method meshWave; }
"""
    fv_schemes = fv_schemes.replace(
        "ddtSchemes { default steadyState; }",
        "ddtSchemes { default %s; }" % esquema_tempo)
    grava(os.path.join(destino, "system", "fvSchemes"), fv_schemes)
    controle_solver = (
        "PIMPLE { momentumPredictor yes; nOuterCorrectors 1; "
        "nCorrectors 2; nNonOrthogonalCorrectors 1; pRefCell 0; "
        "pRefValue 0; }"
        if transiente else
        "SIMPLE { momentumPredictor no; nNonOrthogonalCorrectors 1; "
        "pRefCell 0; pRefValue 0; }")
    fv_solution = cabecalho("dictionary", "fvSolution", "system") + """
solvers
{
    rho { solver diagonal; }
    rhoFinal { $rho; }
    p_rgh
    { solver GAMG; tolerance 1e-7; relTol 0.02; smoother GaussSeidel; }
    p_rghFinal { $p_rgh; relTol 0; }
    "(U|h|k|epsilon)"
    { solver PBiCGStab; preconditioner DILU; tolerance 1e-7; relTol 0.05; }
    "(U|h|k|epsilon)Final"
    { solver PBiCGStab; preconditioner DILU; tolerance 1e-7; relTol 0; }
}
SIMPLE { momentumPredictor no; nNonOrthogonalCorrectors 1; pRefCell 0; pRefValue 0; }
relaxationFactors
{
    fields { rho 1; p_rgh 0.5; }
    equations { U 0.3; h 0.3; k 0.5; epsilon 0.5; }
}
"""
    fv_solution = fv_solution.replace(
        "SIMPLE { momentumPredictor no; nNonOrthogonalCorrectors 1; "
        "pRefCell 0; pRefValue 0; }", controle_solver)
    grava(os.path.join(destino, "system", "fvSolution"), fv_solution)
    grava(os.path.join(destino, "system", "decomposeParDict"), cabecalho(
        "dictionary", "decomposeParDict", "system") +
        "numberOfSubdomains 8;\nmethod scotch;\n")

    funcoes = """    qParede
    {
        type wallHeatFlux; libs (fieldFunctionObjects); model wall;
        patches (casasCoupled); writeControl writeTime; writeFields true;
    }
    acoplamentoCasas
    {
        type externalCoupled;
        libs (fieldFunctionObjects);
        commsDir "<case>/comms";
        initByExternal false;
        regions
        {
            region0
            {
                casasCoupled
                {
                    writeFields (T qr);
                    readFields (T);
                }
__JANELAS_ABERTAS__
            }
        }
        waitInterval 1;
        timeOut 300;
        statusDone done;
        calcFrequency __FREQUENCIA__;
        enabled true;
        log true;
        executeControl timeStep;
    }
"""
    funcoes = funcoes.replace("__FREQUENCIA__", str(frequencia_acoplamento))
    grupo_aberturas = ""
    if janelas_abertas:
        grupo_aberturas = """                janelasAbertas
                {
                    writeFields (p rho T U qr qprimaryRad_0);
                    readFields (p T U);
                }
"""
    funcoes = funcoes.replace("__JANELAS_ABERTAS__", grupo_aberturas)
    if janelas_reais:
        funcoes = funcoes.replace(
            "writeFields (T qr);",
            "writeFields (T qr qprimaryRad_0);")
    for casa in CASAS:
        patches_casa = []
        if casa == "C":
            for zona in ("terreo", "superior"):
                patches_casa += [nome_patch_parede(casa, x, zona)
                                  for x in ORIENTACOES]
        else:
            patches_casa += [nome_patch_parede(casa, x) for x in ORIENTACOES]
        patches_casa += ["casa_{}_{}".format(casa, x)
                         for x in partes_cobertura(casa)]
        for patch in patches_casa:
            funcoes += """    media_{patch}
    {{
        type surfaceFieldValue; libs (fieldFunctionObjects);
        regionType patch; name {patch}; operation areaAverage;
        fields (qr wallHeatFlux T); writeControl writeTime; writeFields false;
    }}
""".format(patch=patch)
    aplicativo = "buoyantPimpleFoam" if transiente else "buoyantSimpleFoam"
    delta_t = delta_t_s if transiente else 1.0
    frequencia_escrita = 1 if transiente else duracao
    controle = cabecalho("dictionary", "controlDict", "system") + """
libs (OpenFOAM fieldFunctionObjects);
application %s;
startFrom startTime;
startTime 0;
stopAt endTime;
endTime %.10g;
deltaT %.10g;
writeControl timeStep;
writeInterval %d;
writeFormat ascii;
writePrecision 10;
writeCompression off;
timeFormat general;
timePrecision 8;
runTimeModifiable true;
functions
{
%s}
""" % (aplicativo, duracao, delta_t, frequencia_escrita, funcoes)
    grava(os.path.join(destino, "system", "controlDict"), controle)


def aplica_transmissao_solar_janelas(componentes, catalogo):
    """Aplica o controle solar independente ao contrato por patch individual.

    ``fracao_solar_transmitida`` nao consulta estado/fracao_aberta: ar e
    radiacao sao fenomenos configurados separadamente.
    """
    por_patch = configuracao_aberturas.janelas_por_patch(catalogo)
    for componente in componentes:
        janela = por_patch.get(componente.get("patch_cfd"))
        if janela is None:
            continue
        componente["transmitancia_solar"] *= janela["fracao_solar_transmitida"]


def cria_contrato_janelas(destino, hora_local_h=None, janelas_individuais=False,
                          configuracao=None):
    if configuracao is None:
        configuracao = configuracao_aberturas.carrega_configuracao()
    with open(os.path.join(destino, "janelas.json")) as f:
        medidas = json.load(f)["patches"]
    with open(os.path.join(RAIZ, "termica", "caso_permanente_15h.json")) as f:
        contrato = json.load(f)
    contrato["temperatura_ceu_K"] = TEMPERATURA_CEU_PADRAO_K
    if hora_local_h is not None:
        contrato["instante"]["hora_local"] = "{:02d}:00:00".format(hora_local_h)
    pm = os.path.join(destino, "constant", "polyMesh")
    pontos = janelas.cm.le_pontos(pm)
    faces = janelas.cm.le_todas_as_faces(pm)
    limites = {nome: (inicio, quantidade) for nome, inicio, quantidade
               in janelas.cm.le_boundary(pm)}

    def area_patch(nome):
        inicio, quantidade = limites[nome]
        if quantidade <= 0:
            raise ValueError("patch sem faces: " + nome)
        return sum(janelas.cm.area_e_momento(pontos, face)[0]
                   for face in faces[inicio:inicio + quantidade])

    for casa in contrato["casas"]:
        zonas = casa.get("zonas")
        if zonas is None:
            zonas = [{"nome": None, "componentes": casa["componentes"]}]
        total = 0.0
        for zona in zonas:
            comp = {c["nome"]: c for c in zona["componentes"]}
            for ori in ORIENTACOES:
                patch = acopla.nome_patch_janela(casa["nome"], ori, zona["nome"])
                patches = ([patch + "_1", patch + "_2"] if janelas_individuais
                           else [patch])
                area = sum(area_patch(nome) for nome in patches)
                if any(abs(area_patch(nome) - medidas[nome]["area_malha_m2"]) > 1e-6
                       for nome in patches):
                    raise ValueError("area de janela mudou apos criar patches: " + patch)
                parede = comp["parede_" + ori]
                janela = comp["janela_" + ori]
                bruta = parede["area_m2"] + janela["area_m2"]
                if not 0.0 < area < bruta:
                    raise ValueError("area de janela invalida: " + patch)
                parede["area_m2"] = round(area_patch(
                    acopla.nome_patch_parede(casa["nome"], ori, zona["nome"])), 8)
                janela["area_m2"] = round(area, 8)
                if janelas_individuais:
                    indice = zona["componentes"].index(janela)
                    zona["componentes"].pop(indice)
                    for numero, nome in enumerate(patches):
                        parte = dict(janela)
                        parte["nome"] = janela["nome"] + "_" + str(numero + 1)
                        parte["area_m2"] = round(area_patch(nome), 8)
                        parte["patch_cfd"] = nome
                        janela_cfg = configuracao_aberturas.janelas_por_patch(
                            configuracao).get(nome)
                        parte["abertura_cfd_ativa"] = bool(
                            janela_cfg and janela_cfg["estado"] == "aberta" and
                            janela_cfg["fracao_aberta"] > 0.0)
                        zona["componentes"].insert(indice + numero, parte)
                total += area
            if janelas_individuais:
                aplica_transmissao_solar_janelas(zona["componentes"], configuracao)
        casa["area_janelas_total_m2"] = round(total, 8)
        casa["controle_geometrico"]["areas_recompostas_conferidas"] = False
        casa["controle_geometrico"]["fachadas"] = (
            "paredes e janelas medidas na malha; demais areas da geometria ideal")
        if casa["nome"] == "C":
            casa["controle_geometrico"]["janelas_por_zona_m2"] = {
                zona["nome"]: round(sum(
                    c["area_m2"] for c in zona["componentes"]
                    if c["tipo"] == "janela"), 8) for zona in zonas}
    contrato["janelas_reais"] = True
    contrato["fonte_janelas"] = "janelas.json e polyMesh deste caso"
    if janelas_individuais:
        contrato["transmissao_solar_janelas"] = (
            "fracao_solar_transmitida independente de estado/fracao_aberta")
    grava(os.path.join(destino, "caso_janelas.json"),
          json.dumps(contrato, indent=2, sort_keys=True) + "\n")


def prepara(base, destino, duracao, frequencia_acoplamento=20,
            transiente=False, delta_t_s=1.0, intervalo_sol_s=300.0,
            janelas_reais=False, hora_local_h=None, janelas_individuais=False,
            cenario_aberturas=None):
    if os.path.exists(destino):
        raise ValueError("destino ja existe: " + destino)
    if duracao <= 0.0:
        raise ValueError("duracao deve ser positiva")
    if janelas_reais and not transiente:
        raise ValueError("janelas reais requerem o piloto transiente")
    if janelas_individuais and not janelas_reais:
        raise ValueError("janelas individuais requerem --janelas-reais")
    if cenario_aberturas is not None and not janelas_individuais:
        raise ValueError("cenario de aberturas requer --janelas-individuais")
    if hora_local_h is not None and (not janelas_reais or
                                     not 0 <= hora_local_h < 24):
        raise ValueError("hora local requer janelas reais e valor entre 0 e 23")
    configuracao = (configuracao_aberturas.carrega_configuracao(cenario_aberturas)
                    if janelas_reais else None)
    if transiente:
        if delta_t_s <= 0.0:
            raise ValueError("delta_t_s deve ser positivo")
        n_passos = duracao / delta_t_s
        if abs(n_passos - round(n_passos)) > 1e-9:
            raise ValueError("duracao deve ser multiplo inteiro de delta_t_s")
        if intervalo_sol_s <= 0.0:
            raise ValueError("intervalo_sol_s deve ser positivo")
        frequencia_acoplamento = 1
    os.makedirs(os.path.join(destino, "constant"))
    os.makedirs(os.path.join(destino, "system"))
    shutil.copytree(os.path.join(base, "constant", "polyMesh"),
                    os.path.join(destino, "constant", "polyMesh"))
    # As ferramentas de malha tambem abrem o controlDict, ainda que nao usem
    # seus controles de tempo. O arquivo definitivo e escrito mais abaixo.
    grava(os.path.join(destino, "system", "controlDict"),
          cabecalho("dictionary", "controlDict", "system") +
          """application topoSet;
startFrom startTime;
startTime 0;
stopAt endTime;
endTime 1;
deltaT 1;
writeControl timeStep;
writeInterval 1;
purgeWrite 0;
writeFormat ascii;
writePrecision 8;
writeCompression off;
timeFormat general;
timePrecision 6;
runTimeModifiable true;
""")
    grava(os.path.join(destino, "system", "fvSchemes"),
          cabecalho("dictionary", "fvSchemes", "system") +
          """ddtSchemes { default steadyState; }
gradSchemes { default Gauss linear; }
divSchemes { default none; }
laplacianSchemes { default Gauss linear corrected; }
interpolationSchemes { default linear; }
snGradSchemes { default corrected; }
""")
    grava(os.path.join(destino, "system", "fvSolution"),
          cabecalho("dictionary", "fvSolution", "system") +
          "solvers {}\n")
    if janelas_reais:
        config_janelas = janelas.configura()
        grupos_janelas = janelas.janelas(config_janelas, janelas_individuais)
        pm = os.path.join(destino, "constant", "polyMesh")
        existentes = {nome for nome, inicio, quantidade in
                       janelas.cm.le_boundary(pm) if "_janela_" in nome}
        if existentes and existentes != set(grupos_janelas):
            if janelas_individuais:
                raise ValueError(
                    "janelas individuais exigem base sem patches de janela; "
                    "a base atual ja contem patches agrupados ou semanticos")
            raise ValueError("malha possui conjunto incompleto de patches de janela")
        if not existentes:
            janelas.escreve_dicionarios(destino, grupos_janelas)
            janelas.executa("topoSet", destino)
            janelas.executa("createPatch", destino, ("-overwrite",))
        janelas.resultado(destino, grupos_janelas, config_janelas)
    janelas_abertas = []
    if janelas_individuais:
        janelas_abertas = [dado["patch_cfd_individual"] for dado in
                           configuracao_aberturas.ativas(configuracao)
                           if dado["tipo"] == "janela"]
    escreve_topologia(destino, janelas_reais, janelas_individuais,
                      janelas_abertas)
    if janelas_reais:
        cria_contrato_janelas(destino, hora_local_h, janelas_individuais,
                              configuracao)
        with open(os.path.join(destino, "janelas.json")) as arq:
            areas_janelas = dict((nome, dado["area_malha_m2"])
                                 for nome, dado in json.load(arq)["patches"].items())
        grava(os.path.join(destino, "aberturas_cfd.json"), json.dumps({
            "versao": 1,
            "estado": ("patchs de massa e retorno p/T/rho preparados; "
                       "balanco sensivel por abertura pendente"),
            "janelas_abertas": configuracao_aberturas.manifesto_cfd(
                configuracao, areas_janelas),
            "aberturas_internas": configuracao_aberturas.arestas_internas(
                configuracao)}, indent=2, sort_keys=True) + "\n")
        grava(os.path.join(destino, "case.foam"), "")
    escreve_constantes(destino, transiente, intervalo_sol_s, janelas_reais,
                       hora_local_h)
    with open(os.path.join(RAIZ, "termica", "condicoes_teste_15h.json")) as f:
        condicoes_termicas = json.load(f)
    escreve_campos(destino, valores_iniciais_zona(janelas_reais),
                   condicoes_termicas["temperaturas"]["ar_externo_K"],
                   janelas_reais, janelas_individuais, janelas_abertas)
    escreve_sistema(destino, duracao, frequencia_acoplamento,
                    transiente, delta_t_s, janelas_reais, janelas_abertas)
    subprocess.check_call(["setExprFields", "-case", destino])
    with open(os.path.join(destino, "METADADOS.json"), "w") as f:
        json.dump({
            "gerado_por": "termica/prepara_caso_externo.py",
            "base": os.path.relpath(base, RAIZ),
            "decisao": "D71-D78; externalCoupled nativo por D72",
            "estado": ("piloto transiente com hipoteses; nao e validacao fisica"
                       if transiente else
                       "piloto permanente com hipoteses; nao e resultado fisico"),
            "solver": ("buoyantPimpleFoam" if transiente else
                       "buoyantSimpleFoam"),
            "duracao_s": duracao,
            "delta_t_s": delta_t_s if transiente else None,
            "frequencia_acoplamento": frequencia_acoplamento,
            "intervalo_sol_s": intervalo_sol_s if transiente else None,
            "janelas_reais": janelas_reais,
            "janelas_individuais": janelas_individuais,
            "janelas_abertas_cfd": janelas_abertas,
            "cenario_aberturas": (os.path.relpath(cenario_aberturas, RAIZ)
                                    if cenario_aberturas else None),
            "hora_local_h": 15 if hora_local_h is None else hora_local_h
        }, f, indent=2, sort_keys=True)
        f.write("\n")
    print("caso externo preparado em " + destino)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("base")
    parser.add_argument("destino")
    parser.add_argument("--iteracoes", type=int, default=300)
    parser.add_argument("--frequencia-acoplamento", type=int, default=20)
    parser.add_argument("--transiente", action="store_true")
    parser.add_argument("--duracao-s", type=float)
    parser.add_argument("--delta-t-s", type=float, default=1.0)
    parser.add_argument("--intervalo-sol-s", type=float, default=300.0)
    parser.add_argument("--janelas-reais", action="store_true")
    parser.add_argument("--janelas-individuais", action="store_true")
    parser.add_argument("--cenario-aberturas")
    parser.add_argument("--hora-local-h", type=int)
    args = parser.parse_args()
    duracao = args.duracao_s if args.transiente else args.iteracoes
    if duracao is None:
        parser.error("--transiente requer --duracao-s")
    prepara(os.path.abspath(args.base), os.path.abspath(args.destino),
            duracao, args.frequencia_acoplamento, args.transiente,
            args.delta_t_s, args.intervalo_sol_s, args.janelas_reais,
            args.hora_local_h, args.janelas_individuais,
            args.cenario_aberturas)
    return 0


if __name__ == "__main__":
    sys.exit(main())
