#!/usr/bin/env python3
"""Confere o gravador de entradas e o conversor, sem rodada real.

1. Sem MQC_GRAVA_ENTRADAS o processa nao grava nada e responde igual.
2. Com ela, grava geometria + T.out/qr.out/qprimaryRad_0.out/T.in/troca.json
   por troca, e o conversor gera uma referencia que o teste_glue aceita:
       build/teste_glue <referencia gerada aqui>
Uso: testa_gravacao_glue_cpp.py <saida_referencia.txt>
"""
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gera_referencia_glue_cpp as ger

glue = ger.glue
RAIZ = ger.RAIZ


def cadeia(gravacao, trabalho):
    """3 trocas pelo processa; devolve as T aplicadas de cada uma."""
    if gravacao:
        os.environ["MQC_GRAVA_ENTRADAS"] = gravacao
    else:
        os.environ.pop("MQC_GRAVA_ENTRADAS", None)
    contrato = json.load(open(os.path.join(
        RAIZ, "workspace", "D93_quadrantes_24h_preparado",
        "caso_quadrantes.json")))
    faces = glue.le_geometria(os.path.join(ger.COMMS, "patchFaces"), False)
    blocos = [(p, len(v)) for p, v in faces.items()]
    pesos, areas = glue.prepara_pesos(ger.COMMS, blocos)
    for nome in ("patchFaces", "patchPoints"):
        shutil.copyfile(os.path.join(ger.COMMS, nome), os.path.join(trabalho, nome))
    rng = random.Random(7)
    estado = glue.inicializa(contrato)
    anteriores, saidas = None, []
    for indice, delta in enumerate(ger.DELTAS, 1):
        dados = ger.sorteia(rng, blocos, areas, anteriores)
        ger.escreve_cfd(trabalho, blocos, dados)
        res = glue.processa(trabalho, blocos, pesos, areas, contrato, estado,
                            delta, 0.0, indice, os.path.join(trabalho, "res"))
        aplicadas = [float(l.split()[0]) for l in
                     open(os.path.join(trabalho, "T.in")).read().splitlines()
                     if not l.startswith("#")]
        saidas.append(aplicadas)
        estado = glue.modelo_zona.extrai_estado_temico(res)
        anteriores, k = {}, 0
        for patch, n in blocos:
            anteriores[patch] = aplicadas[k:k + n]
            k += n
    return saidas


def main(saida):
    base = tempfile.mkdtemp()
    try:
        sem = os.path.join(base, "sem")
        com = os.path.join(base, "com")
        grav = os.path.join(base, "gravacao")
        for p in (sem, com):
            os.makedirs(p)
        a = cadeia(None, sem)
        b = cadeia(grav, com)
        assert a == b, "gravar mudou a resposta do processa"
        esperado = {"0001", "0002", "0003", "geometria"}
        assert set(os.listdir(grav)) == esperado, os.listdir(grav)
        for d in sorted(esperado - {"geometria"}):
            assert set(os.listdir(os.path.join(grav, d))) == {
                "T.out", "qr.out", "qprimaryRad_0.out", "T.in", "troca.json"}
        contrato = os.path.join(RAIZ, "workspace", "D93_quadrantes_24h_preparado",
                                "caso_quadrantes.json")
        subprocess.check_call([sys.executable, os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "converte_gravacao_glue_cpp.py"), grav, contrato, saida])
    finally:
        shutil.rmtree(base)
    print("ok: gravacao nao altera o processa; referencia em " + saida)


if __name__ == "__main__":
    main(sys.argv[1])
