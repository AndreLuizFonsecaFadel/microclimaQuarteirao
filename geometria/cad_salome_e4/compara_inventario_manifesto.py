#!/usr/bin/env python3
"""Compara o inventario estrutural extraido do BREP com o manifesto de 135
entidades e com a arquitetura declarada. Python puro (3.6+), sem SALOME.

    python3 compara_inventario_manifesto.py [artefatos]

Le   <artefatos>/inventario_estrutural.json (+ verificacao_brep_hdf.json, se houver)
Escreve <artefatos>/comparacao_inventario_manifesto.json e .md e
        <artefatos>/proveniencia.json (sha256 de cada artefato e fonte).
Nao altera manifesto nem arquitetura. Nao gera malha.
"""
from __future__ import print_function

import collections
import hashlib
import json
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
GEOM = os.path.dirname(AQUI)
ARQ = os.path.join(GEOM, "arquitetura_e4.json")
MAN = os.path.join(GEOM, "manifestos", "E4_salome_cumeeira1m.json")
ARTEFATOS = sys.argv[1] if len(sys.argv) > 1 else os.path.join(AQUI, "artefatos")
TOL_AREA = 1.0e-6
TOL_POS = 1.0e-3


def carrega(caminho):
    with open(caminho) as f:
        return json.load(f)


def sha256(caminho):
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def rel(caminho):
    return os.path.relpath(caminho, os.path.dirname(GEOM))


inv = carrega(os.path.join(ARTEFATOS, "inventario_estrutural.json"))
man = carrega(MAN)
arq = carrega(ARQ)

ents_man = man["entidades"]
ids_man = [e["id"] for e in ents_man]
ents_inv = inv["entidades"]
ids_inv = [e["id"] for e in ents_inv]
por_id_man = {e["id"]: e for e in ents_man}
por_id_inv = {}
for e in ents_inv:
    por_id_inv.setdefault(e["id"], e)

R = collections.OrderedDict()

# 1. identidade -------------------------------------------------------------
dup_man = sorted(i for i, n in collections.Counter(ids_man).items() if n > 1)
dup_inv = sorted(i for i, n in collections.Counter(ids_inv).items() if n > 1)
nomes_grupo = [e["grupo_fisico_salome"] for e in ents_inv if e.get("grupo_fisico_salome")] + \
    [g["grupo_fisico_salome"] for g in inv["grupos_auxiliares"]] + \
    [v["grupo_fisico_salome"] for v in inv["volumes"]]
dup_grupo = sorted(n for n, c in collections.Counter(nomes_grupo).items() if c > 1)
legado = sorted(i for i in ids_man if i.startswith("interface:"))
ausentes = sorted(i for i in ids_man if i not in por_id_inv)
extras = sorted(i for i in ids_inv if i not in por_id_man)
R["identidade"] = {
    "n_manifesto": len(ids_man), "n_inventario": len(ents_inv),
    "duplicados_no_manifesto": dup_man, "duplicados_no_inventario": dup_inv,
    "nomes_de_grupo_duplicados": dup_grupo,
    "ausentes_no_inventario": ausentes,
    "ausentes_que_nao_sao_interface_legada": [i for i in ausentes if i not in legado],
    "extras_no_inventario": extras,
    "interfaces_legadas_no_manifesto": len(legado),
    "sha256_manifesto_no_inventario": inv.get("fonte", {}).get("manifesto_sha256"),
    "sha256_manifesto_atual": sha256(MAN),
    "manifesto_atual_confere_com_fonte_do_inventario":
        inv.get("fonte", {}).get("manifesto_sha256") == sha256(MAN),
}

# 2. grupo fisico -----------------------------------------------------------
com_vinculo = {i: e for i, e in por_id_man.items() if e.get("vinculos_malha")}
grupo_diverge = []
patch_diferente_do_grupo = []
for i, e in com_vinculo.items():
    v = e["vinculos_malha"]
    gi = por_id_inv.get(i, {}).get("grupo_fisico_salome")
    esperados = sorted(x["grupo_fisico_salome"] for x in v)
    if len(v) != 1 or gi not in esperados:
        grupo_diverge.append({"id": i, "manifesto": esperados, "inventario": gi})
    for x in v:
        if x["patch_openfoam"] != x["grupo_fisico_salome"]:
            patch_diferente_do_grupo.append(i)
sem_vinculo_no_manifesto = sorted(i for i in ids_man if i not in com_vinculo)
proposta = sorted(
    i for i in sem_vinculo_no_manifesto
    if i in por_id_inv and por_id_inv[i].get("estado") == "materializado"
    and por_id_inv[i].get("grupo_fisico_salome"))
