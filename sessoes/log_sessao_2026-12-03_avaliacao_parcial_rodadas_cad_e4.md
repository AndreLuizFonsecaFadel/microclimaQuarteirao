# Avaliacao parcial das rodadas CFD+termicas CAD E4

## Escopo

Leitura nao destrutiva dos itens 1--4: coordenacao, intervalo seguro,
integridade/estabilidade e comparacao das 20 zonas das rodadas em andamento.
Nenhum caso ativo foi alterado, nenhum job foi cancelado e nenhum
`processor*/` foi removido. Ventilacao, novas simulacoes, decisoes `DNN`,
commit e push ficaram fora do escopo.

## Instantaneo de consulta

Consulta inicial em 2026-12-03T15:38:56-03:00; consulta de encerramento dos
jobs em 2026-12-03T15:43:42-03:00.

| Caso | Job de simulacao | Estado no encerramento | Processos | Job de reconstrucao |
|---|---:|---|---:|---:|
| snappy | 7769433 | `RUNNING` | 8 | 7769434 (`PENDING`, dependente) |
| Gmsh | 7769435 | `RUNNING` | 8 | 7769436 (`PENDING`, dependente) |

O estado do Git ja continha alteracoes rastreadas e nao rastreadas de outras
frentes; elas foram preservadas. A frente temporaria
`PENDENTE-avaliacao-parcial-rodadas-cad-e4` foi aberta no quadro da raiz e
encerrada ao fim desta leitura.

## Intervalo seguro

**Fato verificado.** Cada caso continha oito diretorios `processor0` a
`processor7`. A intersecao de tempos entre os oito ranks era:

- snappy: 0, 288, ..., 9216 s (33 tempos);
- Gmsh: 0, 288, ..., 8928 s (32 tempos);
- intersecao entre os dois casos: 0, 288, ..., 8928 s.

O ultimo tempo observado de cada caso (9216 s na snappy e 8928 s na Gmsh) foi
excluido por poder estar em escrita. A janela fechada usada na comparacao e
nas verificacoes de campos foi portanto **0--8640 s**, com 31 diretorios de
tempo, dos quais 30 instantes fisicos de 288 a 8640 s entraram nas estatisticas.

Controle de evidencia no ultimo tempo usado (8640 s), calculado sobre `T`,
`U`, `p`, `k` e `epsilon` dos oito ranks:

| Caso | MD5 agregado | Campos ausentes/vazios/NaN--Inf textual |
|---|---|---|
| snappy | `a080e16b2d74f76d2f2308ba7e5093db` | 0 / 0 / 0 |
| Gmsh | `e2d48500911bcfaf028ea55746568204` | 0 / 0 / 0 |

Esses hashes identificam o recorte consultado; nao demonstram igualdade entre
malhas nem validacao fisica.

## Execucao e estabilidade disponivel

**Fatos verificados no instante de consulta.** Nenhum `bounding`, `FOAM FATAL`,
`NaN` ou excecao de ponto flutuante em execucao apareceu nos logs. A unica
ocorrencia de `Floating point exception`/`sigFpe` em cada log e a mensagem de
inicializacao `trapFpe ... enabled`, nao uma falha. Os avisos de
`libcudart.so.12` foram os mesmos avisos OpenMPI marcados como ignorados nos
ensaios curtos e os dois jobs continuavam `RUNNING`.

O maximo de Courant observado em todo o log ate a consulta foi 0,0606894 na
snappy e 0,689289 na Gmsh (limite configurado: 0,95). Nos 30 instantes fisicos
da janela segura, o maior residuo termico por casa amostrado foi
8,51342e-7 W/m2 (snappy, C, 576 s) e 7,89396e-7 W/m2 (Gmsh, A, 576 s);
o maior numero de iteracoes de Newton foi 1 nos dois lados.

**Limitacao.** A leitura parcial nao certifica a estabilidade ate 24 h nem
substitui balanco global de massa/energia, sensibilidade temporal ou validacao
fisica.

## Comparacao das 20 zonas

O comparador existente `verificacao/termica/compara_zonas_por_tempo.py` foi
executado com `--intervalo 288 --fim 8640`: ele compara por
`tempo_transiente_s` com interpolacao linear, nao por indice de troca. Resultado:

