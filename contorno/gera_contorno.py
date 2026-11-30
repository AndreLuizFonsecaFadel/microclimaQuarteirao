#!/usr/bin/env python3
"""Gera os campos-base de contorno (Fase 5, D58) para cada cenario.

Python 3.6, so stdlib.

Fonte unica:
    fisica/perfil_referencia.json     flowDir, tensao do topo (gerado por fisica/perfil_vento.py)
    fisica/parametros_fisicos.json    Uref, Zref, z0, d, kappa, Cmu

Escreve em familias/quarteirao/cenarios/<E>/0.orig/{U,p,k,epsilon,nut,include/ABLConditions}.
Os nomes de patch sao regex: o mesmo texto vale para os seis cenarios (E0a e E0b so tem
terreno_grama; regex sem patch correspondente e inofensivo). Os tipos de contorno sao os
do teste de fumaca da Fase 4 (D57), que roda no v2606 sem bounding; a escolha dos
valores e minha (hipotese), ver D58.

Os internalField de U, k e epsilon sao valores-base; a preparacao da rodada aplica o
perfil de equilibrio da Fase 6 em 0/ com fisica/gera_campo_inicial.py. p e nut iniciam
em zero.

`oeste` e `leste` so aceitam `symmetry` de campo se o patch for de tipo symmetry:
isso e feito no Allmesh (system/changeDictionaryDict, malha/gera_malha.py).

Uso:
    python3 contorno/gera_contorno.py [E0a E0b E1 E2 E3 E4]    # padrao: os seis
    python3 contorno/gera_contorno.py --conferir               # nao escreve; sai 1 se defasou
"""
import json
import os
import sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
CENARIOS = ("E0a", "E0b", "E1", "E2", "E3", "E4")

PAREDES = '"(casa_.*|rua_asfalto|calcada|garagem_.*)"'

CABECALHO = """FoamFile
{{
    version     2.0;
    format      ascii;
    class       {};
    object      {};
}}

// Gerado por contorno/gera_contorno.py (D58) a partir de fisica/. Nao editar aqui.
// Valores-base; a rodada recebe o perfil interno da Fase 6 na preparacao.

"""


def carrega():
    with open(os.path.join(RAIZ, "fisica", "parametros_fisicos.json")) as f:
        par = {k: v["valor"] for k, v in json.load(f)["parametros"].items()}
    with open(os.path.join(RAIZ, "fisica", "perfil_referencia.json")) as f:
        perfil = json.load(f)
    return par, perfil


def g(x):
    return "{:g}".format(x)


def vetor(v):
    return "({} {} {})".format(g(v[0]), g(v[1]), g(v[2]))


def cab(classe, objeto, dim):
    return CABECALHO.format(classe, objeto) + "dimensions      {};\n".format(dim)


def texto_abl(par, perfil):
    return (
        "// Gerado por contorno/gera_contorno.py (D58) a partir de fisica/. Nao editar aqui.\n"
        "kappa                {kappa};\n"
        "Cmu                  {Cmu};\n"
        "flowDir              {flow};\n"
        "zDir                 (0 0 1);\n"
        "Uref                 {Uref};\n"
        "Zref                 {Zref};\n"
        "z0                   uniform {z0};\n"
        "d                    uniform {d};\n"
    ).format(kappa=g(par["kappa"]), Cmu=g(par["Cmu"]), flow=vetor(perfil["flowDir"]),
             Uref=g(par["Uref_m_s"]), Zref=g(par["Zref_m"]), z0=g(par["z0_m"]), d=g(par["d_m"]))


def texto_u(par, perfil):
    tau = [c * perfil["tensao_topo_sobre_rho_m2_s2"] for c in perfil["flowDir"]]
    return cab("volVectorField", "U", "[0 1 -1 0 0 0 0]") + (
        "internalField   uniform (0 0 0);\n\n"
        "boundaryField\n{{\n"
        "    sul\n    {{\n"
        "        type            atmBoundaryLayerInletVelocity;\n"
        "        #include        \"include/ABLConditions\"\n"
        "        value           uniform (0 0 0);\n    }}\n"
        "    norte\n    {{\n"
        "        type            inletOutlet;\n"
        "        inletValue      uniform (0 0 0);\n"
        "        value           $internalField;\n    }}\n"
        "    topo\n    {{\n"
        "        type            fixedShearStress;\n"
        "        tau             {tau};\n"
        "        value           uniform (0 0 0);\n    }}\n"
        "    \"(oeste|leste)\" {{ type symmetry; }}\n"
        "    terreno_grama {{ type noSlip; }}\n"
        "    {pa} {{ type noSlip; }}\n"
        "}}\n").format(tau=vetor([round(c, 6) for c in tau]), pa=PAREDES)