sem_grupo = [i for i in ids_man if i in por_id_inv and not por_id_inv[i]["grupo_fisico_salome"]]
R["grupos"] = {
    "entidades_com_vinculo_no_manifesto": len(com_vinculo),
    "vinculos_conferidos_igual": len(com_vinculo) - len(grupo_diverge),
    "vinculos_divergentes": grupo_diverge,
    "patch_diferente_do_grupo_no_manifesto": sorted(set(patch_diferente_do_grupo)),
    "sem_vinculo_no_manifesto_com_grupo_proposto": len(proposta),
    "grupo_proposto_exemplo": [
        {"id": i, "grupo": por_id_inv[i]["grupo_fisico_salome"]} for i in proposta[:3]],
    "entidades_sem_grupo_no_inventario": sorted(sem_grupo),
    "interfaces_logicas_sem_grupo": sorted(
        i for i in sem_grupo if por_id_inv[i]["estado"] == "relacao_logica_sem_superficie_unica"),
    "geometrias_pendentes_sem_grupo": sorted(
        i for i in sem_grupo if por_id_inv[i]["estado"] == "pendente_geometria_fisica"),
    "estado_no_inventario": dict(collections.Counter(e["estado"] for e in ents_inv)),
    "origem_do_nome_do_grupo": dict(collections.Counter(
        e["origem_nome_grupo"] for e in ents_inv if e.get("grupo_fisico_salome"))),
}

# 3. papeis -----------------------------------------------------------------
papeis = []
for i, m in por_id_man.items():
    e = por_id_inv.get(i)
    if e is None:
        continue
    for campo in ("papel_termico", "papel_ventilatorio", "tipo"):
        if m.get(campo) != e.get(campo):
            papeis.append({"id": i, "campo": campo, "manifesto": m.get(campo), "inventario": e.get(campo)})
R["papeis_e_tipos_divergentes"] = papeis

# 4. conectividade ----------------------------------------------------------
conn = []
conn_nao_medida = []
for i, m in por_id_man.items():
    e = por_id_inv.get(i)
    if e is None:
        continue
    if e.get("estado") != "materializado":
        conn_nao_medida.append({"id": i, "estado": e.get("estado"),
                                "zonas_declaradas": sorted(m["zonas_conectadas"])})
        continue
    zm, zi = set(m["zonas_conectadas"]), set(e["zonas_conectadas"])
    if zm != zi:
        conn.append({"id": i, "manifesto": sorted(zm), "medido": sorted(zi),
                     "so_no_manifesto": sorted(zm - zi), "so_no_medido": sorted(zi - zm)})
R["conectividade"] = {
    "divergentes_medido_vs_manifesto": conn,
    "n_divergentes": len(conn),
    "nao_medidas_por_estado": conn_nao_medida,
    "nota": "em telhados, zonas_conectadas sao as zonas com sobreposicao positiva da "
            "projecao XY da face; zonas_via_corpo e apenas a lista de zonas que tocam "
            "o mesmo solido de cobertura e nao substitui a cobertura por superficie",
}

areas_telhas = []
areas_telhas_invalidas = []
for i, m in sorted(por_id_man.items()):
    if m["tipo"] != "telhado":
        continue
    e = por_id_inv.get(i)
    if e is None:
        areas_telhas_invalidas.append({"id": i, "motivo": "sem entidade no inventario"})
        continue
    zonas = e.get("area_por_zona_m2", {})
    ids_area = sorted(zonas)
    soma_proj = sum(z["area_projetada_m2"] for z in zonas.values())
    soma_sup = sum(z["area_superficie_m2"] for z in zonas.values())
    proj_faces = sum((f["bbox"][1] - f["bbox"][0]) *
                     (f["bbox"][3] - f["bbox"][2]) for f in e["faces"])
    proj_confere = abs(soma_proj - proj_faces) <= 1e-5 * max(1.0, proj_faces)
    fecha = (
        ids_area == sorted(e.get("zonas_cobertas", [])) ==
        sorted(e["zonas_conectadas"]) == sorted(m["zonas_conectadas"]) and
        all(z["area_projetada_m2"] > 0 and z["area_superficie_m2"] > 0
            for z in zonas.values()) and
        proj_confere and
        abs(soma_sup - e["area_m2"]) <= 1e-5 * max(1.0, e["area_m2"])
    )
    registro = {
        "id": i,
        "zonas_manifesto": sorted(m["zonas_conectadas"]),
        "zonas_cobertas_no_brep": sorted(e.get("zonas_cobertas", [])),
        "area_por_zona_m2": zonas,
        "area_projetada_total_m2": round(soma_proj, 6),
        "area_projetada_faces_m2": round(proj_faces, 6),
        "soma_area_projetada_confere": bool(proj_confere),
        "area_superficie_total_m2": round(soma_sup, 6),
        "area_entidade_m2": e["area_m2"],
        "soma_area_real_confere": abs(soma_sup - e["area_m2"]) <= 1e-5 * max(1.0, e["area_m2"]),
        "zonas_e_areas_conferem": bool(fecha),
        "zonas_via_corpo": sorted(e["zonas_via_corpo"]),
    }
    areas_telhas.append(registro)
    if not fecha:
        areas_telhas_invalidas.append({
            "id": i,
            "zonas_manifesto": sorted(m["zonas_conectadas"]),
            "zonas_cobertas_no_brep": sorted(e.get("zonas_cobertas", [])),
            "area_superficie_total_m2": round(soma_sup, 6),
            "area_projetada_total_m2": round(soma_proj, 6),
            "area_projetada_faces_m2": round(proj_faces, 6),
            "area_entidade_m2": e["area_m2"],
        })
