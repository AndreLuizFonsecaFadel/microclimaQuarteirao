#!/usr/bin/env python3
"""Desenha campos de superficie das casas a partir de uma rodada decomposta."""
import argparse
import datetime
import json
import math
import os
import re
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import colors
from matplotlib.cm import ScalarMappable
from matplotlib.ticker import FormatStrFormatter
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(RAIZ, "malha"))
import confere_malha
import gera_vistas_sol_sombra
import rosa_dos_ventos


QUADRANTES = ("SO", "NO", "SE", "NE")
# Caixa de refino de nivel 3 da geometria D101/E4: quarteirao de referencia
# x=[-12, 12], y=[-36, 36] com margem de 10 m.  E' a primeira malha (a mais
# proxima das edificacoes) definida em malha/parametros_malha.json.
PRIMEIRA_MALHA_XY = (-22.0, 22.0, -46.0, 46.0)
# A vista Norte acima parte do observador ao sul e avanca 30 graus para leste;
# a invertida parte do norte e avanca 30 graus para oeste. Os angulos seguem a
# convencao de azimute do mplot3d.
AZIMUTE_NORTE_ACIMA = -60
AZIMUTE_SUL_ACIMA = 120
ELEVACAO_OBSERVADOR = 25
DISTANCIA_OBSERVADOR = 3.4


def identifica_casas(superficies):
    limites = {}
    for nome, vertices, _, _ in superficies:
        partes = nome.split("_")
        if partes[0] != "casa":
            continue
        if len(partes) < 3:
            raise ValueError("patch de casa invalido: " + nome)
        coordenadas = limites.setdefault(partes[1], [[], []])
        for ponto in vertices:
            for eixo in (0, 1):
                coordenadas[eixo].append(ponto[eixo])
    casas = {}
    for nome, coordenadas in limites.items():
        x, y = [(min(valores) + max(valores)) / 2.0 for valores in coordenadas]
        if abs(x) < 1e-8 or abs(y) < 1e-8:
            raise ValueError("posicao cardinal ambigua para casa " + nome)
        casas[nome] = ("N" if y > 0 else "S") + ("E" if x > 0 else "O")
    if len(set(casas.values())) != len(casas):
        raise ValueError("mais de uma casa no mesmo quadrante do quarteirao")
    return casas


def rotulo_zona(nome, casas):
    m = re.fullmatch(r"(\S+) (terreo|superior)_q([0-3])", nome)
    if not m:
        raise ValueError("zona de quadrante desconhecida: " + nome)
    casa, pavimento, quadrante = m.groups()
    if casa not in casas:
        raise ValueError("casa ausente na geometria: " + casa)
    return "{}-{}/{}".format(casas[casa], "T" if pavimento == "terreo" else "S",
                             QUADRANTES[int(quadrante)])


def desenha_rosa(eixo, centro, raio):
    x, y = centro
    z = 0.05
    vertices = [(px, py, z) for px, py in rosa_dos_ventos.vertices_rosa(x, y, raio)]
    eixo.add_collection3d(Poly3DCollection(
        [vertices], facecolors=[(1, 1, 1, 0.7)],
        edgecolors=[(0.15, 0.15, 0.15, 0.7)], linewidths=1))
    for dx, dy, letra in rosa_dos_ventos.CARDINAIS:
        eixo.text(x + dx * raio * 1.25, y + dy * raio * 1.25, z,
                  letra, color="0.15", alpha=0.8, fontsize=11,
                  ha="center", va="center", fontweight="bold")


def vento_referencia(caso):
    with open(os.path.join(caso, "0", "U")) as arquivo:
        texto = arquivo.read()
    bloco = re.search(r"(?m)^\s*sul\s*\{([^{}]*)\}", texto)
    if not bloco or not re.search(r"\btype\s+atmBoundaryLayerInletVelocity\s*;", bloco.group(1)):
        raise ValueError("entrada atmosferica sul ausente em 0/U")
    corpo = bloco.group(1)

    def entrada(chave):
        m = re.search(r"\b" + chave + r"\s+(?:constant\s+)?([^;]+);", corpo)
        if not m:
            raise ValueError(chave + " ausente na entrada sul")
        return m.group(1).strip()

    direcao = entrada("flowDir").strip("()").split()
    if len(direcao) != 3 or tuple(float(v) for v in direcao) != (0.0, 1.0, 0.0):
        raise ValueError("direcao de entrada diferente de sul para norte")
    velocidade, altura = float(entrada("Uref")), float(entrada("Zref"))
    if not (math.isfinite(velocidade) and velocidade > 0 and
            math.isfinite(altura) and altura > 0):
        raise ValueError("vento de referencia invalido")
    texto = "Vento de entrada: sul → norte | Uref = {:g} m/s a {:g} m".format(
        velocidade, altura)
    manifesto = os.path.join(caso, "vento_congelado.json")
    if os.path.isfile(manifesto):
        with open(manifesto) as arquivo:
            tempo = json.load(arquivo)["tempo_vento_s"]
        if not math.isfinite(tempo) or tempo < 0:
            raise ValueError("tempo de vento congelado invalido")
        texto += " | campo fixo da referencia em t = {:g} s".format(tempo)
    return texto