`max |dT| = 1,826e-1 K` em 8640 s, casa C/zona `superior_q2`; media absoluta
em 600 pares zona-tempo = `1,093e-2 K`.

O analisador novo `verificacao/termica/analisa_parcial_cad_e4.py` reexecuta o
mesmo criterio e grava dados por ID estavel de casa/zona. Ele produziu:

- `workspace/analises/avaliacao_parcial_cad_e4_20261203_153856/zonas_por_instante.csv`;
- `workspace/analises/avaliacao_parcial_cad_e4_20261203_153856/resumo_por_zona.csv`;
- `workspace/analises/avaliacao_parcial_cad_e4_20261203_153856/resumo_global.json`;
- `workspace/analises/avaliacao_parcial_cad_e4_20261203_153856/temperaturas_por_zona.png`;
- `workspace/analises/avaliacao_parcial_cad_e4_20261203_153856/diferencas_por_zona.png`.

As maiores diferencas absolutas por zona foram C/superior_q2 = 0,182611 K,
C/superior_q3 = 0,121858 K, B/terreo_q2 = 0,098621 K e B/terreo_q3 =
0,092841 K. Isto descreve somente o trecho 0--8640 s; nao e resultado de
24 h e a proximidade das duas malhas nao prova independencia de malha.

## Comandos reprodutiveis

```bash
squeue -j 7769433,7769434,7769435,7769436 \
  -o '%.18i %.9T %.19S %.10M %.3C %.40j %.R'
python3 verificacao/termica/compara_zonas_por_tempo.py \
  workspace/termica_cad_e4/rodada24h_snappy \
  workspace/termica_cad_e4/rodada24h_gmsh --intervalo 288 --fim 8640
python3 verificacao/termica/analisa_parcial_cad_e4.py \
  workspace/termica_cad_e4/rodada24h_snappy \
  workspace/termica_cad_e4/rodada24h_gmsh \
  workspace/analises/avaliacao_parcial_cad_e4_20261203_153856 \
  --fim-seguro 8640
```

## Pendencias

- Repetir a janela segura quando houver novos tempos fechados e somente apos
  o fim das rodadas analisar a serie completa.
- Executar a analise de superficies/CFD e os balancos globais: nao foram feitos
  nesta frente.
- Validar passo de tempo, malha e dados fisicos antes de interpretar os
  resultados como previsao termica.

## Extensao: comparacao com a referencia D93 completa

Por pedido posterior, os dois trechos CAD foram comparados com
`workspace/D93_quadrantes_24h_preparado`, rodada completa de 24 h e 20 zonas.
O ultimo tempo comum fechado da nova consulta foi 9504 s: os ultimos tempos
observados foram 10080 s (snappy) e 9792 s (Gmsh), ambos excluidos. A D93 tem
trocas de 0,12 a 86400 s e cobre todo o trecho.

As curvas foram alinhadas por `tempo_transiente_s` e interpoladas, nunca pelo
indice de troca. Para cada casa, a temperatura apresentada e a media
aritmetica das temperaturas de suas zonas (quatro em A/B/D e oito em C), sem
ponderacao por volume. Aos 9504 s (2,64 h), as diferencas da media contra D93
foram:

| Casa | snappy - D93 (K) | Gmsh - D93 (K) |
|---|---:|---:|
| A | +0,068270 | +0,040068 |
| B | +0,179955 | +0,078250 |
| C | +0,094207 | +0,025780 |
| D | +0,002287 | +0,007200 |

Arquivos gerados no diretorio de analise solicitado:

- `casas_D93_vs_parciais.png` (medias por casa);
- `zonas_D93_vs_parciais.png` (20 zonas);
- `diferencas_casas_vs_D93.png`;
- `casas_D93_vs_parciais.csv`, `zonas_D93_vs_parciais.csv` e
  `resumo_D93_vs_parciais.json`.

O script reprodutivel e
`verificacao/termica/compara_parciais_completa_cad_e4.py`. A comparacao e
diagnostica: D93 e as rodadas CAD possuem geometria e patches diferentes; ela
nao valida a fisica nem demonstra independencia de malha.
