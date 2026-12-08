# Comparacao do inventario estrutural CAD E4 com o manifesto de 135 entidades

Gerado por `compara_inventario_manifesto.py` a partir de `inventario_estrutural.json` (BREP `b7922d23bf56f9a2...`).

## Resumo

| Item | Valor |
|---|---|
| entidades_manifesto | 135 |
| materializadas_com_grupo | 111 |
| interfaces_logicas_sem_superficie | 24 |
| geometrias_pendentes_sem_grupo | 0 |
| escadas_representadas_como_abertura | 1 |
| ids_ausentes_no_inventario | 0 |
| extras | 0 |
| duplicados | 0 |
| conectividade_divergente | 0 |
| area_incoerente_vs_nominal | 0 |
| malha_tetraedrica | nao iniciada nesta etapa; CAD estrutural validado, malha nao solicitada |

## Fatos verificados

- O inventario cobre 135 de 135 IDs do manifesto; 111 entidades tem grupo fisico, 24 interfaces sao relacoes logicas sem superficie propria; a escada e representada pelo vao medido em 1 grupo(s). Pendencias geometricas: 0; IDs ausentes: 0; extras: 0; duplicados: 0.
- A origem do inventario registra o SHA-256 do manifesto atual: True.
- Vinculos do manifesto (`vinculos_malha`) conferidos: 62 de 62 com os nomes de grupo preservados; grupo = patch nos registros do manifesto. A conversao da malha completa para patches OpenFOAM ainda nao foi exercida.
- Cobertura de faces do BREP: {"faces_com_grupo_entidade_ou_aux": 216, "faces_em_mais_de_um_grupo": 0, "faces_por_numero_de_solidos_vizinhos": {"1": 29, "2": 187}, "faces_sem_grupo": 0, "faces_total": 216, "sem_grupo": []}
- Verificacao em sessao SALOME nova (BREP + HDF): todos_ok=True em 15 itens.
- Volumes: 20 zonas medidas; diferencas nao explicadas do nominal: nenhuma.
- C/SW: o BREP mede volume adicional de +0.800 m3, igual a area de abertura 4.000 m2 x espessura da laje 0.200 m (0.800 m3). E uma reconciliacao geometrica coerente com a representacao aprovada pelo vao, sem modelar degraus ou corpo.
- Area vs dimensao nominal: 45 comparadas {"parede": 20, "porta": 20, "escada": 1, "laje": 4}, incluindo a area do vao da escada; incoerentes: nenhuma.
- Posicao: x,y divergente em 0 entidades; z divergente em 0 (-).
- A cota z do plano do vao entidade:c/terreo-superior/escada/principal nao e comparada com o ponto de referencia nominal do corpo da escada.

## Divergencias de conectividade (medido vs manifesto)

Nenhuma.

## Cobertura e areas medidas por zona nos telhados

Regra: uma zona pertence a uma entidade telhada quando a projecao XY da face tem sobreposicao de area positiva com o retangulo da zona. `area_projetada_m2` e a intersecao em planta; `area_superficie_m2` distribui a area real inclinada proporcionalmente a projecao. `zonas_via_corpo` (todas as zonas tocadas pelo solido unico de cobertura) e informacao distinta, nao a conectividade da face.