def le_superficies(caso, tempo):
    with open(os.path.join(caso, "system", "decomposeParDict")) as arquivo:
        texto = arquivo.read()
    m = re.search(r"\bnumberOfSubdomains\s+(\d+)\s*;", texto)
    if not m or int(m.group(1)) < 1:
        raise ValueError("numero de subdominios ausente")
    superficies = []
    for i in range(int(m.group(1))):
        processador = os.path.join(caso, "processor{}".format(i))
        pm = os.path.join(processador, "constant", "polyMesh")
        pontos = confere_malha.le_pontos(pm)
        faces = confere_malha.le_todas_as_faces(pm)
        campos = {
            nome: gera_vistas_sol_sombra.campo_patches(
                os.path.join(processador, tempo, nome))
            for nome in ("T", "qprimaryRad_0")
        }
        for nome, inicio, quantidade in confere_malha.le_boundary(pm):
            if not (nome.startswith("casa_") or nome.startswith("garagem_") or nome in (
                    "terreno_grama", "rua_asfalto", "calcada")) or not quantidade:
                continue
            valores = []
            for campo in ("T", "qprimaryRad_0"):
                if nome not in campos[campo]:
                    raise ValueError("{} ausente em {}".format(campo, nome))
                v = campos[campo][nome]
                if isinstance(v, float):
                    v = [v] * quantidade
                if len(v) != quantidade or not all(math.isfinite(x) for x in v):
                    raise ValueError("valores invalidos em {}: {}".format(nome, campo))
                valores.append(v)
            if inicio < 0 or inicio + quantidade > len(faces):
                raise ValueError("intervalo de faces invalido em " + nome)
            for face, temperatura, solar in zip(
                    faces[inicio:inicio + quantidade], *valores):
                if solar > 1e-6:
                    raise ValueError("sinal solar inesperado em " + nome)
                superficies.append((nome, [pontos[j] for j in face],
                                    temperatura - 273.15, max(0.0, -solar)))
    if not superficies:
        raise ValueError("nenhuma superficie de casa encontrada")
    return superficies


def recorta_primeira_malha(superficies):
    """Mantem edificacoes e faces de piso cujo centro cai no refino nivel 3."""
    xmin, xmax, ymin, ymax = PRIMEIRA_MALHA_XY
    resultado = []
    for face in superficies:
        nome, vertices = face[0], face[1]
        if nome.startswith("casa_") or nome.startswith("garagem_"):
            resultado.append(face)
            continue
        centro_x = sum(ponto[0] for ponto in vertices) / len(vertices)
        centro_y = sum(ponto[1] for ponto in vertices) / len(vertices)
        if xmin <= centro_x <= xmax and ymin <= centro_y <= ymax:
            resultado.append(face)
    if not resultado:
        raise ValueError("recorte da primeira malha sem superficies")
    return resultado


