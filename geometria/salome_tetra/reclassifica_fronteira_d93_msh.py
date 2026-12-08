#!/usr/bin/env python3
"""Reetiqueta as faces MSH2 por nomes semanticos D93."""
from __future__ import print_function
import os
import sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(RAIZ, "geometria"))
import gera_geometria as gg
import gera_janelas_piloto as jp


def perto(a, b, t=1.e-6): return abs(a-b) <= t
def dentro(a, lo, hi, t=1.e-6): return lo-t <= a <= hi+t


p = gg.le_parametros(); d = gg.dimensoes(p); info = gg.le_casas()
casas = dict((n, gg.casa_geometria(n, info[n], p, d)) for n in "ABCD")
janelas = jp.janelas(jp.configura())
CUMEEIRA_LARGURA = float(os.environ.get("SALOME_CUMEEIRA_LARGURA", "0"))


def patch_casa(x, y, z):
    for n in "ABCD":
        c = casas[n]; meia = 0.5*CUMEEIRA_LARGURA
        teto = c["h"] + c["r"]*(1.-max(abs(x-c["xm"]), meia)/c["sv"]); ori = None
        if perto(x,c["x0"]) and dentro(y,c["ya"],c["yb"]) and dentro(z,0,c["h"]): ori="oeste"
        elif perto(x,c["x1"]) and dentro(y,c["ya"],c["yb"]) and dentro(z,0,c["h"]): ori="leste"
        elif perto(y,c["ya"]) and dentro(x,c["x0"],c["x1"]) and dentro(z,0,teto): ori="sul"
        elif perto(y,c["yb"]) and dentro(x,c["x0"],c["x1"]) and dentro(z,0,teto): ori="norte"
        if ori:
            for nome, janela in janelas.items():
                if janela["casa"] == n and janela["orientacao"] == ori:
                    for lo, hi in janela["caixas_m"]:
                        if dentro(x,lo[0],hi[0]) and dentro(y,lo[1],hi[1]) and dentro(z,lo[2],hi[2]): return nome
            andar = ("_terreo" if z < p["pe_direito_m"]+p["espessura_laje_m"] else "_superior") if n == "C" else ""
            return "casa_{}_parede_{}{}".format(n,ori,andar)
        if c["cobertura"] == "laje_exposta":
            if perto(z,c["h"]) and dentro(x,c["x0"],c["x1"]) and dentro(y,c["ya"],c["yb"]): return "casa_{}_laje_cobertura".format(n)
        elif dentro(x,c["x0"],c["x1"]) and dentro(y,c["ya"],c["yb"]) and perto(z,teto,2.e-6):
            if meia and abs(x-c["xm"]) <= meia+2.e-6: return "casa_{}_telhado_cumeeira".format(n)
            return "casa_{}_telhado_{}".format(n,"oeste" if x<c["xm"] else "leste")
    return None


def patch_externo(x,y,z):
    if perto(z,d["z"][1]): return "topo"
    if perto(y,d["y"][0]): return "sul"
    if perto(y,d["y"][1]): return "norte"
    if perto(x,d["x"][0]): return "oeste"
    if perto(x,d["x"][1]): return "leste"
    if perto(z,d["z"][0]): return gg.material("E4",x,y,p,d,list(casas.values()))
    return None


def esperados():
    s=set(["terreno_grama","topo","sul","norte","oeste","leste","rua_asfalto","calcada"])
    s.update("garagem_"+n for n in "ABCD")
    for n in "ABCD":
        if casas[n]["cobertura"] == "laje_exposta": s.add("casa_{}_laje_cobertura".format(n))
        else:
            s.update(["casa_{}_telhado_oeste".format(n),"casa_{}_telhado_leste".format(n)])
            if CUMEEIRA_LARGURA: s.add("casa_{}_telhado_cumeeira".format(n))
        for ori in ("oeste","leste","sul","norte"):
            for suf in (("_terreo","_superior") if n=="C" else ("",)): s.add("casa_{}_parede_{}{}".format(n,ori,suf))
    s.update(janelas); return sorted(s)


def secao(ls,n): return ls.index("$"+n+"\n"),ls.index("$End"+n+"\n")


if len(sys.argv)!=3: raise SystemExit("uso: reclassifica_fronteira_d93_msh.py entrada.msh saida.msh")
entrada,saida=sys.argv[1:]
if not os.path.isfile(entrada): raise RuntimeError("MSH inexistente: "+entrada)
if os.path.exists(saida): raise RuntimeError("destino existente: "+saida)
with open(entrada) as f: linhas=f.readlines()
ni,nf=secao(linhas,"Nodes")
nos={}
for linha in linhas[ni+2:nf]:
    q=linha.split(); nos[int(q[0])]=tuple(float(v) for v in q[1:4])
ei,ef=secao(linhas,"Elements")
nomes=esperados(); tags=dict((n,i+1) for i,n in enumerate(nomes)); cont=dict((n,0) for n in nomes)
pi,pf=secao(linhas,"PhysicalNames")
volumes=[linha.strip().split(maxsplit=2) for linha in linhas[pi+2:pf]
         if linha.split() and linha.split()[0]=="3"]
if len(volumes)!=1:
    raise RuntimeError("esperado um unico grupo fisico de volume")
tag_volume_original=int(volumes[0][1])
tag_volume=len(nomes)+1
celulas=0
for i in range(ei+2,ef):
    q=linhas[i].split(); tipo=int(q[1]); nt=int(q[2])
    if tipo==4:
        if nt<2 or int(q[3])!=tag_volume_original:
            raise RuntimeError("tetraedro sem grupo fisico de ar externo")
        q[3]=str(tag_volume); linhas[i]=" ".join(q)+"\n"; celulas+=1
        continue
    if tipo in (5,6,7,11,12,13,14,17,18,19,29,30,31):
        raise RuntimeError("elemento volumetrico nao suportado: {}".format(tipo))
    if tipo not in (2,3,9,10,16) or nt<2: continue
    vs=[int(v) for v in q[3+nt:]]; c=tuple(sum(nos[v][e] for v in vs)/len(vs) for e in range(3))
    n=patch_casa(*c) or patch_externo(*c)
    if n is None: raise RuntimeError("face sem patch: {}".format(c))
    q[3]=str(tags[n]); linhas[i]=" ".join(q)+"\n"; cont[n]+=1
faltam=[n for n in nomes if not cont[n]]
if faltam: raise RuntimeError("patches sem faces: "+", ".join(faltam))
if not celulas: raise RuntimeError("nenhum tetraedro de ar externo")
fisicos=['2 {} "{}"\n'.format(tags[n],n) for n in nomes]+['3 {} "ar_externo"\n'.format(tag_volume)]
linhas[pi+1:pf]=[str(len(fisicos))+"\n"]+fisicos
with open(saida,"w") as f: f.writelines(linhas)
print("MSH semantico D93: {} ({} patches)".format(saida,len(nomes)))