def texto_p():
    return cab("volScalarField", "p", "[0 2 -2 0 0 0 0]") + (
        "internalField   uniform 0;\n\n"
        "boundaryField\n{{\n"
        "    sul     {{ type zeroGradient; }}\n"
        "    norte   {{ type uniformFixedValue; uniformValue constant 0; }}\n"
        "    topo    {{ type zeroGradient; }}\n"
        "    \"(oeste|leste)\" {{ type symmetry; }}\n"
        "    terreno_grama {{ type zeroGradient; }}\n"
        "    {pa} {{ type zeroGradient; }}\n"
        "}}\n").format(pa=PAREDES)


def texto_k():
    return cab("volScalarField", "k", "[0 2 -2 0 0 0 0]") + (
        "internalField   uniform 0.1;\n\n"
        "boundaryField\n{{\n"
        "    sul\n    {{\n"
        "        type            atmBoundaryLayerInletK;\n"
        "        #include        \"include/ABLConditions\"\n"
        "        value           uniform 0;\n    }}\n"
        "    norte   {{ type inletOutlet; inletValue uniform 0.1; value $internalField; }}\n"
        "    topo    {{ type zeroGradient; }}\n"
        "    \"(oeste|leste)\" {{ type symmetry; }}\n"
        "    terreno_grama {{ type kqRWallFunction; value uniform 0; }}\n"
        "    {pa} {{ type kqRWallFunction; value uniform 0; }}\n"
        "}}\n").format(pa=PAREDES)


def texto_epsilon(par):
    parede = "type epsilonWallFunction; Cmu {}; kappa {}; value uniform 0.001;".format(g(par["Cmu"]), g(par["kappa"]))
    return cab("volScalarField", "epsilon", "[0 2 -3 0 0 0 0]") + (
        "internalField   uniform 0.001;\n\n"
        "boundaryField\n{{\n"
        "    sul\n    {{\n"
        "        type            atmBoundaryLayerInletEpsilon;\n"
        "        #include        \"include/ABLConditions\"\n"
        "        value           uniform 0;\n    }}\n"
        "    norte   {{ type inletOutlet; inletValue uniform 0.001; value $internalField; }}\n"
        "    topo    {{ type zeroGradient; }}\n"
        "    \"(oeste|leste)\" {{ type symmetry; }}\n"
        "    terreno_grama {{ {pw} }}\n"
        "    {pa} {{ {pw} }}\n"
        "}}\n").format(pw=parede, pa=PAREDES)


def texto_nut(par):
    # rua, calcada, garagem, paredes e telhados: lisos (hipotese, D58); so o solo e rugoso (D31)
    return cab("volScalarField", "nut", "[0 2 -1 0 0 0 0]") + (
        "internalField   uniform 0;\n\n"
        "boundaryField\n{{\n"
        "    sul     {{ type calculated; value uniform 0; }}\n"
        "    norte   {{ type calculated; value uniform 0; }}\n"
        "    topo    {{ type calculated; value uniform 0; }}\n"
        "    \"(oeste|leste)\" {{ type symmetry; }}\n"
        "    terreno_grama\n    {{\n"
        "        type            atmNutkWallFunction;\n"
        "        kappa           {kappa};\n"
        "        Cmu             {Cmu};\n"
        "        z0              uniform {z0};\n"
        "        value           uniform 0;\n    }}\n"
        "    {pa} {{ type nutkWallFunction; value uniform 0; }}\n"
        "}}\n").format(kappa=g(par["kappa"]), Cmu=g(par["Cmu"]), z0=g(par["z0_m"]), pa=PAREDES)


def alvos():
    par, perfil = carrega()
    return {
        "0.orig/U": texto_u(par, perfil),
        "0.orig/p": texto_p(),
        "0.orig/k": texto_k(),
        "0.orig/epsilon": texto_epsilon(par),
        "0.orig/nut": texto_nut(par),
        "0.orig/include/ABLConditions": texto_abl(par, perfil),
    }


def main():
    args = sys.argv[1:]
    conferir = "--conferir" in args
    cens = [a for a in args if not a.startswith("--")] or list(CENARIOS)
    esperado = alvos()
    defasados = []
    for c in cens:
        pasta = os.path.join(RAIZ, "familias", "quarteirao", "cenarios", c)
        if not os.path.isdir(pasta):
            sys.exit("cenario inexistente: {}".format(pasta))
        for rel, texto in sorted(esperado.items()):
            caminho = os.path.join(pasta, rel)
            atual = open(caminho).read() if os.path.exists(caminho) else None
            if atual == texto:
                continue
            if conferir:
                defasados.append("{}/{}".format(c, rel))
            else:
                os.makedirs(os.path.dirname(caminho), exist_ok=True)
                with open(caminho, "w") as f:
                    f.write(texto)
    if conferir:
        print("defasados: {}".format(len(defasados)))
        for d in defasados:
            print("  " + d)
        sys.exit(1 if defasados else 0)
    print("contornos escritos em 0.orig/ de {}".format(" ".join(cens)))


if __name__ == "__main__":
    main()