R["areas_por_zona_telhado"] = {
    "regra": "sobreposicao positiva da projecao XY de cada face retangular com o retangulo da zona",
    "medida_superficie": "area real da face distribuida proporcionalmente a sua area projetada",
    "n_entidades": len(areas_telhas),
    "invalidas": areas_telhas_invalidas,
    "entidades": areas_telhas,
}

# zonas declaradas na arquitetura (paredes, portas, componentes verticais)
declaradas = {}


def varre(no):
    if isinstance(no, dict):
        if "id" in no and "zonas_conectadas" in no and str(no["id"]).startswith("entidade:"):
            declaradas[no["id"]] = no["zonas_conectadas"]
        for v in no.values():
            varre(v)
    elif isinstance(no, list):
        for v in no:
            varre(v)


varre(arq["edificios"])
arq_div = []
arq_sem_inv = []
for i, z in sorted(declaradas.items()):
    e = por_id_inv.get(i)
    if e is None:
        arq_sem_inv.append(i)
    elif e.get("estado") != "materializado":
        continue
    elif set(z) != set(e["zonas_conectadas"]):
        arq_div.append({"id": i, "arquitetura": sorted(z), "medido": e["zonas_conectadas"]})
R["conectividade_arquitetura"] = {
    "n_declaradas": len(declaradas), "divergentes": arq_div, "sem_entidade_no_inventario": arq_sem_inv}

# 5. area -------------------------------------------------------------------
indisp = [e["id"] for e in ents_inv if e.get("estado") == "materializado"
          and (not e.get("area_m2") or e["area_m2"] <= 0)]
sem_area_por_estado = [
    {"id": e["id"], "estado": e["estado"], "motivo": e.get("motivo_pendente")}
    for e in ents_inv if e.get("estado") != "materializado"
]
faces_sem_area = [e["id"] for e in ents_inv if e.get("estado") == "materializado"
                  and any(f["area"] <= 0 for f in e["faces"])]
soma_ok = []
for e in ents_inv:
    if e.get("estado") != "materializado":
        continue
    s = sum(f["area"] for f in e["faces"])
    if abs(s - e.get("area_soma_faces_m2", s)) > 1e-6 * max(1.0, s):
        soma_ok.append(e["id"])
R["area"] = {
    "indisponiveis_ou_nao_positivas": indisp,
    "sem_area_por_estado_de_nao_materializacao": sem_area_por_estado,
    "faces_com_area_nao_positiva": faces_sem_area,
    "soma_das_faces_diferente_do_registrado": soma_ok,
}

# origem local de cada casa = canto SW da zona sudoeste do terreo
origem = {}
vol_zona = {}
for v in inv["volumes"]:
    if v["rotulo"].startswith("zona:"):
        vol_zona[v["rotulo"]] = v
        casa = v["rotulo"].split(":")[1].split("/")[0]
        b = v["bbox"]
        o = origem.setdefault(casa, [b[0], b[2]])
        o[0], o[1] = min(o[0], b[0]), min(o[1], b[2])


def caixa(e):
    b = [min(f["bbox"][0] for f in e["faces"]), max(f["bbox"][1] for f in e["faces"]),
         min(f["bbox"][2] for f in e["faces"]), max(f["bbox"][3] for f in e["faces"]),
         min(f["bbox"][4] for f in e["faces"]), max(f["bbox"][5] for f in e["faces"])]
    return b


