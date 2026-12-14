#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Compara duas rodadas CAD E4 (snappy x Gmsh) por tempo fisico e ID D101.

Cada rodada precisa do ``manifesto_malha_d101.json`` escrito por
``valida_caso_d101.py`` (ou de um passado em --manifesto-*). Zonas sao chaveadas pelo ID ``zona:<edificio>/<nivel>/
<zona>``; superficies, por (ID da zona, ID da entidade do manifesto) e, para o
componente sem patch (``piso_solo``), por ``superficie_id`` do D101; superficie interzonal so tem face
interna (a face externa fica vazia). Os apelidos
``terreo_qN`` e a ordem de qualquer lista so servem para ler o arquivo de troca.
O indice da troca nunca e identidade: cada rodada e amostrada em
t = k * intervalo por busca binaria em ``tempo_transiente_s`` e interpolacao
linear entre as duas trocas que cercam o instante.

Escreve em SAIDA (nada dentro dos casos): zonas_por_instante.csv,
resumo_por_zona.csv, resumo_por_superficie.csv, metricas_execucao.json,
resumo_global.json e dois PNG. Comparacao diagnostica: as malhas diferem e
isso nao valida a fisica nem a independencia de malha.

Uso: compara_malhas_d101.py SNAPPY GMSH SAIDA --fim 86400 [--intervalo 288]
"""
from __future__ import print_function

import argparse
import csv
import glob
import json
import math
import os
import re
import subprocess
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", "..", "geometria"))
import identificadores_e4 as d101  # noqa: E402


def mapa_do_manifesto(caso, caminho=None):
    with open(caminho or os.path.join(caso, "manifesto_malha_d101.json")) as arquivo:
        manifesto = json.load(arquivo)
    falhas = [v["nome"] for v in manifesto["verificacoes"] if not v["ok"]]
    if falhas:
        raise ValueError("manifesto da malha com verificacao falha ({}): {}".format(
            ", ".join(falhas), caso))
    zonas = {}
    superficies = {}
    for zona in manifesto["zonas"]:
        chave = (zona["casa_contrato"], zona["apelido_execucao"])
        zonas[chave] = zona["zona_id"]
        codigo, nivel, nome_zona = zona["zona_id"].split(":", 1)[1].split("/")
        for componente in zona["componentes"]:
            entidade = componente["entidade_id"] or d101.superficie_id(
                codigo, nivel, componente["componente"].replace("_", "-"), nome_zona)
            superficies[chave + (componente["componente"],)] = (zona["zona_id"], entidade)
    for acoplamento in manifesto["acoplamentos_interzonais"]:
        for lado in ("zona_a_id", "zona_b_id"):
            zona_id = acoplamento[lado]
            chave = next(c for c, z in zonas.items() if z == zona_id)
            superficies[chave + (acoplamento["nome"],)] = (zona_id, acoplamento["entidade_id"])
    return manifesto, zonas, superficies


class Serie(object):
    def __init__(self, caso, manifesto=None):
        self.caso = caso
        _, self.zonas, self.superficies = mapa_do_manifesto(caso, manifesto)
        nomes = glob.glob(os.path.join(caso, "termica_trocas", "troca_*.json"))
        self.indices = sorted(int(os.path.basename(n)[6:-5]) for n in nomes)
        if not self.indices:
            raise ValueError("sem trocas em " + caso)
        self.cache = {}
        # Clones `<nome>_empena` (empena ligada a `__cobertura` na superficie por
        # construcao) nao tem entidade no manifesto: so a temperatura da zona os cobre.
        self.empenas_ignoradas = set()

    def troca(self, posicao):
        indice = self.indices[posicao]
        if indice not in self.cache:
            with open(os.path.join(self.caso, "termica_trocas",
                                   "troca_%04d.json" % indice)) as arquivo:
                dado = json.load(arquivo)
            temperaturas = {}
            faces = {}
            for casa in dado["casas"]:
                for zona in casa["zonas"]:
                    chave = (casa["nome"], zona["nome"])
                    zona_id = self.zonas[chave]
                    temperaturas[zona_id] = zona["temperatura_ar_interno_K"]
                    for superficie in zona["superficies"]:
                        alvo = self.superficies.get(chave + (superficie["nome"],))
                        if alvo is None:
                            if not superficie["nome"].endswith("_empena"):
                                raise KeyError(chave + (superficie["nome"],))
                            self.empenas_ignoradas.add(chave + (superficie["nome"],))
                            continue
                        faces[alvo] = (superficie["temperatura_face_interna_K"],
                                       superficie.get("temperatura_face_externa_K", float("nan")))
            self.cache[indice] = (dado["tempo_transiente_s"], temperaturas, faces)
            if len(self.cache) > 4000:
                self.cache.pop(next(iter(self.cache)))
        return self.cache[indice]

    def em(self, tempo):
        baixo, alto = 0, len(self.indices) - 1
        t_baixo, t_alto = self.troca(baixo)[0], self.troca(alto)[0]
        if tempo < t_baixo or tempo > t_alto:
            raise ValueError("tempo %.12g fora de %.12g..%.12g em %s" % (
                tempo, t_baixo, t_alto, self.caso))
        while alto - baixo > 1:
            meio = (baixo + alto) // 2
            if self.troca(meio)[0] <= tempo:
                baixo = meio
            else:
                alto = meio
        t0, z0, f0 = self.troca(baixo)
        t1, z1, f1 = self.troca(alto)
        if t1 <= t0:
            raise ValueError("tempo de troca nao crescente em " + self.caso)
        peso = (tempo - t0) / (t1 - t0)
        zonas = dict((k, z0[k] + peso * (z1[k] - z0[k])) for k in z0)
        faces = dict((k, tuple(a + peso * (b - a) for a, b in zip(f0[k], f1[k])))
                     for k in f0)
        return zonas, faces


def metricas_execucao(caso):
    resultado = {"caso": os.path.basename(caso)}
    caminho = os.path.join(caso, "termica_concluida.json")
    if os.path.exists(caminho):
        with open(caminho) as arquivo:
            resultado["concluida"] = json.load(arquivo)
    logs = sorted(glob.glob(os.path.join(caso, "log.slurm_termico.*.out")))
    if not logs:
        return resultado
    log = logs[-1]
    job = re.search(r"\.(\d+)\.out$", log).group(1)
    co_max, bounding, relogio, modelo, terminou = 0.0, 0, None, None, False
    with open(log) as arquivo:
        for linha in arquivo:
            if linha.startswith("Courant Number"):
                co_max = max(co_max, float(linha.rsplit("max:", 1)[1]))
            elif "bounding" in linha:
                bounding += 1
            elif linha.startswith("ExecutionTime"):
                relogio = float(re.search(r"ClockTime = (\d+)", linha).group(1))
            elif "Selecting RAS turbulence model" in linha:
                modelo = linha.split()[-1]
            elif linha.startswith("End"):
                terminou = True
    resultado.update({"job_simulacao": int(job), "courant_max": co_max,
                      "eventos_bounding": bounding, "clock_time_s": relogio,
                      "modelo_turbulencia_no_log": modelo, "log_terminou": terminou})
    try:
        saida = subprocess.check_output(
            ["sacct", "-j", job, "-n", "-P", "-o", "JobID,State,Elapsed,NTasks,AllocCPUS,MaxRSS"],
            universal_newlines=True)
        resultado["sacct"] = [linha for linha in saida.splitlines() if linha]
    except (OSError, subprocess.CalledProcessError):
        pass
    resultado["diretorios_processor"] = len(glob.glob(os.path.join(caso, "processor[0-9]*")))
    return resultado


def escreve_csv(caminho, cabecalho, linhas):
    with open(caminho, "w") as arquivo:
        escritor = csv.writer(arquivo)
        escritor.writerow(cabecalho)
        escritor.writerows(linhas)


def pct(delta, base):
    return 100.0 * delta / base


def graficos(saida, amostras, fim):
    por_casa = {}
    for zona_id in sorted(set(a["zona_id"] for a in amostras)):
        por_casa.setdefault(zona_id.split(":", 1)[1].split("/")[0], []).append(zona_id)
    for nome, titulo, y in (("temperaturas_por_zona", "20 zonas: cheia snappy, tracejada Gmsh", None),
                            ("diferencas_por_zona", "T Gmsh - T snappy por zona (K)", "delta_K")):
        figura, eixos = plt.subplots(2, 2, figsize=(14, 9), sharex=True)
        for (casa, ids), eixo in zip(sorted(por_casa.items()), eixos.flat):
            for zona_id in ids:
                pontos = [a for a in amostras if a["zona_id"] == zona_id]
                horas = [a["tempo_s"] / 3600.0 for a in pontos]
                rotulo = d101.rotulo_zona(zona_id)
                if y is None:
                    linha = eixo.plot(horas, [a["T_snappy_K"] for a in pontos], label=rotulo)[0]
                    eixo.plot(horas, [a["T_gmsh_K"] for a in pontos], "--",
                              color=linha.get_color())
                else:
                    eixo.plot(horas, [a[y] for a in pontos], label=rotulo)
            eixo.set_title("edificio:" + casa)
            eixo.set_ylabel("T interna (K)" if y is None else "delta (K)")
            eixo.grid(True)
            eixo.legend(fontsize=7, ncol=2)
        for eixo in eixos[1, :]:
            eixo.set_xlabel("tempo fisico (h)")
        figura.suptitle(titulo + " - ate {:.2f} h".format(fim / 3600.0))
        figura.tight_layout(rect=[0, 0, 1, 0.96])
        figura.savefig(os.path.join(saida, nome + ".png"), dpi=150)
        plt.close(figura)


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("snappy")
    parser.add_argument("gmsh")
    parser.add_argument("saida")
    parser.add_argument("--manifesto-snappy", help="padrao: SNAPPY/manifesto_malha_d101.json")
    parser.add_argument("--manifesto-gmsh", help="padrao: GMSH/manifesto_malha_d101.json")
    parser.add_argument("--fim", type=float, required=True)
    parser.add_argument("--intervalo", type=float, default=288.0)
    args = parser.parse_args()
    if args.fim <= 0 or args.intervalo <= 0:
        raise ValueError("fim e intervalo devem ser positivos")
    os.makedirs(args.saida)
    snappy = Serie(args.snappy, args.manifesto_snappy)
    gmsh = Serie(args.gmsh, args.manifesto_gmsh)
    amostras, faces_amostras = [], []
    n = int(args.fim // args.intervalo + 1e-9)
    for k in range(1, n + 1):
        tempo = k * args.intervalo
        za, fa = snappy.em(tempo)
        zb, fb = gmsh.em(tempo)
        if set(za) != set(zb) or set(fa) != set(fb):
            raise ValueError("IDs D101 diferentes entre as rodadas em %.12g s" % tempo)
        for zona_id in sorted(za):
            delta = zb[zona_id] - za[zona_id]
            amostras.append({"tempo_s": tempo, "zona_id": zona_id, "T_snappy_K": za[zona_id],
                             "T_gmsh_K": zb[zona_id], "delta_K": delta,
                             "delta_pct": pct(delta, za[zona_id])})
        for chave in sorted(fa):
            faces_amostras.append({"zona_id": chave[0], "entidade_id": chave[1],
                                   "delta_int_K": fb[chave][0] - fa[chave][0],
                                   "delta_ext_K": fb[chave][1] - fa[chave][1]})
    resumo = []
    for zona_id in sorted(set(a["zona_id"] for a in amostras)):
        pontos = [a for a in amostras if a["zona_id"] == zona_id]
        s = [a["T_snappy_K"] for a in pontos]
        amplitude = max(s) - min(s)
        pior = max(pontos, key=lambda a: abs(a["delta_K"]))
        media_abs = sum(abs(a["delta_K"]) for a in pontos) / len(pontos)
        resumo.append({"zona_id": zona_id, "media_abs_delta_K": media_abs,
                       "media_abs_delta_pct": sum(abs(a["delta_pct"]) for a in pontos) / len(pontos),
                       "max_abs_delta_K": abs(pior["delta_K"]), "tempo_max_s": pior["tempo_s"],
                       "amplitude_snappy_K": amplitude,
                       "media_abs_delta_pct_amplitude": pct(media_abs, amplitude) if amplitude else None})
    superficies = []
    chaves = sorted(set((a["zona_id"], a["entidade_id"]) for a in faces_amostras))
    for zona_id, entidade_id in chaves:
        pontos = [a for a in faces_amostras
                  if a["zona_id"] == zona_id and a["entidade_id"] == entidade_id]
        externas = [abs(a["delta_ext_K"]) for a in pontos if not math.isnan(a["delta_ext_K"])]
        superficies.append({"zona_id": zona_id, "entidade_id": entidade_id,
                            "media_abs_delta_int_K": sum(abs(a["delta_int_K"]) for a in pontos) / len(pontos),
                            "max_abs_delta_int_K": max(abs(a["delta_int_K"]) for a in pontos),
                            "media_abs_delta_ext_K": sum(externas) / len(externas) if externas else None,
                            "max_abs_delta_ext_K": max(externas) if externas else None})
    escreve_csv(os.path.join(args.saida, "zonas_por_instante.csv"),
                ["tempo_s", "zona_id", "T_snappy_K", "T_gmsh_K", "delta_K", "delta_pct"],
                [[a["tempo_s"], a["zona_id"], a["T_snappy_K"], a["T_gmsh_K"], a["delta_K"],
                  a["delta_pct"]] for a in amostras])
    for nome, linhas in (("resumo_por_zona.csv", resumo), ("resumo_por_superficie.csv", superficies)):
        cabecalho = list(linhas[0])
        escreve_csv(os.path.join(args.saida, nome), cabecalho,
                    [[linha[c] for c in cabecalho] for linha in linhas])
    pior = max(amostras, key=lambda a: abs(a["delta_K"]))
    rms = math.sqrt(sum(a["delta_K"] ** 2 for a in amostras) / len(amostras))
    global_ = {"fim_s": args.fim, "intervalo_s": args.intervalo, "instantes": n,
               "zonas": len(resumo), "superficies": len(superficies),
               "max_abs_delta_K": abs(pior["delta_K"]), "pior": pior,
               "media_abs_delta_K": sum(abs(a["delta_K"]) for a in amostras) / len(amostras),
               "rms_delta_K": rms,
               "media_abs_delta_pct": sum(abs(a["delta_pct"]) for a in amostras) / len(amostras),
               "max_abs_delta_pct": max(abs(a["delta_pct"]) for a in amostras),
               "componentes_empena_ignorados": sorted("/".join(c) for c in (
                   snappy.empenas_ignoradas | gmsh.empenas_ignoradas)),
               "metodo": "tempo_transiente_s interpolado; chave = ID D101; indice nao e identidade"}
    with open(os.path.join(args.saida, "resumo_global.json"), "w") as arquivo:
        json.dump(global_, arquivo, indent=2, sort_keys=True)
        arquivo.write("\n")
    with open(os.path.join(args.saida, "metricas_execucao.json"), "w") as arquivo:
        json.dump({"snappy": metricas_execucao(args.snappy), "gmsh": metricas_execucao(args.gmsh)},
                  arquivo, indent=2, sort_keys=True)
        arquivo.write("\n")
    graficos(args.saida, amostras, args.fim)
    print(json.dumps(global_, sort_keys=True))


if __name__ == "__main__":
    main()
