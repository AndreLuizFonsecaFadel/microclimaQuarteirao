# Padrao de identificadores semanticos multizona (D101)

## Motivo e escopo

Os nomes do piloto (`terreo_q0`, `superior_q3`) misturam papel vertical,
particao espacial e indice. Eles nao escalam para quantidade variavel de
edificios, poroes, sotoes, corredores ou zonas que nao sejam quadrantes. Foi
criado um contrato de identidade independente de geometria, malha e OpenFOAM.

## Fonte canonica

- Regras executaveis e compatibilidade E4:
  `geometria/identificadores_e4.py`.
- Schema do manifesto JSON v1:
  `geometria/identificadores_e4.schema.json`.
- Teste estrutural:
  `geometria/testa_identificadores_e4.py`.

Cada token local segue `[a-z][a-z0-9-]*`. Os IDs compostos sao:

```text
edificio:<edificio>
apartamento:<edificio>/<apartamento>
piso:<edificio>/<nivel>
zona:<edificio>/<nivel>/<zona>
superficie:<edificio>/<nivel>[/<zona>]/<superficie>
ligacao:<ligacao>
```

Exemplos: `zona:casa-a/terreo-1/corredor-1`,
`zona:casa-a/subsolo-1/deposito-1` e
`zona:predio-17/sotao-2/quadrante-12`.

`quadrante` deixa de ser regra de estrutura: e somente um possivel tipo de
zona. Uma ligacao declara origem e destino em campos proprios por IDs de zona;
ela nao codifica as pontas no proprio nome. Um patch OpenFOAM, um grupo SALOME
e um nome legado sao mapeamentos explicitos no manifesto, nao identidade.

## Compatibilidade e adocao

Nenhum caso ou resultado existente foi renomeado. Os nomes atuais, como
`terreo_q0`, permanecem aliases legados de leitura para preservar os contratos
e comparacoes ja produzidos. Toda geometria, rede multizona, patch, resultado,
grafico ou artefato **novo** deve declarar o ID semantico D101 no manifesto e
usar esse ID para referencias entre artefatos. Rotulos humanos podem mudar,
mas os IDs nao sao reciclados nem inferidos da ordem de listas ou de patches.

## Verificacao

`python3 geometria/testa_identificadores_e4.py` cobre E4, porao, corredor e
sotao. O schema tambem foi validado sintaticamente por
`python3 -m json.tool`.

## Pendencia

O proximo gerador de contrato parametrico deve emitir o manifesto D101 e mapear
explicitamente os aliases do piloto antes de substituir quaisquer consumidores
de `terreo_qN`/`superior_qN`. Essa migracao nao foi feita nesta sessao.
