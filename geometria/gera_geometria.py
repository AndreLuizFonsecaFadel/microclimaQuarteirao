#!/usr/bin/env python3
"""Gera a geometria dos cenarios E0a, E0b e E1 a E4 e um caso OpenFOAM para visualiza-la.

Uso:
    python3 geometria/gera_geometria.py            # todos os cenarios
    python3 geometria/gera_geometria.py E0a E4

Para cada cenario escreve em familias/quarteirao/cenarios/<cenario>/:
    constant/triSurface/<material>.stl   uma superficie por material
    system/blockMeshDict                 caixa do dominio, so para contexto
    system/controlDict
    case.foam                            para abrir o caso no ParaView
    geometria.json                       medidas tiradas dos proprios STL

Os parametros vem de geometria/parametros.json. Python 3.6, so biblioteca
padrao. O solo e coberto por uma grade retilinea que contem todas as
quebras de material, entao as superficies sao conformes entre si.
"""
import hashlib
import json
import os
import sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
CENARIOS = ("E0a", "E0b", "E1", "E2", "E3", "E4")
# casas presentes em cada cenario, na ordem de construcao (D41, D46)
CASAS_POR_CENARIO = {"E0a": "", "E0b": "", "E1": "A", "E2": "AB", "E3": "ABC", "E4": "ABCD"}


def le_parametros():
    with open(os.path.join(RAIZ, "geometria", "parametros.json")) as f:
        dados = json.load(f)
    return {k: v["valor"] for k, v in dados["parametros"].items()}


def le_casas():
    with open(os.path.join(RAIZ, "geometria", "parametros.json")) as f:
        dados = json.load(f)
    return {k: v for k, v in dados["casas"].items() if isinstance(v, dict)}


def casa_geometria(nome, info, p, dim):
    """Pegada, garagem, beiral e cumeeira de uma casa; coordenadas absolutas."""
    meia_larg = p["rua_pista_m"] / 2.0 + p["calcada_m"]
    xl = dim["quarteirao_x"][0] + info["lote"] * p["lote_frente_m"]
    x0 = xl + p["recuo_lateral_m"]
    x1 = x0 + p["casa_largura_m"]
    sinal = 1.0 if info["lado"] == "norte" else -1.0
    y_frente = sinal * (meia_larg + p["recuo_frontal_m"])
    y_fundo = y_frente + sinal * p["casa_profundidade_m"]
    ya, yb = sorted((y_frente, y_fundo))
    ga, gb = sorted((sinal * meia_larg, y_frente))
    h = info["pavimentos"] * (p["pe_direito_m"] + p["espessura_laje_m"])
    sv = p["casa_largura_m"] / 2.0
    cobertura = info.get("cobertura", "telhado_2_aguas")
    if cobertura not in ("telhado_2_aguas", "laje_exposta"):
        raise ValueError("cobertura desconhecida na casa {}: {}".format(nome, cobertura))
    return {
        "nome": nome, "x0": x0, "x1": x1, "xm": 0.5 * (x0 + x1), "ya": ya, "yb": yb,
        "gx0": x0, "gx1": x0 + p["garagem_largura_m"], "gya": ga, "gyb": gb,
        "h": h, "r": p["inclinacao_telhado"] * sv if cobertura == "telhado_2_aguas" else 0.0,
        "sv": sv, "cobertura": cobertura,
        "parte_cobertura": "laje_cobertura" if cobertura == "laje_exposta" else "telhado",
    }


def dimensoes(p):
    """Limites do quarteirao e do dominio, em metros."""
    H = p["altura_referencia_H_m"]
    comp = p["lotes_ao_longo_da_rua"] * p["lote_frente_m"]
    # a rua fica no eixo x; a profundidade do lote conta a partir do fim da calcada
    larg = 2 * p["lote_profundidade_m"] + p["rua_pista_m"] + 2 * p["calcada_m"]
    x_q = comp / 2.0
    y_q = larg / 2.0
    return {
        "quarteirao_x": (-x_q, x_q),
        "quarteirao_y": (-y_q, y_q),
        "x": (-x_q - p["dominio_lateral_em_H"] * H, x_q + p["dominio_lateral_em_H"] * H),
        "y": (-y_q - p["dominio_montante_em_H"] * H, y_q + p["dominio_jusante_em_H"] * H),
        "z": (0.0, H + p["dominio_topo_acima_das_casas_em_H"] * H),
    }