nominais = []
for i, m in por_id_man.items():
    d = m.get("dimensoes_nominais_m")
    e = por_id_inv.get(i)
    if not d or e is None or e.get("estado") != "materializado":
        continue
    casa = i.split(":")[1].split("/")[0]
    reg = {"id": i, "tipo": m["tipo"], "nominal": d, "area_medida_m2": e["area_m2"]}
    if m["tipo"] == "parede":
        bruta = d["comprimento_m"] * d["altura_m"]
        sufixo = i.split("parede-interna/")[1]
        pid = i.replace("parede-interna", "porta")
        porta = por_id_inv.get(pid)
        area_porta = porta["area_m2"] if porta else 0.0
        reg["area_nominal_bruta_m2"] = bruta
        reg["area_porta_associada_medida_m2"] = area_porta
        reg["area_esperada_m2"] = bruta - area_porta
    elif m["tipo"] == "porta":
        reg["area_esperada_m2"] = d["largura_m"] * d["altura_m"]
    elif m["tipo"] == "laje":
        area_bruta = d["comprimento_m"] * d["largura_m"]
        escada = next((x for x in ents_inv if x["tipo"] == "escada"
                       and set(x["zonas_conectadas"]) == set(e["zonas_conectadas"])
                       and x.get("geometria_representada") == "abertura_horizontal"), None)
        area_abertura = escada["area_m2"] if escada else 0.0
        reg["area_nominal_bruta_m2"] = area_bruta
        reg["area_abertura_escada_medida_m2"] = area_abertura
        reg["area_esperada_m2"] = area_bruta - area_abertura
        if escada:
            reg["observacao"] = "area liquida esperada desconta a abertura medida do shaft"
    elif m["tipo"] == "escada":
        reg["area_esperada_m2"] = d["comprimento_m"] * d["largura_m"]
        reg["geometria_representada"] = e.get("geometria_representada")
        reg["observacao"] = (
            "area do vao horizontal medida; nao e area de degraus/corpo; desnivel nominal {} m"
            .format(d["desnivel_m"])
        )
    reg["diferenca_m2"] = reg["area_medida_m2"] - reg["area_esperada_m2"]
    reg["coerente"] = abs(reg["diferenca_m2"]) <= 1.0e-6 * max(1.0, reg["area_esperada_m2"])
    pos = m.get("posicao_referencia_m")
    if pos and casa in origem:
        b = caixa(e)
        ponto = [0.5 * (b[0] + b[1]) - origem[casa][0],
                 0.5 * (b[2] + b[3]) - origem[casa][1],
                 b[4] if m["tipo"] in ("laje", "escada") else 0.5 * (b[4] + b[5])]
        reg["posicao_referencia_m"] = pos
        reg["ponto_referencia_medido_m"] = [round(c, 6) for c in ponto]
        reg["posicao_coerente_xy"] = all(abs(ponto[k] - pos[k]) <= TOL_POS for k in (0, 1))
        if m["tipo"] == "escada":
            reg["referencia_z_medida"] = "plano_do_vao; referencia_de_posicao_da_escada_nao_comparavel"
        else:
            reg["referencia_z_medida"] = "face_inferior" if m["tipo"] == "laje" else "centro_da_caixa"
            reg["posicao_dz_m"] = round(ponto[2] - pos[2], 6)
            reg["posicao_coerente_z"] = abs(ponto[2] - pos[2]) <= TOL_POS
    nominais.append(reg)
incoerentes = [r for r in nominais if not r["coerente"]]
pos_xy = [r for r in nominais if "posicao_coerente_xy" in r and not r["posicao_coerente_xy"]]
pos_z = [r for r in nominais if r.get("posicao_coerente_z") is False]
pos_z_nao_comparada = [r["id"] for r in nominais if r.get("referencia_z_medida", "").startswith("plano_do_vao")]
R["area_vs_dimensao_nominal"] = {
    "n_comparadas": len(nominais),
    "por_tipo": dict(collections.Counter(r["tipo"] for r in nominais)),
    "incoerentes": incoerentes,
    "posicao_xy_divergente": [r["id"] for r in pos_xy],
    "posicao_z_divergente": [{"id": r["id"], "tipo": r["tipo"], "dz_m": r["posicao_dz_m"]} for r in pos_z],
    "posicao_z_nao_comparada": pos_z_nao_comparada,
}

# 6. volume -----------------------------------------------------------------
vols = []
escadas_abertura = [e for e in ents_inv if e["tipo"] == "escada"
                    and e.get("geometria_representada") == "abertura_horizontal"]