def desenha(superficies, grandeza, horario, destino, escala_fixa=None, vento=None):
    superficies = recorta_primeira_malha(superficies)
    indice = 2 if grandeza == "temperatura" else 3
    valores = [face[indice] for face in superficies]
    minimo, maximo = min(valores), max(valores)
    if grandeza == "temperatura":
        vmin = math.floor(minimo * 10) / 10.0
        vmax = math.ceil(maximo * 10) / 10.0
        if vmin == vmax:
            vmin, vmax = vmin - 0.1, vmax + 0.1
        titulo = "Temperatura das superficies: casas e chao"
        unidade = "Temperatura da face externa (°C)"
        detalhe = "Min {:.4f} °C | max {:.4f} °C | amplitude {:.4f} °C".format(
            minimo, maximo, maximo - minimo)
        cmap = plt.get_cmap("coolwarm")
    else:
        vmin, vmax = 0.0, max(1.0, maximo)
        titulo = "Fluxo solar direto absorvido: casas e chao"
        unidade = "Fluxo solar direto absorvido (W/m²)"
        detalhe = "Max {:.2e} W/m²; nao inclui radiacao difusa".format(maximo)
        cmap = plt.get_cmap("inferno")
    if escala_fixa is not None:
        vmin, vmax = escala_fixa
        if not (math.isfinite(vmin) and math.isfinite(vmax) and vmin < vmax
                and vmin <= minimo and maximo <= vmax):
            raise ValueError("escala fixa nao cobre os valores")
    norma = colors.Normalize(vmin=vmin, vmax=vmax)
    figura = plt.figure(figsize=(16, 9))
    vertices = [face[1] for face in superficies]
    limites = [[p[i] for face in vertices for p in face] for i in range(3)]
    for posicao, angulo in ((121, -58), (122, 122)):
        eixo = figura.add_subplot(posicao, projection="3d")
        colecao = Poly3DCollection(
            vertices, facecolors=[cmap(norma(x)) for x in valores],
            edgecolors=[((0.8, 0.8, 0.8, 0.8) if grandeza == "solar"
                         else (0.05, 0.05, 0.05, 0.5))
                        if "_janela_" in f[0] else (0, 0, 0, 0.08)
                        for f in superficies],
            linewidths=0.25)
        eixo.add_collection3d(colecao)
        # Enquadramento da primeira malha de refino, com uma folga curta.
        margem = 2
        centro_x = (min(limites[0]) + max(limites[0])) / 2.0
        centro_y = (min(limites[1]) + max(limites[1])) / 2.0
        alcance = max(max(limites[0]) - min(limites[0]),
                      max(limites[1]) - min(limites[1])) + 2 * margem
        eixo.set_xlim(centro_x - alcance / 2, centro_x + alcance / 2)
        eixo.set_ylim(centro_y - alcance / 2, centro_y + alcance / 2)
        # Sobe discretamente o plano do terreno sem alterar a amplitude
        # vertical, reservando a faixa superior para os textos do video.
        eixo.set_zlim(-0.42 * alcance, 0.58 * alcance)
        if hasattr(eixo, "set_box_aspect"):
            eixo.set_box_aspect((1, 1, 1))
        eixo.view_init(elev=25, azim=angulo)
        eixo.dist = 3.4
        centro = ((max(limites[0]) + 5, min(limites[1]) - 5) if angulo == -58
                  else (min(limites[0]) - 5, max(limites[1]) + 5))
        desenha_rosa(eixo, centro, 3.5)
        eixo.set_axis_off()
    figura.subplots_adjust(left=0.01, right=0.88, bottom=0.045, top=0.885, wspace=0.02)
    escala = ScalarMappable(norm=norma, cmap=cmap)
    escala.set_array(valores)
    barra = figura.colorbar(escala, ax=figura.axes, fraction=0.032, pad=0.015)
    barra.set_label(unidade)
    figura.suptitle("{} — {} BRT".format(titulo, horario), fontsize=17, y=0.975, zorder=10)
    figura.text(0.5, 0.935, detalhe + " | recorte: primeira malha de refino",
                ha="center", fontsize=11, zorder=10)
    if vento:
        figura.text(0.5, 0.91, vento, ha="center", fontsize=10, zorder=10)
    figura.text(0.5, 0.018, "Teste experimental; nao e previsao fisica validada",
                ha="center", fontsize=10, zorder=10)
    figura.savefig(destino, dpi=120)
    plt.close(figura)


def desenha_rosa_orientacao(figura, invertida):
    """Rosa fixa no canto superior esquerdo, na orientacao da camera."""
    eixo = figura.add_axes([0.018, 0.775, 0.105, 0.135])
    eixo.set_aspect("equal")
    if invertida:
        eixo.set_xlim(6, -6)
        eixo.set_ylim(6, -6)
    else:
        eixo.set_xlim(-6, 6)
        eixo.set_ylim(-6, 6)
    rosa_dos_ventos.desenha_2d(eixo, (0, 0), 3.2)
    eixo.set_axis_off()


