# Sessão 2026-12-15 — N zonas por ID, parser estrito, cobertura e solo

Branch `cpp-fase1`. Pedido do usuário: "Faça 1 2 3 e 4" sobre a lista priorizada
da sessão anterior. D93 e casos/resultados existentes não foram tocados;
nada de `workspace/` foi versionado.

## Item 1 — núcleo térmico para N zonas (`PENDENTE-d101-zonas-por-id`)

**Feito (C++):** a chave do acoplamento passou de (patch, quadrante) para
(patch, fatia).

- `Zona::fatia` (`std::optional<int>`); `fatiaDaZona()` usa o slot declarado e,
  na falta dele, o sufixo legado `_q<n>`.
- `FaceCfd::pesos` e `GeometriaFace::pesos` viraram `std::vector<double>`; slot
  além do vetor vale peso 0.
- Contrato: registro `fatia <n>` (vale para a última zona); `pesos <patch> w0
  [w1 ...]` de tamanho variável.
- `zonasTermicas.C`: `corte` só é exigido para patch sem `pesos` declarado;
  chama `validaPesosContraZonas` em `read()`.
- Arquivos: `nucleo/include/mqc/{contrato_texto,glue,zonas}.hpp`,
  `nucleo/src/{contrato_texto,glue}.cpp`, `openfoam/zonasTermicas/zonasTermicas.C`.

**Feito (Python):** `termica/fatias.py` (regra da fatia),
`termica/external_coupled_quadrantes.py` (oráculo; geometria E4 só para patch
sem `pesos`), `termica/gera_contrato_d101.py` (construtor genérico por ID D101:
um casa por edifício, fatia = índice da zona entre as do casa em ordem de ID;
propriedades dos protótipos de `termica/caso_permanente_15h.json`; ligações
interzonais com as propriedades de parede — **hipótese declarada**),
`verificacao/termica/gera_referencia_composicao_cpp.py`.

**Fatos verificados**

| Verificação | Resultado |
|---|---|
| ctest, GCC 13.2 | 8/8 |
| ctest, GCC 8.5.0 do sistema (build temporário) | 8/8, sem warnings |
| `libmicroclimaZonas.so` com `wmake libso` em diretório temporário | compila |
| `referencia_glue.txt` e `contrato_D93.txt` | inalterados byte a byte |
| cabeçalho de glue D93 (`emite_cabecalho`, 1410 linhas) | idêntico à referência |
| contrato `snappy_construcao` regerado | md5 `da0336558edd151756cb63d1ccc9718f`, idêntico ao existente |
| contratos reais (`snappy_construcao`: 80 `pesos`; `snappy`, `gmsh`: 0) | passam em `validaPesosContraZonas` |
| composição nova (3 casas, 11 zonas, 12 patches, 58 faces, 3 passos) | Newton máx [2,2,3]; \|dT\| máx 0 K nas zonas, 5e-10 K na T aplicada |
| `referencia_glue_composicao.txt` | md5 `55230545bac5aa10bcfcf48d19797747`, 735 linhas, determinística |
| 9 mutações de contrato | todas recusadas por Python e C++ |
| Python | `testa_gera_contrato_d101.py` (8), `testa_adapta_quadrantes_cad.py`, `testa_superficie_zona_construcao.py`, `testa_multizona_quadrantes.py`, `testa_quadrantes_superficie.py`, `testa_gera_quadrantes.py` (2 casos), `geometria/testa_composicao_generica.py` |

**Pendente / limite:** os adaptadores E4 (`gera_quadrantes.py`,
`adapta_quadrantes_cad.py`, vistas e inventário) continuam com a suposição de
quadrantes, de propósito. Falta o adaptador CAD→superfícies para composição
nova e uma rodada CFD com composição fora do E4. `saida_json.cpp` mantém
`"metodologia": "quadrantes CFD por face"` por paridade.

## Item 3 — parser do contrato C++ estrito

`leNumero`/`leIndice`: só valores finitos, sem `lixo` nem comentário colado;
campo a mais em qualquer registro lança "campo a mais"; chamada direta a
`leLinhaContrato` com linha mal formada lança. Casos negativos em
`testes/teste_contrato.cpp`. Fato: contratos reais existentes continuam
aceitos.