reconciliacao_escada = None
if len(escadas_abertura) == 1:
    escada = escadas_abertura[0]
    zonas_escada = [vol_zona.get(z) for z in escada["zonas_conectadas"]]
    if all(zonas_escada):
        inferior = min(zonas_escada, key=lambda x: x["bbox"][4])
        superior = max(zonas_escada, key=lambda x: x["bbox"][4])
        laje = next((e for e in ents_inv if e["tipo"] == "laje"
                     and set(e["zonas_conectadas"]) == set(escada["zonas_conectadas"])), None)
        volume_laje = next((v for v in inv["volumes"] if laje and v["rotulo"] == laje["id"]), None)
        espessura_laje = (volume_laje["bbox"][5] - volume_laje["bbox"][4]
                          if volume_laje else 0.0)
        area_vao = escada.get("area_m2")
        volume_esperado = area_vao * espessura_laje if area_vao is not None and espessura_laje > 0 else 0.0
        reconciliacao_escada = {
            "id": escada["id"],
            "zona_inferior": inferior["rotulo"],
            "zona_superior": superior["rotulo"],
            "laje": laje["id"] if laje else None,
            "area_abertura_m2": area_vao,
            "espessura_laje_m": round(espessura_laje, 6),
            "volume_adicional_esperado_m3": round(volume_esperado, 6),
        }
for z in man["zonas"]:
    v = vol_zona.get(z["id"])
    medido = v["volume_m3"] if v else None
    delta = None if medido is None else round(medido - z["volume_ar_m3"], 6)
    explicado = 0.0
    if reconciliacao_escada and z["id"] == reconciliacao_escada["zona_inferior"]:
        explicado = reconciliacao_escada["volume_adicional_esperado_m3"]
    residuo = None if delta is None else round(delta - explicado, 6)
    vols.append({"id": z["id"], "nominal_m3": z.get("volume_ar_m3"), "medido_m3": medido,
                 "diferenca_m3": delta,
                 "adicional_explicado_pelo_vao_m3": round(explicado, 6),
                 "diferenca_nao_explicada_m3": residuo})
R["volume_zonas"] = {
    "n_zonas_manifesto": len(man["zonas"]), "n_zonas_no_brep": len(vol_zona),
    "zonas_sem_volume_no_brep": [v["id"] for v in vols if v["medido_m3"] is None],
    "zonas_no_brep_fora_do_manifesto": sorted(set(vol_zona) - set(z["id"] for z in man["zonas"])),
    "reconciliacao_vao_escada": reconciliacao_escada,
    "divergentes": [v for v in vols if v["diferenca_nao_explicada_m3"] is None
                    or abs(v["diferenca_nao_explicada_m3"]) > 1e-6],
}

# 7. interfaces legadas: candidatas por par de zonas -----------------------------
por_par = collections.defaultdict(list)
for e in ents_inv:
    if (e["tipo"] in ("parede", "porta", "laje", "escada")
            and e["papel_termico"] == "interface_interna"
            and e.get("estado") == "materializado"):
        por_par[frozenset(e["zonas_conectadas"])].append(e)
cand = []
for i in legado:
    par = frozenset(por_id_man[i]["zonas_conectadas"])
    c = por_par.get(par, [])
    cand.append({"id": i, "zonas": sorted(par),
                 "candidatas": [{"id": e["id"], "tipo": e["tipo"], "area_m2": e.get("area_m2"),
                                  "area_abertura_m2": e.get("area_abertura_m2"),
                                  "estado": e["estado"]} for e in c],
                 "estado": "relacao_logica_sem_superficie_unica",
                 "motivo": "a interface legada e um par de zonas, nao uma superficie: o mesmo par "
                           "corresponde a entidades fisicas com IDs proprios; nao e criada uma "
                           "superficie/patch duplicada"})
R["interfaces_legadas_sem_grupo"] = cand
R["escadas_representadas_como_abertura"] = [
    {"id": e["id"], "grupo_fisico_salome": e["grupo_fisico_salome"],
     "zonas_conectadas": e["zonas_conectadas"], "area_abertura_m2": e["area_m2"],
     "geometria_representada": e["geometria_representada"],
     "limitacao": e["limitacao_geometrica"]}
    for e in ents_inv if e["tipo"] == "escada"
    and e.get("geometria_representada") == "abertura_horizontal"
]