| Entidade | Zona | Projetada (m2) | Superficie real (m2) |
|---|---|---:|---:|
| entidade:a/terreo/telhado/cumeeira | zona:a/terreo/nordeste | 3.000 | 3.000000000 |
| entidade:a/terreo/telhado/cumeeira | zona:a/terreo/noroeste | 3.000 | 3.000000000 |
| entidade:a/terreo/telhado/cumeeira | zona:a/terreo/sudeste | 3.000 | 3.000000000 |
| entidade:a/terreo/telhado/cumeeira | zona:a/terreo/sudoeste | 3.000 | 3.000000000 |
| **Soma — entidade:a/terreo/telhado/cumeeira** | 4 zonas | 12.000 | 12.000000 / 12.000000 |
| entidade:a/terreo/telhado/telhado-leste | zona:a/terreo/nordeste | 24.000 | 25.056735621 |
| entidade:a/terreo/telhado/telhado-leste | zona:a/terreo/sudeste | 24.000 | 25.056735621 |
| **Soma — entidade:a/terreo/telhado/telhado-leste** | 2 zonas | 48.000 | 50.113471 / 50.113471 |
| entidade:a/terreo/telhado/telhado-oeste | zona:a/terreo/noroeste | 24.000 | 25.056735621 |
| entidade:a/terreo/telhado/telhado-oeste | zona:a/terreo/sudoeste | 24.000 | 25.056735621 |
| **Soma — entidade:a/terreo/telhado/telhado-oeste** | 2 zonas | 48.000 | 50.113471 / 50.113471 |
| entidade:b/terreo/telhado/cumeeira | zona:b/terreo/nordeste | 3.000 | 3.000000000 |
| entidade:b/terreo/telhado/cumeeira | zona:b/terreo/noroeste | 3.000 | 3.000000000 |
| entidade:b/terreo/telhado/cumeeira | zona:b/terreo/sudeste | 3.000 | 3.000000000 |
| entidade:b/terreo/telhado/cumeeira | zona:b/terreo/sudoeste | 3.000 | 3.000000000 |
| **Soma — entidade:b/terreo/telhado/cumeeira** | 4 zonas | 12.000 | 12.000000 / 12.000000 |
| entidade:b/terreo/telhado/telhado-leste | zona:b/terreo/nordeste | 24.000 | 25.056735621 |
| entidade:b/terreo/telhado/telhado-leste | zona:b/terreo/sudeste | 24.000 | 25.056735621 |
| **Soma — entidade:b/terreo/telhado/telhado-leste** | 2 zonas | 48.000 | 50.113471 / 50.113471 |
| entidade:b/terreo/telhado/telhado-oeste | zona:b/terreo/noroeste | 24.000 | 25.056735621 |
| entidade:b/terreo/telhado/telhado-oeste | zona:b/terreo/sudoeste | 24.000 | 25.056735621 |
| **Soma — entidade:b/terreo/telhado/telhado-oeste** | 2 zonas | 48.000 | 50.113471 / 50.113471 |
| entidade:c/superior/telhado/cumeeira | zona:c/superior/nordeste | 3.000 | 3.000000000 |
| entidade:c/superior/telhado/cumeeira | zona:c/superior/noroeste | 3.000 | 3.000000000 |
| entidade:c/superior/telhado/cumeeira | zona:c/superior/sudeste | 3.000 | 3.000000000 |
| entidade:c/superior/telhado/cumeeira | zona:c/superior/sudoeste | 3.000 | 3.000000000 |
| **Soma — entidade:c/superior/telhado/cumeeira** | 4 zonas | 12.000 | 12.000000 / 12.000000 |
| entidade:c/superior/telhado/telhado-leste | zona:c/superior/nordeste | 24.000 | 25.056735621 |
| entidade:c/superior/telhado/telhado-leste | zona:c/superior/sudeste | 24.000 | 25.056735621 |
| **Soma — entidade:c/superior/telhado/telhado-leste** | 2 zonas | 48.000 | 50.113471 / 50.113471 |
| entidade:c/superior/telhado/telhado-oeste | zona:c/superior/noroeste | 24.000 | 25.056735621 |
| entidade:c/superior/telhado/telhado-oeste | zona:c/superior/sudoeste | 24.000 | 25.056735621 |
| **Soma — entidade:c/superior/telhado/telhado-oeste** | 2 zonas | 48.000 | 50.113471 / 50.113471 |

Validacao de cobertura por zona e soma da area real: 9 telhados, 0 invalidos.
Para cada telhado, a soma projetada por zona tambem confere com a projecao XY das faces do BREP.
Zonas declaradas na arquitetura (40 entidades) vs medidas: 0 divergentes.

