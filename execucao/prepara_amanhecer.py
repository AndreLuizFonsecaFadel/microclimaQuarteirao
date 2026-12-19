#!/usr/bin/env python3
"""Prepara ensaio experimental de 05h a 09h em 50 passos CFD."""
import argparse
import json
import math
import os
import re
import shutil
import sys


RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(RAIZ, "termica"))
import modelo_zona


def substitui_entrada(texto, chave, valor):
    padrao = r"(?m)^([ \t]*" + re.escape(chave) + r"[ \t]+)[^;]+;"
    texto, quantidade = re.subn(padrao, r"\g<1>" + str(valor) + ";", texto)
    if quantidade != 1:
        raise ValueError("entrada ausente ou ambigua: " + chave)
    return texto


def prepara(base, destino, temperatura_inicial_K=293.15,
            preserva_estado_inicial=False):
    if os.path.exists(destino):
        raise ValueError("destino ja existe: " + destino)
    if (not math.isfinite(temperatura_inicial_K)
            or temperatura_inicial_K <= 0.0):
        raise ValueError("temperatura inicial invalida")
    for nome in ("0", "constant", "system"):
        shutil.copytree(os.path.join(base, nome), os.path.join(destino, nome))
    # O manifesto e contrato do callback, nao uma saida de rodada. Preserva-o
    # quando o caso-base declara aberturas opt-in.
    manifesto = os.path.join(base, "aberturas_cfd.json")
    if os.path.isfile(manifesto):
        shutil.copy2(manifesto, os.path.join(destino, "aberturas_cfd.json"))
    if preserva_estado_inicial:
        # A base para um instante solar diferente de 05 h ja contem U, k,
        # epsilon, T e os valores dos patches calculados para aquele instante.
        # Reinicializa-los aqui mistura a forcante de uma hora com o estado de
        # outra e nao e um estado inicial fisicamente coerente.
        shutil.copy2(os.path.join(base, "caso_janelas.json"),
                     os.path.join(destino, "caso_janelas.json"))
        os.makedirs(os.path.join(destino, "comms"))
        print("Preparado preservando o estado inicial calculado da base.")
        return
    with open(os.path.join(base, "caso_janelas.json")) as f:
        contrato = json.load(f)
    if not contrato.get("janelas_reais"):
        raise ValueError("caso-base requer janelas reais")
    contrato["instante"]["data"] = "2026-01-15"
    contrato["instante"]["hora_local"] = "05:00:00"
    contrato["temperatura_ceu_K"] = temperatura_inicial_K
    for casa in contrato["casas"]:
        zonas = casa.get("zonas", [casa])
        for zona in zonas:
            for componente in zona["componentes"]:
                componente["temperatura_externa_K"] = temperatura_inicial_K
                componente["irradiancia_solar_W_m2"] = 0.0
                componente["fluxo_lw_externo_W_m2"] = 0.0
    resultado = modelo_zona.calcula_dados(contrato)
    estado = modelo_zona.extrai_estado_temico(resultado)
    for casa in estado["casas"].values():
        zonas = casa.get("zonas", {"unica": casa})
        for zona in zonas.values():
            valores = [zona["temperatura_ar_interno_K"]]
            for face in zona["superficies"].values():
                valores.extend(face.values())
            if any(abs(valor - temperatura_inicial_K) > 1e-6 for valor in valores):
                raise ValueError("estado inicial das zonas nao e uniforme")
    with open(os.path.join(destino, "caso_janelas.json"), "w") as f:
        json.dump(contrato, f, indent=2, sort_keys=True)
        f.write("\n")
    caminho = os.path.join(destino, "0", "T")
    with open(caminho) as f:
        texto = f.read()
    if re.search(r"\bnonuniform\b", texto):
        raise ValueError("campo T inicial nao suporta valores nao uniformes")
    texto, quantidade = re.subn(
        r"\buniform\s+[-+0-9.eE]+(?=\s*;)",
        "uniform {:.12g}".format(temperatura_inicial_K), texto)
    if quantidade < 2:
        raise ValueError("campo T inicial nao contem valores uniformes esperados")
    with open(caminho, "w") as f:
        f.write(texto)
    caminho = os.path.join(destino, "system", "controlDict")
    with open(caminho) as f:
        texto = f.read()
    for chave, valor in (("endTime", 14400), ("deltaT", 288),
                         ("writeInterval", 1)):
        texto = substitui_entrada(texto, chave, valor)
    with open(caminho, "w") as f:
        f.write(texto)
    caminho = os.path.join(destino, "constant", "radiationProperties")
    with open(caminho) as f:
        texto = f.read()
    for chave, valor in (("startDay", 15), ("startTime", 5),
                         ("sunTrackingUpdateInterval", 288)):
        texto = substitui_entrada(texto, chave, valor)
    with open(caminho, "w") as f:
        f.write(texto)
    os.makedirs(os.path.join(destino, "comms"))
    print("Preparado: 05:00--09:00, 50 passos de 288 s, T inicial={} K.".format(
        temperatura_inicial_K))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base")
    parser.add_argument("destino")
    parser.add_argument("--temperatura-inicial", type=float, default=293.15)
    args = parser.parse_args()
    prepara(os.path.abspath(args.base), os.path.abspath(args.destino),
            args.temperatura_inicial)


if __name__ == "__main__":
    main()