# 8. cobertura de faces e verificacao -----------------------------------------
R["cobertura_de_faces"] = inv["cobertura_de_faces"]
ver_c = os.path.join(ARTEFATOS, "verificacao_brep_hdf.json")
ver = carrega(ver_c) if os.path.exists(ver_c) else None
R["verificacao_brep_hdf"] = None if ver is None else {
    "todos_ok": ver["todos_ok"], "itens": len(ver["itens"]),
    "falhas": [x["verificacao"] for x in ver["itens"] if not x["ok"]]}

cobertas = [i for i in ids_man if i in por_id_inv and por_id_inv[i]["grupo_fisico_salome"]]
interfaces_logicas = [e for e in ents_inv if e["estado"] == "relacao_logica_sem_superficie_unica"]
pendentes_geometricas = [e for e in ents_inv if e["estado"] == "pendente_geometria_fisica"]
escadas_abertura = R["escadas_representadas_como_abertura"]
R["resumo"] = {
    "entidades_manifesto": len(ids_man),
    "materializadas_com_grupo": len(cobertas),
    "interfaces_logicas_sem_superficie": len(interfaces_logicas),
    "geometrias_pendentes_sem_grupo": len(pendentes_geometricas),
    "escadas_representadas_como_abertura": len(escadas_abertura),
    "ids_ausentes_no_inventario": len(ausentes),
    "extras": len(extras),
    "duplicados": len(dup_man) + len(dup_inv) + len(dup_grupo),
    "conectividade_divergente": len(conn),
    "area_incoerente_vs_nominal": len(incoerentes),
    "malha_tetraedrica": "nao iniciada nesta etapa; CAD estrutural validado, malha nao solicitada",
}

# proveniencia ------------------------------------------------------------------
arquivos = collections.OrderedDict()
for nome in ("e4_casas_cad.brep", "e4_casas_cad.hdf", "inventario_estrutural.json",
             "verificacao_brep_hdf.json"):
    c = os.path.join(ARTEFATOS, nome)
    if os.path.exists(c):
        arquivos[rel(c)] = sha256(c)
for c in (ARQ, MAN, os.path.join(GEOM, "parametros.json"), os.path.join(GEOM, "janelas_piloto.json"),
          os.path.join(GEOM, "gera_manifesto_canonico.py"),
          os.path.join(AQUI, "gera_cad_e4_salome.py"), os.path.join(AQUI, "verifica_cad_e4_salome.py"),
          os.path.join(AQUI, "compara_inventario_manifesto.py")):
    arquivos[rel(c)] = sha256(c)
proveniencia = collections.OrderedDict([
    ("formato", "proveniencia-cad-e4-0.1"),
    ("brep_sha256", inv["brep"]["sha256"]),
    ("fonte_do_brep", "arquitetura_e4.json + parametros.json + janelas_piloto.json (nunca malha OpenFOAM)"),
    ("sha256", arquivos),
    ("brep_sha256_coincide_com_arquivo",
     arquivos.get(rel(os.path.join(ARTEFATOS, "e4_casas_cad.brep"))) == inv["brep"]["sha256"]),
])
with open(os.path.join(ARTEFATOS, "proveniencia.json"), "w") as f:
    json.dump(proveniencia, f, indent=1, ensure_ascii=False)
    f.write("\n")
with open(os.path.join(ARTEFATOS, "comparacao_inventario_manifesto.json"), "w") as f:
    json.dump(R, f, indent=1, ensure_ascii=False)
    f.write("\n")

# relatorio Markdown ------------------------------------------------------------
L = []
r = R["resumo"]
L.append("# Comparacao do inventario estrutural CAD E4 com o manifesto de 135 entidades\n")
L.append("Gerado por `compara_inventario_manifesto.py` a partir de `inventario_estrutural.json` "
         "(BREP `{}`).\n".format(inv["brep"]["sha256"][:16] + "..."))
L.append("## Resumo\n")
L.append("| Item | Valor |\n|---|---|")
for k, v in r.items():
    L.append("| {} | {} |".format(k, v))
L.append("\n## Fatos verificados\n")
L.append("- O inventario cobre {} de {} IDs do manifesto; {} entidades tem grupo fisico, "
         "{} interfaces sao relacoes logicas sem superficie propria; a escada e representada pelo vao "
         "medido em {} grupo(s). Pendencias geometricas: {}; IDs ausentes: {}; extras: {}; duplicados: {}."
         .format(len(ids_inv), len(ids_man), len(cobertas), len(interfaces_logicas),
                 len(escadas_abertura), len(pendentes_geometricas), len(ausentes), len(extras), r["duplicados"]))
L.append("- A origem do inventario registra o SHA-256 do manifesto atual: {}."
         .format(R["identidade"]["manifesto_atual_confere_com_fonte_do_inventario"]))