## Interfaces legadas: relacoes logicas sem superficie unica

Elas permanecem no inventario com ID e zonas declaradas, mas sem grupo fisico: um par de zonas nao determina uma face unica e nao deve virar patch duplicado.

| ID | Zonas | Superficies candidatas |
|---|---|---|
| interface:a/parede-terreo-q0-q1 | a/terreo/noroeste / a/terreo/sudoeste | a/terreo/parede-interna/oeste (10.92 m2, materializado); a/terreo/porta/oeste (1.68 m2, materializado) |
| interface:a/parede-terreo-q0-q2 | a/terreo/sudeste / a/terreo/sudoeste | a/terreo/parede-interna/sul (15.12 m2, materializado); a/terreo/porta/sul (1.68 m2, materializado) |
| interface:a/parede-terreo-q1-q3 | a/terreo/nordeste / a/terreo/noroeste | a/terreo/parede-interna/norte (15.12 m2, materializado); a/terreo/porta/norte (1.68 m2, materializado) |
| interface:a/parede-terreo-q2-q3 | a/terreo/nordeste / a/terreo/sudeste | a/terreo/parede-interna/leste (10.92 m2, materializado); a/terreo/porta/leste (1.68 m2, materializado) |
| interface:b/parede-terreo-q0-q1 | b/terreo/noroeste / b/terreo/sudoeste | b/terreo/parede-interna/oeste (10.92 m2, materializado); b/terreo/porta/oeste (1.68 m2, materializado) |
| interface:b/parede-terreo-q0-q2 | b/terreo/sudeste / b/terreo/sudoeste | b/terreo/parede-interna/sul (15.12 m2, materializado); b/terreo/porta/sul (1.68 m2, materializado) |
| interface:b/parede-terreo-q1-q3 | b/terreo/nordeste / b/terreo/noroeste | b/terreo/parede-interna/norte (15.12 m2, materializado); b/terreo/porta/norte (1.68 m2, materializado) |
| interface:b/parede-terreo-q2-q3 | b/terreo/nordeste / b/terreo/sudeste | b/terreo/parede-interna/leste (10.92 m2, materializado); b/terreo/porta/leste (1.68 m2, materializado) |
| interface:c/laje-intermediaria-q0 | c/superior/sudoeste / c/terreo/sudoeste | c/terreo-superior/escada/principal (4.00 m2, materializado); c/terreo-superior/laje/sudoeste (23.00 m2, materializado) |
| interface:c/laje-intermediaria-q1 | c/superior/noroeste / c/terreo/noroeste | c/terreo-superior/laje/noroeste (27.00 m2, materializado) |
| interface:c/laje-intermediaria-q2 | c/superior/sudeste / c/terreo/sudeste | c/terreo-superior/laje/sudeste (27.00 m2, materializado) |
| interface:c/laje-intermediaria-q3 | c/superior/nordeste / c/terreo/nordeste | c/terreo-superior/laje/nordeste (27.00 m2, materializado) |
| interface:c/parede-superior-q0-q1 | c/superior/noroeste / c/superior/sudoeste | c/superior/parede-interna/oeste (10.92 m2, materializado); c/superior/porta/oeste (1.68 m2, materializado) |
| interface:c/parede-superior-q0-q2 | c/superior/sudeste / c/superior/sudoeste | c/superior/parede-interna/sul (15.12 m2, materializado); c/superior/porta/sul (1.68 m2, materializado) |
| interface:c/parede-superior-q1-q3 | c/superior/nordeste / c/superior/noroeste | c/superior/parede-interna/norte (15.12 m2, materializado); c/superior/porta/norte (1.68 m2, materializado) |
| interface:c/parede-superior-q2-q3 | c/superior/nordeste / c/superior/sudeste | c/superior/parede-interna/leste (10.92 m2, materializado); c/superior/porta/leste (1.68 m2, materializado) |
| interface:c/parede-terreo-q0-q1 | c/terreo/noroeste / c/terreo/sudoeste | c/terreo/parede-interna/oeste (10.92 m2, materializado); c/terreo/porta/oeste (1.68 m2, materializado) |
| interface:c/parede-terreo-q0-q2 | c/terreo/sudeste / c/terreo/sudoeste | c/terreo/parede-interna/sul (15.12 m2, materializado); c/terreo/porta/sul (1.68 m2, materializado) |
| interface:c/parede-terreo-q1-q3 | c/terreo/nordeste / c/terreo/noroeste | c/terreo/parede-interna/norte (15.12 m2, materializado); c/terreo/porta/norte (1.68 m2, materializado) |
| interface:c/parede-terreo-q2-q3 | c/terreo/nordeste / c/terreo/sudeste | c/terreo/parede-interna/leste (10.92 m2, materializado); c/terreo/porta/leste (1.68 m2, materializado) |
| interface:d/parede-terreo-q0-q1 | d/terreo/noroeste / d/terreo/sudoeste | d/terreo/parede-interna/oeste (10.92 m2, materializado); d/terreo/porta/oeste (1.68 m2, materializado) |
| interface:d/parede-terreo-q0-q2 | d/terreo/sudeste / d/terreo/sudoeste | d/terreo/parede-interna/sul (15.12 m2, materializado); d/terreo/porta/sul (1.68 m2, materializado) |
| interface:d/parede-terreo-q1-q3 | d/terreo/nordeste / d/terreo/noroeste | d/terreo/parede-interna/norte (15.12 m2, materializado); d/terreo/porta/norte (1.68 m2, materializado) |
| interface:d/parede-terreo-q2-q3 | d/terreo/nordeste / d/terreo/sudeste | d/terreo/parede-interna/leste (10.92 m2, materializado); d/terreo/porta/leste (1.68 m2, materializado) |

