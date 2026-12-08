#!/usr/bin/env python3
"""Gera a referencia da saida JSON que o teste C++ compara byte a byte.

O oraculo e o proprio json.dumps(indent=2, sort_keys=True) que o Python usa em
troca_NNNN.json e termica_estado.json. Grava em testes/dados/:
  referencia_json_doubles.txt   <double em hexadecimal> <repr do Python>
  referencia_json_troca.json    troca com os valores literais de teste_json.cpp
  referencia_json_estado.json   estado com os valores literais de teste_json.cpp
Mudar um literal aqui exige mudar o mesmo em testes/teste_json.cpp.
"""
import json
import os
import random
import struct

RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), "../.."))
DADOS = os.path.join(RAIZ, "microclimaQuarteiraoCpp", "testes", "dados")


def doubles():
    r = random.Random(20260801)
    valores = [0.0, -0.0, 1.0, -1.0, 0.1, 60.0, 290.0, 1e-5, 1e-4, 9.5e-5, 1e15,
               1e16, 1.5e16, 123456789012345680.0, 5e-324, 1.7976931348623157e308,
               2.2250738585072014e-308, 293.15016515641673, 9.913721526441958e-08,
               19.79583999999997, 0.30000000000000004]
    while len(valores) < 4000:
        k = len(valores) % 4
        if k == 0:
            bits = r.getrandbits(64)
            v = struct.unpack("<d", struct.pack("<Q", bits))[0]
            if v != v or v in (float("inf"), float("-inf")):
                continue
        elif k == 1:
            v = r.uniform(250.0, 350.0)
        elif k == 2:
            v = r.uniform(-1.0, 1.0) * 10.0 ** r.randint(-12, 3)
        else:
            v = float(r.randint(-10**6, 10**6)) * 10.0 ** r.randint(-3, 18)
        valores.append(v)
    # Potencias de dois e vizinhos: o intervalo de arredondamento e assimetrico
    # ali, e o decimal mais proximo de p digitos pode cair fora dele. Sem estes
    # valores o formatador portavel (GCC < 11) nao seria conferido contra o Python.
    for expoente in range(-1074, 1024):
        base = struct.unpack("<Q", struct.pack("<d", 2.0 ** expoente))[0]
        for passo in (-1, 0, 1):
            v = struct.unpack("<d", struct.pack("<Q", base + passo))[0]
            if v == v and v not in (float("inf"), float("-inf")) and v > 0:
                valores.append(v)
    return valores


def superficie(nome, ext, interna):
    s = {"nome": nome, "temperatura_face_interna_K": interna}
    if ext is not None:
        s["temperatura_face_externa_K"] = ext
    return s


def troca():
    zona_a = {"nome": "terreo_q0", "temperatura_ar_interno_K": 293.15016515641673,
              "temperatura_ar_interno_C": 293.15016515641673 - 273.15,
              "superficies": [
                  superficie("parede_sul", 293.1741938918421, 293.15130469940385),
                  superficie("janela_sul", 293.3182051484382, 293.15321613177434),
                  superficie("parede_terreo_q0_q1", None, 293.1512995132466)]}
    zona_b = {"nome": "terreo_q1", "temperatura_ar_interno_K": 290.0,
              "temperatura_ar_interno_C": 290.0 - 273.15,
              "superficies": [superficie("parede_terreo_q0_q1", None, 291.25)]}
    casa_a = {"nome": "A", "iteracoes_newton": 2,
              "residuo_maximo_final_W_m2": 9.913721526441958e-08,
              "acoplamentos_interzonais": [
                  {"nome": "parede_terreo_q0_q1", "zona_a": "terreo_q0",
                   "zona_b": "terreo_q1", "potencia_a_para_b_W": -0.005170412246200382}],
              "zonas": [zona_a, zona_b]}
    casa_b = {"nome": "B", "iteracoes_newton": 0, "residuo_maximo_final_W_m2": 0.0,
              "acoplamentos_interzonais": [],
              "zonas": [{"nome": "unica", "temperatura_ar_interno_K": 1e-5,
                         "temperatura_ar_interno_C": 1e-5 - 273.15,
                         "superficies": []}]}
    return {"versao": 1, "metodologia": "quadrantes CFD por face",
            "estado": "piloto experimental; nao e validacao fisica",
            "delta_t_s": 0.2, "tempo_transiente_s": 19.79583999999997,
            "indice_troca": 100, "casas": [casa_a, casa_b]}


def estado():
    return {"versao": 1, "tempo_s": 60.0, "passos": 306,
            "estado_termico": {"casas": {
                "A": {"zonas": {"terreo_q0": {
                    "temperatura_ar_interno_K": 293.15016515641673,
                    "superficies": {
                        "parede_sul": {
                            "temperatura_face_externa_K": 293.1741938918421,
                            "temperatura_face_interna_K": 293.15130469940385},
                        "parede_terreo_q0_q1": {
                            "temperatura_face_interna_K": 293.1512995132466},
                        "vazia": {}}}}},
                "B": {"zonas": {}}}}}


def main():
    with open(os.path.join(DADOS, "referencia_json_doubles.txt"), "w") as f:
        for v in doubles():
            f.write("%s %r\n" % (v.hex(), v))
    for nome, dados in (("troca", troca()), ("estado", estado())):
        with open(os.path.join(DADOS, "referencia_json_%s.json" % nome), "w") as f:
            f.write(json.dumps(dados, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
