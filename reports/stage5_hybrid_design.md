# Plano e desenho da Etapa 5

Plano registrado antes da implementação em 29/11/2026. A API vigente `BankExpenseClassifier.predict(description)` devolve categoria opcional, nome, confiança nula e revisão obrigatória; carrega `models/bank_transactions_v1`. Etapas 1–2 usaram transações do Reino Unido: F1 macro do v1 no teste consultado 0,241, com recall baixo de Transporte, Moradia e compras; Saúde ficou sem treino. Etapa 3 só preparou léxico fraco, sem teste independente brasileiro. Etapa 4 criou importação voluntária local, sem adquirir dados reais. Nada disso sustenta classificação automática.

1. Criar `src/inference/hybrid_expense.py` sem modificar a API vigente: regras versionadas de aliases **específicos**, modelo v1 congelado e recuperação TF-IDF local sobre correções confirmadas. `scikit-learn` não está instalado; uma implementação leve com biblioteca padrão evita download e embeddings pesados. Medir latência e custo na sonda sintética. Rótulos de regras e histórico ficam separados.
2. Criar armazenamento SQLite local ignorado pelo Git, com CRUD de correções. Somente ação explícita `add` ou `update` cria `human_confirmed`. Previsões do modelo nunca entram no banco. Aliases personalizados exigem confirmação e escopo explícitos. Preservar dígitos e marcadores de serviço na normalização para distinguir transações; bloquear textos genéricos e padrões sensíveis conhecidos.
3. Congelar configuração e exemplos de adaptação antes de medir um conjunto sintético de avaliação com famílias disjuntas. Comparar baseline, regras, recuperação e híbrido antes/depois das correções no mesmo teste; reportar F1 de **sugestões** e abstenção separadamente. Nenhuma sugestão será aceita sem revisão humana; cobertura automática operacional será zero até validação real. Sem rótulos bancários brasileiros observados, o resultado é funcional, não evidência de desempenho real.

Decisão: aliases de regras representam sinais limitados, com origem, escopo, confiança descritiva e revisão obrigatória; nomes de marketplaces e Pix genérico não bastam. A recuperação requer concordância de pelo menos duas famílias de correções e similaridade suficiente. Em discordância, a saída identifica a divergência e pede revisão. Saúde pode receber sugestão local após confirmação explícita, mas continua não validada para automação global.

## Contrato implementado

`RuleEngine` usa correspondência **exata após normalização**; cada regra traz origem, categoria, escopo, confiança textual e `reviewable=true`. `LocalRetriever` usa palavras com IDF local e cosseno; exige duas famílias distintas, pelo menos dois termos compartilhados, similaridade ≥0,35 e margem ≥0,15 frente à melhor classe concorrente. Esses valores foram fixados para a sonda funcional, não calibrados como probabilidades. Correção exata precede regra, que precede recuperação, que precede baseline. A divergência de qualquer evidência disponível marca `motivo_revisao=componentes_discordam`; correções exatas conflitantes geram abstenção. Entrada genérica ou com identificador sensível conhecido também abstém. Toda saída tem `confianca=null` e `requer_revisao=true`.

Exemplo local, sem rede:

```python
from src.inference.hybrid_expense import CorrectionStore, HybridExpenseClassifier

store = CorrectionStore()  # data/private/stage5_corrections.sqlite, ignorado pelo Git
record_id = store.add('PADARIA SOL CENTRAL', 1, confirmed=True, family_id='padaria_sol')
result = HybridExpenseClassifier(store=store).predict('PADARIA NOVA CENTRAL')
store.update(record_id, 'PADARIA SOL CENTRO', 1, confirmed=True)
store.delete(record_id)
```

`add` e `update` exigem confirmação humana; `alias=` exige também `alias_confirmed=True`. `get` e `list` consultam registros locais. Uma correção isolada não basta para recuperação de outra família. O exemplo não autoriza gravar dados pessoais: descrições reais exigem a política de coleta/consentimento da Etapa 4. A normalização preserva números e termos como `TRIP`/`EATS`; não garante anonimização. O armazenamento pode conter descrições sensíveis e precisa permanecer em área local protegida.
