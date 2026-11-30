#!/usr/bin/env python3
"""Cria amostragem comum e integracao de pressao para independencia de malha.

Python 3.6, so stdlib. Uso: preparar_pos_independencia.py <caso> [...]
"""
import os
import sys


CAB = """FoamFile
{
    version 2.0;
    format ascii;
    class dictionary;
    object @OBJ@;
}
"""


def pontos(z):
    # Regiao do quarteirao e esteiras imediatas; grade comum de 0,5 m.
    saida = []
    for ix in range(-30, 31):
        x = 0.5 * ix
        for iy in range(-60, 101):
            y = 0.5 * iy
            saida.append("            ({:g} {:g} {:g})".format(x, y, z))
    return "\n".join(saida)


def sample_dict():
    texto = """application simpleFoam;
startFrom latestTime;
startTime 0;
stopAt endTime;
endTime 4000;
deltaT 1;
writeControl timeStep;
writeInterval 500;
purgeWrite 0;
writeFormat ascii;
writePrecision 10;
writeCompression off;
timeFormat general;
timePrecision 6;
runTimeModifiable true;
functions
{
amostra
{
type sets;
libs (sampling);
interpolationScheme cellPoint;
setFormat raw;
sets
(
    z1p5
    {
        type cloud;
        axis xyz;
        points
        (
{p15}
        );
    }
    z4p5
    {
        type cloud;
        axis xyz;
        points
        (
{p45}
        );
    }
);
fields (U p);
}
}
"""
    return CAB.replace("@OBJ@", "controlDict.amostra") + texto.replace("{p15}", pontos(1.5)).replace("{p45}", pontos(4.5))


def pressao_dict():
    funcoes = []
    for casa in "ABCD":
        for operacao in ("areaAverage", "areaIntegrate"):
            nome = "p_{}_{}".format(casa, operacao)
            funcoes.append("""    {nome}
    {{
        type surfaceFieldValue;
        libs (fieldFunctionObjects);
        log true;
        writeControl timeStep;
        writeInterval 1;
        writeFields false;
        regionType patch;
        name casa_{casa}_paredes;
        operation {operacao};
        fields (p);
    }}""".format(nome=nome, casa=casa, operacao=operacao))
    return CAB.replace("@OBJ@", "controlDict.pressao") + """
application simpleFoam;
startFrom latestTime;
startTime 0;
stopAt endTime;
endTime 4000;
deltaT 1;
writeControl timeStep;
writeInterval 500;
purgeWrite 0;
writeFormat ascii;
writePrecision 10;
writeCompression off;
timeFormat general;
timePrecision 6;
runTimeModifiable true;
functions
{{
{funcoes}
}}
""".format(funcoes="\n".join(funcoes))


def main():
    if len(sys.argv) < 2:
        sys.exit("uso: preparar_pos_independencia.py <caso> [...]")
    for caso in sys.argv[1:]:
        system = os.path.join(caso, "system")
        if not os.path.isdir(system):
            sys.exit("sem system: " + caso)
        with open(os.path.join(system, "controlDict.amostra"), "w") as f:
            f.write(sample_dict())
        boundary = open(os.path.join(caso, "constant", "polyMesh", "boundary")).read()
        if "casa_A_paredes" in boundary:
            with open(os.path.join(system, "controlDict.pressao"), "w") as f:
                f.write(pressao_dict())
        print("pos-processamento preparado: " + caso)


if __name__ == "__main__":
    main()