def material(cenario, xc, yc, p, dim, casas=()):
    """Material do solo no ponto (xc, yc); None dentro da pegada de uma casa."""
    for c in casas:
        if c["x0"] < xc < c["x1"] and c["ya"] < yc < c["yb"]:
            return None
        if c["gx0"] < xc < c["gx1"] and c["gya"] < yc < c["gyb"]:
            return "garagem_" + c["nome"]
    if cenario == "E0a":
        return "terreno_grama"
    meia_rua = p["rua_pista_m"] / 2.0
    meia_larg = meia_rua + p["calcada_m"]
    x0, x1 = dim["quarteirao_x"]
    if x0 < xc < x1 and abs(yc) < meia_larg:
        return "rua_asfalto" if abs(yc) < meia_rua else "calcada"
    return "terreno_grama"


def quebras(cenario, p, dim, casas=()):
    xs = [dim["x"][0], dim["x"][1]]
    ys = [dim["y"][0], dim["y"][1]]
    if cenario != "E0a":
        meia_rua = p["rua_pista_m"] / 2.0
        meia_larg = meia_rua + p["calcada_m"]
        xs += list(dim["quarteirao_x"])
        ys += [-meia_larg, -meia_rua, meia_rua, meia_larg]
    for c in casas:
        xs += [c["x0"], c["x1"], c["gx1"]]
        ys += [c["ya"], c["yb"]]
    return sorted(set(xs)), sorted(set(ys))


def superficies_solo(cenario, p, dim, casas=()):
    """Devolve {material: [triangulos]}; triangulo = 3 vertices (x, y, z)."""
    xs, ys = quebras(cenario, p, dim, casas)
    saida = {}
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            xa, xb, ya, yb = xs[i], xs[i + 1], ys[j], ys[j + 1]
            mat = material(cenario, 0.5 * (xa + xb), 0.5 * (ya + yb), p, dim, casas)
            if mat is None:
                continue
            tri = saida.setdefault(mat, [])
            # sentido anti-horario visto de +z: normal para cima
            tri.append(((xa, ya, 0.0), (xb, ya, 0.0), (xb, yb, 0.0)))
            tri.append(((xa, ya, 0.0), (xb, yb, 0.0), (xa, yb, 0.0)))
    return saida


def normal(v):
    a, b, c = v
    u = [b[k] - a[k] for k in range(3)]
    w = [c[k] - a[k] for k in range(3)]
    n = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]]
    m = sum(q * q for q in n) ** 0.5
    return [q / m for q in n]


def orienta(tri, fora):
    """Inverte o triangulo se sua normal nao aponta para o lado 'fora'."""
    n = normal(tri)
    if sum(n[k] * fora[k] for k in range(3)) < 0:
        return (tri[0], tri[2], tri[1])
    return tri


def quad(a, b, c, d, fora):
    return [orienta((a, b, c), fora), orienta((a, c, d), fora)]


def superficies_casa(c):
    """Paredes, cobertura e piso de uma casa; normais para fora do volume."""
    x0, x1, xm, ya, yb, h, r = c["x0"], c["x1"], c["xm"], c["ya"], c["yb"], c["h"], c["r"]
    sv = c["sv"]
    paredes = []
    paredes += quad((x0, ya, 0), (x0, yb, 0), (x0, yb, h), (x0, ya, h), (-1, 0, 0))
    paredes += quad((x1, ya, 0), (x1, yb, 0), (x1, yb, h), (x1, ya, h), (1, 0, 0))
    for y, s in ((ya, -1), (yb, 1)):
        paredes += quad((x0, y, 0), (x1, y, 0), (x1, y, h), (x0, y, h), (0, s, 0))
        if c["cobertura"] == "telhado_2_aguas":
            paredes.append(orienta(((x0, y, h), (x1, y, h), (xm, y, h + r)), (0, s, 0)))
    if c["cobertura"] == "laje_exposta":
        cobertura = quad((x0, ya, h), (x1, ya, h), (x1, yb, h), (x0, yb, h), (0, 0, 1))
    else:
        cobertura = []
        cobertura += quad((x0, ya, h), (xm, ya, h + r), (xm, yb, h + r), (x0, yb, h), (-r, 0, sv))
        cobertura += quad((x1, ya, h), (xm, ya, h + r), (xm, yb, h + r), (x1, yb, h), (r, 0, sv))
    piso = quad((x0, ya, 0), (x1, ya, 0), (x1, yb, 0), (x0, yb, 0), (0, 0, -1))
    return {
        "casa_{}_paredes".format(c["nome"]): paredes,
        "casa_{}_{}".format(c["nome"], c["parte_cobertura"]): cobertura,
        "casa_{}_piso".format(c["nome"]): piso,
    }


