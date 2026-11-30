# Integração experimental e retorno ao baseline

O repositório contém biblioteca Python e exemplos, sem código da aplicação consumidora. O contrato existente é `BankExpenseClassifier.predict()` com quatro campos. `ExperimentalExpenseGateway` em `src/inference/adaptive_gateway.py` mantém esse contrato quando `enabled=False` (padrão); o modo ativado retorna também `motivo_revisao` e `evidencias`. Nenhuma integração de produção foi alterada.

```python
from src.inference.adaptive_gateway import ExperimentalExpenseGateway

gateway = ExperimentalExpenseGateway(enabled=False)  # comportamento vigente
resultado = gateway.predict('PADARIA SOL CENTRAL')

# Em piloto local, após configurar armazenamento protegido e ativação explícita:
gateway = ExperimentalExpenseGateway(enabled=True)
resultado = gateway.predict('PADARIA SOL CENTRAL')
if resultado['requer_revisao']:
    # Mostrar sugestão, motivo e evidências; colher escolha explícita da pessoa.
    categoria_confirmada = 1  # valor escolhido por humano, nunca inferido de resultado
    identificador = gateway.confirm_correction('PADARIA SOL CENTRAL', categoria_confirmada)
    # Se a confirmação foi equivocada:
    gateway.undo_correction(identificador)
```

## Pré-requisitos e fluxo

1. Manter o baseline v1 e as cinco categorias públicas. Ativar o gateway apenas por configuração explícita da aplicação; o padrão continua desligado. Escolher caminho local protegido para SQLite via `SafeCorrectionStore(path)`; o caminho padrão `data/private/adaptive_corrections_v2.sqlite` é ignorado pelo Git, mas não possui criptografia própria.
2. Na tela de revisão, mostrar `categoria` como **sugestão**, `motivo_revisao` e a origem em `evidencias`. `confianca` é `None`; similaridade não é probabilidade. Exigir revisão para toda saída, inclusive Saúde, e permitir selecionar qualquer uma das cinco categorias ou deixar sem rótulo.
3. Persistir apenas quando a pessoa confirmar uma categoria. `confirm_correction` passa `confirmed=True` ao store. Alias adicional exige `alias_confirmed=True` por ação separada. `undo_correction` apaga a correção. Para consultar/editar, usar `gateway.adaptive.store.get/list/update`; `update` também requer `confirmed=True`.
4. Quando o store não abre, o gateway registra `mode='baseline_fallback_store_unavailable'` e usa o baseline. Quando ele falha durante previsão, a v2 retorna evidência `local_store: unavailable`, podendo sugerir regra exata com revisão obrigatória. A aplicação deve exibir indisponibilidade e não registrar uma confirmação até o store voltar.
5. Desativar `enabled` para voltar imediatamente ao baseline. Não migrar nem apagar bancos anteriores como parte do rollback. O modo e o esquema de saída devem ser tratados explicitamente pelo consumidor.

## Gates antes de integrar na aplicação

- Teste de contrato com o consumidor real e sua apresentação de revisão; este repositório não contém esse consumidor.
- Política local de consentimento, controle de acesso, criptografia de volume, retenção e backups para descrições originais; o filtro de padrões não assegura anonimização.
- Exercício de falha de disco, banco bloqueado/corrompido, escrita concorrente entre processos, edição/exclusão e rollback por configuração.
- Avaliação brasileira independente, rotulada por humanos e separada por famílias, com taxa de erros aceitos e análise por classe antes de cogitar qualquer automação. O teste sintético atual não satisfaz esse gate.

O teste `test_gateway_disabled_by_default_and_undo` cobre o estado padrão, ativação e desfazer. A suíte cobre falhas de armazenamento/modelo no classificador v2 e checagem concorrente no store. Não existe validação de UI ou implantação de produção neste repositório.