## Escada representada pelo vao

- `entidade:c/terreo-superior/escada/principal` -> grupo `ent__c__terreo-superior__escada__principal`; area horizontal medida 4.000 m2, ligando as zonas declaradas. Esta e a representacao aprovada; nao ha degraus ou corpo modelados.

## Hipoteses

- Portas 0,8 x 2,1 m, escada 1,0 x 4,0 m e paredes internas de espessura zero sao parametros iniciais sem fonte (`hipoteses_pendentes` da arquitetura); 1,0 x 4,0 m define a caixa da abertura, nao degraus ou corpo de escada. As areas de paredes/portas herdam essas hipoteses.
- O corpo da cobertura e modelado como solido (sem sotao de ar); em D so a laje de 0,2 m.
- Para lajes, `posicao_referencia_m[2]` e comparada com a face inferior medida e com `cota_inferior_m` da arquitetura. Para a escada, compara-se a area do vao e a conectividade; a cota do plano horizontal nao representa o centro do percurso vertical.

## Decisoes de modelagem desta frente (locais, sem DNN)

- Identidade por assinatura geometrica (plano, retangulo contido, segmento local); nenhum indice de sub-shape define identidade.
- Grupos das 62 entidades com convencao D93 usam o nome do manifesto; os 49 grupos internos restantes usam a normalizacao deterministica `ent__<ID sem prefixo, / -> __>`.
- As 24 `interface:*` ficam como relacoes logicas sem grupo fisico. A entidade da escada recebe grupo semantico sobre o vao; o inventario explicita que nao ha degraus/corpo.

## Limitacoes

- Geometria nominal (paredes sem espessura, cumeeira plana de 1 m); sem malha, sem CFD, sem termica.
- Verificacao apenas por reabertura do BREP/HDF no SALOME em lote; a GUI nao esta disponivel.

## Pendencias

- A cadeia grupo SALOME -> patch OpenFOAM ainda depende de exportacao/importacao da malha; nenhuma lei de vazao ou simulacao foi iniciada.
- Fonte para portas e espessura de paredes; a escada fica intencionalmente representada apenas pelo vao.