def superficies_casa_com_janelas(c, grupos):
    """Superficies conformes: janelas substituem, nao sobrepoem, a parede."""
    grupos = {nome: dado for nome, dado in grupos.items()
              if dado["casa"] == c["nome"]}
    x0, x1, xm = c["x0"], c["x1"], c["xm"]
    ya, yb, h, r = c["ya"], c["yb"], c["h"], c["r"]
    xs = {x0, x1, xm}
    ys = {ya, yb}
    zs = {0.0, h}
    for dado in grupos.values():
        for lo, hi in dado["caixas_m"]:
            zs.update((lo[2], hi[2]))
            if dado["orientacao"] in ("norte", "sul"):
                xs.update((lo[0], hi[0]))
            else:
                ys.update((lo[1], hi[1]))
    xs, ys, zs = sorted(xs), sorted(ys), sorted(zs)
    saida = {"casa_{}_paredes".format(c["nome"]): []}
    saida.update({nome: [] for nome in grupos})
    parede = saida["casa_{}_paredes".format(c["nome"])]

    def fachada(ori, fixo, coordenadas, sentido):
        eixo = 1 if ori in ("leste", "oeste") else 0
        fora = (sentido, 0, 0) if eixo == 1 else (0, sentido, 0)
        def ponto(t, z):
            return (fixo, t, z) if eixo == 1 else (t, fixo, z)
        for a, b in zip(coordenadas, coordenadas[1:]):
            for z0, z1 in zip(zs, zs[1:]):
                t, z = (a + b) / 2.0, (z0 + z1) / 2.0
                matches = [nome for nome, dado in grupos.items()
                           if dado["orientacao"] == ori
                           for lo, hi in dado["caixas_m"]
                           if lo[eixo] < t < hi[eixo] and lo[2] < z < hi[2]]
                if len(matches) > 1:
                    raise ValueError("janelas sobrepostas na fachada " + ori)
                destino = saida[matches[0]] if matches else parede
                destino.extend(quad(ponto(a, z0), ponto(b, z0),
                                    ponto(b, z1), ponto(a, z1), fora))

    fachada("oeste", x0, ys, -1)
    fachada("leste", x1, ys, 1)
    fachada("sul", ya, xs, -1)
    fachada("norte", yb, xs, 1)

    def altura_telhado(x):
        return h + r * (1.0 - abs(x - xm) / c["sv"])

    if r:
        for y, sentido in ((ya, -1), (yb, 1)):
            fora = (0, sentido, 0)
            for a, b in zip(xs, xs[1:]):
                base_a, base_b = (a, y, h), (b, y, h)
                topo_a, topo_b = (a, y, altura_telhado(a)), (b, y, altura_telhado(b))
                if a == x0:
                    parede.append(orienta((base_a, base_b, topo_b), fora))
                elif b == x1:
                    parede.append(orienta((base_a, base_b, topo_a), fora))
                else:
                    parede.extend(quad(base_a, base_b, topo_b, topo_a, fora))

    cobertura = []
    piso = []
    for a, b in zip(xs, xs[1:]):
        fora = ((-r, 0, c["sv"]) if b <= xm else (r, 0, c["sv"]))
        for d, e in zip(ys, ys[1:]):
            cobertura.extend(quad(
                (a, d, altura_telhado(a)), (b, d, altura_telhado(b)),
                (b, e, altura_telhado(b)), (a, e, altura_telhado(a)), fora))
            piso.extend(quad((a, d, 0), (b, d, 0), (b, e, 0),
                             (a, e, 0), (0, 0, -1)))
    saida["casa_{}_{}".format(c["nome"], c["parte_cobertura"])] = cobertura
    saida["casa_{}_piso".format(c["nome"])] = piso
    return saida


def volume_assinado(tri):
    """Volume por soma de tetraedros com a origem; positivo se normais para fora."""
    v = 0.0
    for (a, b, c) in tri:
        v += (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0])
              + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6.0
    return v