def desenha_comparativo(superficies, horario, destino, escalas, vento, invertida=False):
    """Desenha temperatura e insolacao lado a lado, para uma orientacao."""
    superficies = recorta_primeira_malha(superficies)
    if set(escalas) != set(("temperatura", "solar")):
        raise ValueError("escalas de temperatura e solar obrigatorias")
    vertices = [face[1] for face in superficies]
    limites = [[p[i] for face in vertices for p in face] for i in range(3)]
    margem = 2
    centro_x = (min(limites[0]) + max(limites[0])) / 2.0
    centro_y = (min(limites[1]) + max(limites[1])) / 2.0
    alcance = max(max(limites[0]) - min(limites[0]),
                  max(limites[1]) - min(limites[1])) + 2 * margem
    angulo = AZIMUTE_SUL_ACIMA if invertida else AZIMUTE_NORTE_ACIMA
    figura = plt.figure(figsize=(16, 9))
    for posicao, grandeza in enumerate(("temperatura", "solar"), 1):
        indice = 2 if grandeza == "temperatura" else 3
        valores = [face[indice] for face in superficies]
        vmin, vmax = escalas[grandeza]
        if min(valores) < vmin or max(valores) > vmax:
            raise ValueError("escala fixa nao cobre os valores")
        norma = colors.Normalize(vmin=vmin, vmax=vmax)
        cmap = plt.get_cmap("coolwarm" if grandeza == "temperatura" else "inferno")
        eixo = figura.add_subplot(1, 2, posicao, projection="3d")
        eixo.add_collection3d(Poly3DCollection(
            vertices, facecolors=[cmap(norma(x)) for x in valores],
            edgecolors=[((0.8, 0.8, 0.8, 0.8) if grandeza == "solar"
                         else (0.05, 0.05, 0.05, 0.5))
                        if "_janela_" in f[0] else (0, 0, 0, 0.08)
                        for f in superficies], linewidths=0.25))
        eixo.set_xlim(centro_x - alcance / 2, centro_x + alcance / 2)
        eixo.set_ylim(centro_y - alcance / 2, centro_y + alcance / 2)
        eixo.set_zlim(-0.42 * alcance, 0.58 * alcance)
        if hasattr(eixo, "set_box_aspect"):
            eixo.set_box_aspect((1, 1, 1))
        eixo.view_init(elev=ELEVACAO_OBSERVADOR, azim=angulo)
        eixo.dist = DISTANCIA_OBSERVADOR
        eixo.set_title("Temperatura da superficie (°C)" if grandeza == "temperatura"
                       else "Fluxo solar direto absorvido (W/m²)", pad=5)
        eixo.set_axis_off()
        escala = ScalarMappable(norm=norma, cmap=cmap)
        escala.set_array(valores)
        barra = figura.colorbar(escala, ax=eixo, fraction=0.036, pad=0.012)
        barra.set_label("°C" if grandeza == "temperatura" else "W/m²")
    orientacao = "Vista invertida" if invertida else "Norte acima | Leste a direita"
    figura.suptitle("Superficies externas — {} BRT\n{}".format(horario, orientacao),
                    fontsize=17, y=0.975)
    figura.text(0.5, 0.052, vento, ha="center", fontsize=10)
    figura.text(0.5, 0.018, "Recorte: primeira malha de refino | "
                "teste experimental; nao e previsao fisica validada",
                ha="center", fontsize=10)
    figura.subplots_adjust(left=0.035, right=0.985, bottom=0.085, top=0.87, wspace=0.10)
    desenha_rosa_orientacao(figura, invertida)
    figura.savefig(destino, dpi=120)
    plt.close(figura)