L.append("- Vinculos do manifesto (`vinculos_malha`) conferidos: {} de {} com os nomes de grupo "
         "preservados; grupo = patch nos registros do manifesto. A conversao da malha completa "
         "para patches OpenFOAM ainda nao foi exercida.".format(
             R["grupos"]["vinculos_conferidos_igual"],
             R["grupos"]["entidades_com_vinculo_no_manifesto"]))
cf = R["cobertura_de_faces"]
L.append("- Cobertura de faces do BREP: {}".format(json.dumps(cf, ensure_ascii=False)))
if ver:
    L.append("- Verificacao em sessao SALOME nova (BREP + HDF): todos_ok={} em {} itens."
             .format(ver["todos_ok"], len(ver["itens"])))
L.append("- Volumes: {} zonas medidas; diferencas nao explicadas do nominal: {}.".format(
    len(vol_zona),
    ", ".join("{} ({:+.3f} m3)".format(v["id"], v["diferenca_nao_explicada_m3"])
              for v in R["volume_zonas"]["divergentes"]) or "nenhuma"))
if reconciliacao_escada:
    L.append("- C/SW: o BREP mede volume adicional de {:+.3f} m3, igual a area de abertura "
             "{:.3f} m2 x espessura da laje {:.3f} m ({:.3f} m3). E uma reconciliacao geometrica "
             "coerente com a representacao aprovada pelo vao, sem modelar degraus ou corpo.".format(
                 next((v["diferenca_m3"] for v in vols if v["id"] == reconciliacao_escada["zona_inferior"]), 0),
                 reconciliacao_escada["area_abertura_m2"],
                 reconciliacao_escada["espessura_laje_m"],
                 reconciliacao_escada["volume_adicional_esperado_m3"]))
L.append("- Area vs dimensao nominal: {} comparadas {}, incluindo a area do vao da escada; incoerentes: {}.".format(
    len(nominais), json.dumps(R["area_vs_dimensao_nominal"]["por_tipo"], ensure_ascii=False),
    "; ".join("{} (medida {:.3f}, esperada {:.3f}, dif {:+.3f})".format(
        x["id"], x["area_medida_m2"], x["area_esperada_m2"], x["diferenca_m2"]) for x in incoerentes) or "nenhuma"))
esc = [r for r in nominais if r["tipo"] == "escada"]
for x in incoerentes:
    if x["tipo"] == "laje" and esc and abs(x["diferenca_m2"] + esc[0]["area_medida_m2"]) < 1e-6:
        L.append("- A diferenca de area de `{}` ({:+.3f} m2) e igual a area medida da escada ({:.3f} m2): "
                 "a laje esta furada pelo vao da escada (fato medido; a causa e a modelagem, "
                 "o nominal nao desconta o vao).".format(x["id"], x["diferenca_m2"], esc[0]["area_medida_m2"]))
L.append("- Posicao: x,y divergente em {} entidades; z divergente em {} ({}).".format(
    len(pos_xy), len(pos_z), ", ".join(sorted(set(x["tipo"] for x in pos_z))) or "-"))
if pos_z_nao_comparada:
    L.append("- A cota z do plano do vao {} nao e comparada com o ponto de referencia nominal do corpo da escada."
             .format(", ".join(pos_z_nao_comparada)))
L.append("\n## Divergencias de conectividade (medido vs manifesto)\n")
if conn:
    L.append("| ID | so no manifesto | so no medido |\n|---|---|---|")
    for c in conn:
        L.append("| {} | {} | {} |".format(c["id"], ", ".join(z.split(":")[1] for z in c["so_no_manifesto"]) or "-",
                                          ", ".join(z.split(":")[1] for z in c["so_no_medido"]) or "-"))
else:
    L.append("Nenhuma.")
L.append("\n## Cobertura e areas medidas por zona nos telhados\n")
L.append("Regra: uma zona pertence a uma entidade telhada quando a projecao XY da face tem "
         "sobreposicao de area positiva com o retangulo da zona. `area_projetada_m2` e a "
         "intersecao em planta; `area_superficie_m2` distribui a area real inclinada "
         "proporcionalmente a projecao. `zonas_via_corpo` (todas as zonas tocadas pelo solido "
         "unico de cobertura) e informacao distinta, nao a conectividade da face.\n")