def escreve_stl(caminho, nome, triangulos):
    with open(caminho, "w") as f:
        f.write("solid {}\n".format(nome))
        for v in triangulos:
            f.write("  facet normal {:.6f} {:.6f} {:.6f}\n    outer loop\n".format(*normal(v)))
            for (x, y, z) in v:
                f.write("      vertex {:.6f} {:.6f} {:.6f}\n".format(x, y, z))
            f.write("    endloop\n  endfacet\n")
        f.write("endsolid {}\n".format(nome))


def le_stl(caminho):
    """Le o STL ASCII de volta, para medir o que de fato foi escrito."""
    tri, atual = [], []
    with open(caminho) as f:
        for linha in f:
            t = linha.split()
            if t and t[0] == "vertex":
                atual.append(tuple(float(c) for c in t[1:4]))
                if len(atual) == 3:
                    tri.append(tuple(atual))
                    atual = []
    return tri


def area_e_caixa(tri):
    area = 0.0
    pts = []
    for (a, b, c) in tri:
        u = [b[k] - a[k] for k in range(3)]
        v = [c[k] - a[k] for k in range(3)]
        cx = u[1] * v[2] - u[2] * v[1]
        cy = u[2] * v[0] - u[0] * v[2]
        cz = u[0] * v[1] - u[1] * v[0]
        area += 0.5 * (cx * cx + cy * cy + cz * cz) ** 0.5
        pts.extend((a, b, c))
    caixa = [[min(q[k] for q in pts) for k in range(3)], [max(q[k] for q in pts) for k in range(3)]]
    return area, caixa


def md5(caminho):
    h = hashlib.md5()
    with open(caminho, "rb") as f:
        h.update(f.read())
    return h.hexdigest()


CABECALHO = """FoamFile
{{
    version     2.0;
    format      ascii;
    class       dictionary;
    object      {};
}}
"""