## Item 2 — cobertura (classe B) por construção: medido, **não implementado**

Evidência: `dono_da_face.py` declara que o BREP não diz a que zona uma face de
cobertura pertence; o CAD funde a cobertura em um sólido por casa
(`gera_cad_e4_salome.py`, banda + prisma_telhado). Face que não cruza os planos
x = xm / y = ym já recebe peso unitário por projeção — idêntico à construção.

Medição reprodutível: `python3 geometria/malhas_cad_e4/mede_cobertura_a_cavalo.py
workspace/d101_cad_e4/snappy_construcao`.

- classe B: 462 faces, 467,3 m²;
- cruzam um plano: 67 faces, 69,0 m² (14,77 %);
- `parede_*__cobertura` (empena): 1 face por patch, 30 % da área;
  `casa_D_laje_cobertura`: 20 faces, 18,7 %; `telhado_cumeeira`: 100 %;
  `telhado_leste`/`telhado_oeste`: 0 % para A e B; 4,7 % e 6,5 % para C.

Decisão: não implementar sobre a malha existente. Exige "CAD v4" (sólido de
cobertura dividido por zona; CAD, manifesto, `exporta_superficies_externas`,
`dono_da_face`, malha e rodadas novas). O efeito térmico limitado a 69 m² é
**hipótese**. Registrado como `PENDENTE-d101-cobertura-por-construcao`.

## Item 4 — solo

Caso `workspace/d101_cad_e4/snappy_construcao_vento_congelado_v2`, t = 43200 s,
`terreno_grama` (4994 faces, `wall`, `T fixedValue 293.15`). Convenção do
projeto: qr negativo = fluxo absorvido; solar = qr − 2·qprimaryRad_0.

- qr: médio −259,1 W/m² (min −285,66, máx +52,98); qprimaryRad_0 médio −312,1;
- solar: médio 365,10, **mín 52,98, máx 391,62** — nenhuma face emite líquido;
  mesmo sinal das paredes (telhado leste da casa A 142,4; parede sul 231,2;
  janela 46,2).

**Fato:** o solo absorve ~365 W/m² mantido a 293,15 K (sumidouro ilimitado).
**Hipótese:** o solo real aqueceria e reemitiria; efeito sobre o ar não medido.
Decisão do autor → `PENDENTE-d101-modelo-termico-solo`; nada foi alterado.

Coloração opcional: `geometria/gera_vista_isometrica_planos.py --solo-fluxo
--escala-fluxo=MIN,MAX` (forma com `=`, pois o `pvpython` reescreve `-350`
solto). Só `qr`: o `OpenFOAMReader` do ParaView lista `qr` mas não
`qprimaryRad_0`, então o fluxo solar absorvido não está disponível ali (o
Calculator falhou com "Undefined symbol"). O plano z = 1,5 m cobre o solo e só
a borda aparece colorida; ver o solo exige ocultar os planos (não implementado).
Quadro de teste: `/tmp/solo_fluxo/qr_43200.png` (workspace, não versionado).
Comportamento padrão (solo cinza) inalterado.

## Materiais do solo (D14), levantamento de fontes

Pergunta do usuário: melhorias para solo, calçada e rua. Fato lido nos casos:
`T fixedValue 293.15` e radiação idêntica (ε 0,90, α 0,60) nos três patches.
Levantamento em `FONTES_A_BUSCAR.md`, seção 4.1: asfalto α 0,80–0,95 (LBNL),
ε 0,93; concreto α 0,60, ε 0,85–0,94 (Engineering ToolBox, fonte secundária);
grama sem fonte encontrada. Nenhum caso nem dicionário foi alterado.

## Pendências

1. Adaptador CAD→superfícies para composição nova e rodada CFD não-E4.
2. `PENDENTE-d101-cobertura-por-construcao` (CAD v4).
3. `PENDENTE-d101-modelo-termico-solo` (decisão do autor).
4. Fonte para grama e propriedades térmicas (k, cp, ρ, espessura) dos materiais; depois aprovar valores (D14) e o balanço 1D.
5. Opção de ocultar os planos para visualizar o solo.