def desenha_temperaturas_internas(caso, fim, horario, destino, superficies=None):
    pasta = os.path.join(caso, "termica_trocas")
    arquivos = []
    for nome in os.listdir(pasta):
        m = re.fullmatch(r"troca_(\d+)\.json", nome)
        if m:
            arquivos.append((int(m.group(1)), nome))
    arquivos.sort()
    tempos, series = [], {}
    for indice, nome in arquivos:
        with open(os.path.join(pasta, nome)) as arquivo:
            dados = json.load(arquivo)
        tempo = dados["tempo_transiente_s"]
        if not math.isfinite(tempo) or (tempos and tempo <= tempos[-1] * 60):
            raise ValueError("sequencia termica invalida em " + nome)
        if tempo > fim + 1e-8:
            break
        if indice != len(tempos) + 1:
            raise ValueError("troca termica ausente antes de " + nome)
        temperaturas = {}
        for casa in dados["casas"]:
            for zona in casa.get("zonas", [casa]):
                nome_zona = casa["nome"]
                if "zonas" in casa:
                    nome_zona += " " + zona["nome"]
                valor = zona["temperatura_ar_interno_K"] - 273.15
                if not math.isfinite(valor) or nome_zona in temperaturas:
                    raise ValueError("temperatura de zona invalida em " + nome)
                temperaturas[nome_zona] = valor
        if series and set(temperaturas) != set(series):
            raise ValueError("zonas inconsistentes em " + nome)
        for nome_zona, valor in temperaturas.items():
            series.setdefault(nome_zona, []).append(valor)
        tempos.append(tempo / 60.0)
    if not tempos or not series:
        raise ValueError("nenhuma troca termica disponivel")
    if not math.isclose(tempos[-1] * 60, fim, rel_tol=0.0, abs_tol=1e-6):
        raise ValueError("troca termica final ausente para {} s".format(fim))
    if len(series) > 5:
        tem_quadrantes = all(re.fullmatch(r"\S+ (terreo|superior)_q[0-3]", nome)
                             for nome in series)
        if tem_quadrantes:
            if superficies is None:
                superficies = le_superficies(caso, "{:g}".format(fim))
            casas = identifica_casas(superficies)
        grupos = {}
        for nome, valores in sorted(series.items()):
            grupo = nome.rsplit("_q", 1)[0]
            grupos.setdefault(grupo, []).append((nome, valores))
        figura, eixos = plt.subplots(len(grupos), 1, figsize=(12, max(12, 3.8 * len(grupos))),
                                     sharex=True, squeeze=False)
        for eixo, (grupo, curvas) in zip(eixos[:, 0], sorted(grupos.items())):
            for nome, valores in curvas:
                rotulo = rotulo_zona(nome, casas) if tem_quadrantes else nome.rsplit("_", 1)[-1]
                eixo.plot(tempos, valores, label=rotulo)
            if tem_quadrantes:
                casa, pavimento = grupo.split(" ")
                grupo = "Casa {} ({})\n{}".format(casa, casas[casa], pavimento)
            eixo.set_ylabel(grupo + "\n°C")
            eixo.grid(True, alpha=0.3)
            eixo.legend(ncol=4, loc="best")
        eixos[-1, 0].set_xlabel("Tempo de simulacao (min)")
        explicacao = ("\nNE/NO/SE/SO: posicao da casa / quadrante do aposento; "
                      "T: terreo, S: superior" if tem_quadrantes else "")
        figura.suptitle("Temperaturas internas ate {} BRT\n"
                       "Escalas verticais independentes; teste experimental{}".format(
                           horario, explicacao))
        # Matplotlib 3.0 pode levantar TypeError em tight_layout quando ha
        # muitos paineis/legendas (sotao + solo). Espacamento explicito e
        # deterministico evita abortar o pos-processamento depois dos MP4.
        figura.subplots_adjust(left=0.10, right=0.98, bottom=0.06,
                               top=0.91 if tem_quadrantes else 0.94, hspace=0.48)
    else:
        figura, eixo = plt.subplots(figsize=(12, 6))
        for nome, valores in sorted(series.items()):
            eixo.plot(tempos, valores, label=nome)
        eixo.set_xlabel("Tempo de simulacao (min)")
        eixo.set_ylabel("Temperatura interna do ar (°C)")
        eixo.yaxis.set_major_formatter(FormatStrFormatter("%.8f"))
        eixo.grid(True, alpha=0.3)
        eixo.legend(title="Casa / zona")
        eixo.set_title("Temperaturas internas ate {} BRT\n"
                       "Escala vertical ampliada; teste experimental".format(horario))
        figura.tight_layout()
    figura.savefig(destino, dpi=120)
    plt.close(figura)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("caso")
    parser.add_argument("tempo", help="diretorio de tempo salvo em todos os ranks")
    parser.add_argument("destino")
    args = parser.parse_args()
    tempo = float(args.tempo)
    if not math.isfinite(tempo) or tempo < 0:
        raise ValueError("tempo invalido")
    with open(os.path.join(args.caso, "caso_janelas.json")) as arquivo:
        instante = json.load(arquivo)["instante"]
    inicio = datetime.datetime.strptime(
        instante["data"] + " " + instante["hora_local"], "%Y-%m-%d %H:%M:%S")
    horario = (inicio + datetime.timedelta(seconds=tempo)).strftime("%d/%m/%Y %H:%M:%S")
    superficies = le_superficies(args.caso, args.tempo)
    vento = vento_referencia(args.caso)
    os.makedirs(args.destino, exist_ok=True)
    for grandeza in ("temperatura", "solar"):
        caminho = os.path.join(args.destino, "{}_{}.png".format(grandeza, args.tempo))
        desenha(superficies, grandeza, horario, caminho, vento=vento)
        print("gerado: " + caminho)
    caminho = os.path.join(args.destino, "temperaturas_internas_{}.png".format(args.tempo))
    desenha_temperaturas_internas(args.caso, tempo, horario, caminho)
    print("gerado: " + caminho)


if __name__ == "__main__":
    main()