def escreve_blockmesh(caminho, p, dim, celulas):
    (x0, x1), (y0, y1), (z0, z1) = dim["x"], dim["y"], dim["z"]
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
         (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    with open(caminho, "w") as f:
        f.write(CABECALHO.format("blockMeshDict"))
        f.write("\n// Malha de fundo (8 m), igual nos seis cenarios: base do snappyHexMesh (D49).\n")
        f.write("// Gerado por geometria/gera_geometria.py; nao editar a mao.\n\n")
        f.write("scale 1;\n\nvertices\n(\n")
        for q in v:
            f.write("    ({:g} {:g} {:g})\n".format(*q))
        f.write(");\n\nblocks\n(\n    hex (0 1 2 3 4 5 6 7) ({} {} {}) simpleGrading (1 1 1)\n);\n\n".format(*celulas))
        f.write("edges ();\n\nboundary\n(\n")
        faces = [
            ("terreno_grama", "wall", "(0 3 2 1)"),
            ("topo", "patch", "(4 5 6 7)"),
            ("sul", "patch", "(0 1 5 4)"),
            ("norte", "patch", "(3 7 6 2)"),
            ("oeste", "patch", "(0 4 7 3)"),
            ("leste", "patch", "(1 2 6 5)"),
        ]
        for nome, tipo, face in faces:
            f.write("    {}\n    {{\n        type {};\n        faces ({});\n    }}\n".format(nome, tipo, face))
        f.write(");\n\nmergePatchPairs ();\n")


def escreve_controldict(caminho, precisao=None):
    with open(caminho, "w") as f:
        f.write(CABECALHO.format("controlDict"))
        f.write("\napplication     blockMesh;\nstartFrom       startTime;\nstartTime       0;\n"
                "stopAt          endTime;\nendTime         1;\ndeltaT          1;\n"
                "writeControl    timeStep;\nwriteInterval   1;\n")
        if precisao is not None:
            f.write("writePrecision {};\n".format(precisao))


def escreve_fv_minimos(pasta):
    """fvSchemes e fvSolution vazios de conteudo: o checkMesh exige que existam."""
    with open(os.path.join(pasta, "fvSchemes"), "w") as f:
        f.write(CABECALHO.format("fvSchemes"))
        f.write("\nddtSchemes { default steadyState; }\ngradSchemes { default Gauss linear; }\n"
                "divSchemes { default none; }\nlaplacianSchemes { default Gauss linear corrected; }\n"
                "interpolationSchemes { default linear; }\nsnGradSchemes { default corrected; }\n")
    with open(os.path.join(pasta, "fvSolution"), "w") as f:
        f.write(CABECALHO.format("fvSolution"))
        f.write("\nsolvers {}\n")


def gera(cenario, p, destino=None, grupos_janelas=None, config_janelas=None):
    dim = dimensoes(p)
    pasta = (os.path.join(destino, cenario) if destino else
             os.path.join(RAIZ, "familias", "quarteirao", "cenarios", cenario))
    if destino and os.path.exists(pasta) and os.listdir(pasta):
        raise ValueError("destino de geometria nao esta vazio: " + pasta)
    tri_dir = os.path.join(pasta, "constant", "triSurface")
    for d in (tri_dir, os.path.join(pasta, "system")):
        os.makedirs(d, exist_ok=True)
    for antigo in os.listdir(tri_dir):
        if antigo.endswith(".stl"):
            os.remove(os.path.join(tri_dir, antigo))

    celula = p["celula_contexto_m"]
    celulas = []
    for eixo in ("x", "y", "z"):
        n = (dim[eixo][1] - dim[eixo][0]) / celula
        if abs(n - round(n)) > 1e-9:
            sys.exit("celula_contexto_m nao divide o eixo {}: {} celulas".format(eixo, n))
        celulas.append(int(round(n)))

    todas = le_casas()
    casas = [casa_geometria(n, todas[n], p, dim) for n in CASAS_POR_CENARIO[cenario]]
    conjuntos = dict(superficies_solo(cenario, p, dim, casas))
    for c in casas:
        conjuntos.update(superficies_casa(c) if grupos_janelas is None else
                         superficies_casa_com_janelas(c, grupos_janelas))
        if grupos_janelas is not None:
            hull_dir = os.path.join(pasta, "constant", "triSurfaceHull")
            os.makedirs(hull_dir, exist_ok=True)
            for nome, tri in superficies_casa(c).items():
                if not nome.endswith("_piso"):
                    escreve_stl(os.path.join(hull_dir, nome + ".stl"), nome, tri)

    superficies = {}
    for mat, tri in sorted(conjuntos.items()):
        caminho = os.path.join(tri_dir, mat + ".stl")
        escreve_stl(caminho, mat, tri)
        lido = le_stl(caminho)
        medido, caixa = area_e_caixa(lido)
        superficies[mat] = {
            "arquivo": os.path.relpath(caminho, pasta),
            "triangulos": len(tri),
            "area_m2": round(medido, 6),
            "caixa_min": caixa[0],
            "caixa_max": caixa[1],
            "md5": md5(caminho),
        }

    escreve_blockmesh(os.path.join(pasta, "system", "blockMeshDict"), p, dim, celulas)
    escreve_controldict(os.path.join(pasta, "system", "controlDict"),
                        12 if grupos_janelas is not None else None)
    escreve_fv_minimos(os.path.join(pasta, "system"))
    open(os.path.join(pasta, "case.foam"), "w").close()

    area_dominio = (dim["x"][1] - dim["x"][0]) * (dim["y"][1] - dim["y"][0])
    area_pegadas = sum((c["x1"] - c["x0"]) * (c["yb"] - c["ya"]) for c in casas)
    area_garagens = sum((c["gx1"] - c["gx0"]) * (c["gyb"] - c["gya"]) for c in casas)
    esperado = {}
    if cenario == "E0a":
        esperado["terreno_grama"] = area_dominio
    else:
        comp = dim["quarteirao_x"][1] - dim["quarteirao_x"][0]
        esperado["rua_asfalto"] = comp * p["rua_pista_m"]
        esperado["calcada"] = 2 * comp * p["calcada_m"]
        esperado["terreno_grama"] = (area_dominio - esperado["rua_asfalto"] - esperado["calcada"]
                                     - area_pegadas - area_garagens)
    for c in casas:
        L = c["yb"] - c["ya"]
        W = c["x1"] - c["x0"]
        esperado["garagem_" + c["nome"]] = (c["gx1"] - c["gx0"]) * (c["gyb"] - c["gya"])
        esperado["casa_{}_piso".format(c["nome"])] = W * L
        nome_cobertura = "casa_{}_{}".format(c["nome"], c["parte_cobertura"])
        esperado[nome_cobertura] = (W * L if c["cobertura"] == "laje_exposta"
                                    else 2 * L * (c["sv"] ** 2 + c["r"] ** 2) ** 0.5)
        esperado["casa_{}_paredes".format(c["nome"])] = 2 * L * c["h"] + 2 * W * c["h"] + 2 * 0.5 * W * c["r"]
        if grupos_janelas is not None:
            for nome, dado in grupos_janelas.items():
                if dado["casa"] == c["nome"]:
                    area = len(dado["caixas_m"]) * config_janelas["largura_m"] * config_janelas["altura_m"]
                    esperado[nome] = area
                    esperado["casa_{}_paredes".format(c["nome"])] -= area
    conferencia = {}
    for mat, e in esperado.items():
        m = superficies[mat]["area_m2"]
        conferencia[mat] = {"esperado_m2": round(e, 6), "medido_m2": m, "ok": abs(m - e) < 1e-4}
    # solo + pisos das casas cobrem o dominio inteiro; pisos nao entram no solo
    soma = sum(s["area_m2"] for k, s in superficies.items() if not k.startswith(("casa_",)) or k.endswith("_piso"))
    conferencia["soma_igual_ao_dominio"] = abs(soma - area_dominio) < 1e-4

    volumes = {}
    for c in casas:
        tri = []
        for sufixo in ("paredes", c["parte_cobertura"], "piso"):
            tri += le_stl(os.path.join(tri_dir, "casa_{}_{}.stl".format(c["nome"], sufixo)))
        if grupos_janelas is not None:
            for nome, dado in grupos_janelas.items():
                if dado["casa"] == c["nome"]:
                    tri += le_stl(os.path.join(tri_dir, nome + ".stl"))
        W, L = c["x1"] - c["x0"], c["yb"] - c["ya"]
        esp = W * L * c["h"] + 0.5 * W * c["r"] * L
        med = volume_assinado(tri)
        volumes[c["nome"]] = {"esperado_m3": round(esp, 6), "medido_m3": round(med, 6),
                              "cumeeira_m": round(c["h"] + c["r"], 4), "beiral_m": round(c["h"], 4),
                              "ok": abs(med - esp) < 1e-4}
    conferencia_volume = volumes

    manifesto = {
        "cenario": cenario,
        "casas": "".join(CASAS_POR_CENARIO[cenario]),
        "gerado_por": "geometria/gera_geometria.py",
        "parametros": "geometria/parametros.json",
        "convencao_eixos": "x leste, y norte, z cima; origem no centro do quarteirao, ao nivel do solo",
        "dominio_x_m": dim["x"], "dominio_y_m": dim["y"], "dominio_z_m": dim["z"],
        "quarteirao_x_m": dim["quarteirao_x"], "quarteirao_y_m": dim["quarteirao_y"],
        "celulas_blockMesh_contexto": celulas,
        "superficies": superficies,
        "conferencia_de_area": conferencia,
        "conferencia_de_volume_por_casa": conferencia_volume,
    }
    if grupos_janelas is not None:
        manifesto["janelas"] = "geometria/janelas_piloto.json"
        manifesto["janelas_md5"] = md5(os.path.join(
            RAIZ, "geometria", "janelas_piloto.json"))
    with open(os.path.join(pasta, "geometria.json"), "w") as f:
        json.dump(manifesto, f, indent=2, sort_keys=True)
        f.write("\n")
    ok = (all(v["ok"] for k, v in conferencia.items() if isinstance(v, dict))
          and conferencia["soma_igual_ao_dominio"]
          and all(v["ok"] for v in conferencia_volume.values()))
    print("{}: {} superficies, casas '{}', soma solo+pisos {:.3f} m2, dominio {:.3f} m2, conferencia {}".format(
        cenario, len(superficies), "".join(CASAS_POR_CENARIO[cenario]), soma, area_dominio, "OK" if ok else "FALHOU"))
    return ok


def main():
    args = sys.argv[1:]
    usar_janelas = "--janelas" in args
    alvos = []
    destino = None
    for arg in args:
        if arg == "--janelas":
            continue
        if arg.startswith("--destino="):
            destino = os.path.abspath(arg.split("=", 1)[1])
        elif arg.startswith("--"):
            sys.exit("opcao desconhecida: " + arg)
        else:
            alvos.append(arg)
    if usar_janelas and not destino:
        sys.exit("--janelas requer --destino para preservar os casos existentes")
    alvos = alvos or list(CENARIOS)
    p = le_parametros()
    grupos = config = None
    if usar_janelas:
        import gera_janelas_piloto as jp
        config = jp.configura()
        grupos = jp.janelas(config)
    ok = True
    for c in alvos:
        if c not in CENARIOS:
            sys.exit("cenario desconhecido: {} (validos: {})".format(c, ", ".join(CENARIOS)))
        ok = gera(c, p, destino, grupos, config) and ok
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