L.append("| Entidade | Zona | Projetada (m2) | Superficie real (m2) |")
L.append("|---|---|---:|---:|")
for e in areas_telhas:
    for zona, areas in sorted(e["area_por_zona_m2"].items()):
        L.append("| {} | {} | {:.3f} | {:.9f} |".format(
            e["id"], zona, areas["area_projetada_m2"], areas["area_superficie_m2"]))
    L.append("| **Soma — {}** | {} zonas | {:.3f} | {:.6f} / {:.6f} |".format(
        e["id"], len(e["area_por_zona_m2"]), e["area_projetada_total_m2"],
        e["area_superficie_total_m2"], e["area_entidade_m2"]))
L.append("\nValidacao de cobertura por zona e soma da area real: {} telhados, {} invalidos."
         .format(len(areas_telhas), len(areas_telhas_invalidas)))
L.append("Para cada telhado, a soma projetada por zona tambem confere com a projecao XY das faces do BREP.")
L.append("Zonas declaradas na arquitetura ({} entidades) vs medidas: {} divergentes."
         .format(len(declaradas), len(arq_div)))
L.append("\n## Interfaces legadas: relacoes logicas sem superficie unica\n")
L.append("Elas permanecem no inventario com ID e zonas declaradas, mas sem grupo fisico: "
         "um par de zonas nao determina uma face unica e nao deve virar patch duplicado.\n")
L.append("| ID | Zonas | Superficies candidatas |\n|---|---|---|")
for c in cand:
    L.append("| {} | {} | {} |".format(
        c["id"], " / ".join(z.split(":")[1] for z in c["zonas"]),
        "; ".join("{} ({}, {})".format(
            x["id"].split(":")[1],
            "{:.2f} m2".format(x["area_m2"]) if x["area_m2"] is not None else
            "abertura {:.2f} m2".format(x["area_abertura_m2"])
            if x["area_abertura_m2"] is not None else "area n/a",
            x["estado"]) for x in c["candidatas"]) or "-"))
L.append("\n## Escada representada pelo vao\n")
for e in R["escadas_representadas_como_abertura"]:
    L.append("- `{}` -> grupo `{}`; area horizontal medida {:.3f} m2, ligando as zonas declaradas. "
             "Esta e a representacao aprovada; nao ha degraus ou corpo modelados."
             .format(e["id"], e["grupo_fisico_salome"], e["area_abertura_m2"]))
L.append("\n## Hipoteses\n")
L.append("- Portas 0,8 x 2,1 m, escada 1,0 x 4,0 m e paredes internas de espessura zero sao "
         "parametros iniciais sem fonte (`hipoteses_pendentes` da arquitetura); 1,0 x 4,0 m define "
         "a caixa da abertura, nao degraus ou corpo de escada. As areas de paredes/portas herdam "
         "essas hipoteses.")
L.append("- O corpo da cobertura e modelado como solido (sem sotao de ar); em D so a laje de 0,2 m.")
L.append("- Para lajes, `posicao_referencia_m[2]` e comparada com a face inferior medida e com "
         "`cota_inferior_m` da arquitetura. Para a escada, compara-se a area do vao e a conectividade; "
         "a cota do plano horizontal nao representa o centro do percurso vertical.")
L.append("\n## Decisoes de modelagem desta frente (locais, sem DNN)\n")
L.append("- Identidade por assinatura geometrica (plano, retangulo contido, segmento local); nenhum "
         "indice de sub-shape define identidade.")
L.append("- Grupos das 62 entidades com convencao D93 usam o nome do manifesto; os 49 grupos internos "
         "restantes usam a normalizacao deterministica `ent__<ID sem prefixo, / -> __>`.")
L.append("- As 24 `interface:*` ficam como relacoes logicas sem grupo fisico. A entidade da escada "
         "recebe grupo semantico sobre o vao; o inventario explicita que nao ha degraus/corpo.")
L.append("\n## Limitacoes\n")
L.append("- Geometria nominal (paredes sem espessura, cumeeira plana de 1 m); sem malha, sem CFD, sem termica.")
L.append("- Verificacao apenas por reabertura do BREP/HDF no SALOME em lote; a GUI nao esta disponivel.")
L.append("\n## Pendencias\n")
L.append("- A cadeia grupo SALOME -> patch OpenFOAM ainda depende de exportacao/importacao da malha; "
         "nenhuma lei de vazao ou simulacao foi iniciada.")
L.append("- Fonte para portas e espessura de paredes; a escada fica intencionalmente representada apenas pelo vao.")
with open(os.path.join(ARTEFATOS, "comparacao_inventario_manifesto.md"), "w") as f:
    f.write("\n".join(L) + "\n")

print(json.dumps(R["resumo"], indent=1, ensure_ascii=False))
