# Relatório de conclusão da missão autônoma

Data local: 29/11/2026. Estado: engenharia local concluída para revisão; desempenho brasileiro real e integração em aplicação consumidora permanecem sem validação externa. Nenhum modelo foi promovido, retreinado ou substituído; não houve commit, push, download de pesos ou envio de descrições.

## O que foi implementado e verificado

- Auditoria do histórico, contrato público, categorias, artefatos e ambiente. A reprodução isolada da Etapa 5 confirmou macro-F1 sintético 0,230 baseline, 0,400 regras, 0,667 recuperação, 0,470 híbrido antes e 0,863 após correções. `reports/autonomous_stage5_reproduction.json` e `.md` foram gerados sem sobrescrever resultados anteriores; a checagem final repetiu a execução em `reports/autonomous_stage5_final.*` com os mesmos números.
- `src/inference/adaptive_expense.py`: variante v2 conservadora. Exige evidência local para sugerir categoria, abstém quando evidências locais divergem, sinaliza discordância do baseline e sempre exige revisão. Filtro adicional de identificadores, correções confirmadas em SQLite separado, alias com confirmação própria, CRUD, cache invalidado por revisão do banco, falhas tratadas sem ecoar descrições/caminhos e checagem de conflito serializada na mesma transação da escrita.
- `src/inference/adaptive_gateway.py`: interface opcional desativada por padrão, confirmação e desfazer. Sem alterar `BankExpenseClassifier.predict()` ou o modelo v1. Configuração `config/adaptive_rules_v2.json` com regras exatas versionadas e auditoria em `scripts/audit_adaptive_rules.py`.
- Fixture `data/synthetic/autonomous_stress_cases.json` com 26 casos autorados, 17 rotulados e nove ambíguos, separada das dez famílias de adaptação. `scripts/autonomous_experiments.py` mede os mesmos casos para maioria, baseline, regras, TF-IDF por palavras/caracteres e híbridos antes/depois. `scripts/benchmark_adaptive.py` mede custo local em 0/10/100 correções e 5/50/500 regras. Resultados completos e limitações: `autonomous_benchmark.md` e JSONs v3/v5.
- Testes novos em `tests/test_autonomous_adaptive.py` e `tests/test_autonomous_rules.py`: contrato, segurança de entrada/saída, store vazio/falha/bloqueio, cache, correções, aliases, conflito local e escrita concorrente. Os testes antigos permaneceram.
- `scripts/evaluate_stage5_hybrid.py` ganhou `--output-prefix` para reprodução sem sobrescrever relatórios da Etapa 5. `README.md` recebeu instruções da variante. Pesquisas, decisões e riscos: `autonomous_research.md`, `experiment_log.md`, `autonomous_security_review.md` e `autonomous_integration_plan.md`.

## Resultado medido, somente sintético

No estresse novo, macro-F1 de **sugestões**: baseline congelado 0,067; regras 0,467; TF-IDF palavras 0,574; caracteres 0,610; Etapa 5 após correções 0,773; v2 após correções 0,790. A v2 sugeriu categoria em 42,3% dos 26 casos, com zero erro entre sugestões rotuladas e zero sugestão nos nove casos sem finalidade definida. A Etapa 5 sugeriu em 57,7%, teve 14,3% de erro nas sugestões rotuladas e uma sugestão ambígua. O ganho de cautela reduz cobertura de sugestões. **Cobertura de aceitação automática = 0; erro entre previsões aceitas = indefinido**, pois todas exigem revisão. Esses números testam comportamento nos exemplos criados, não desempenho bancário brasileiro.

No microbenchmark final com 100 correções, mediana de previsão: Etapa 5 6,08 ms, v2 2,10 ms; primeira chamada v2 com construção do índice 7,18 ms. Inserção e consulta SQLite, normalização, escalas de regras e ressalvas de medição estão em `autonomous_benchmark.md`. A PoC TF-IDF por caracteres não foi integrada porque este fixture pequeno não mede risco de correspondência falsa. Embeddings e classificador global adicional também não foram promovidos: dependências/pesos indisponíveis ou falta de rótulos independentes.

## Comandos e resultados reais

```powershell
.venv\Scripts\python.exe scripts\evaluate_stage5_hybrid.py --output-prefix reports\autonomous_stage5_reproduction
python scripts\autonomous_experiments.py --output reports\autonomous_experiments_v3.json
python scripts\benchmark_adaptive.py --output reports\autonomous_benchmark_v5.json
python scripts\audit_adaptive_rules.py
python -m unittest discover -s tests -v
```

Reprodução da Etapa 5: métricas iguais às publicadas, inclusive na checagem final. Experimento v3: macro-F1 conforme tabela acima. Benchmark v5: três rodadas de 40 previsões por escala, mil consultas por escala de regras. Auditoria de regras: cinco regras, dez aliases, zero conflito/alerta. Suíte final: **47 testes, todos passaram**. `python -m compileall -q src scripts tests` passou. Nove JSONs `autonomous_*.json` foram validados sintaticamente antes da reprodução final. `git check-ignore` confirmou exclusão de `data/private/` e `models/`; SHA-256 de `models/bank_transactions_v1/weights.npz` permaneceu `aeca70bd39569657fec16801a5a7a34fde07b344dc250fe951df545632550a5b`. Os scripts de saída recusam sobrescrita; para reproduzir novamente, escolher nomes novos. O pipeline histórico de treinamento não foi reexecutado para preservar seus artefatos.

## Proteção de artefatos e próximos gates

Branch inicial `teste-de-categoria`; já havia `README.md` modificado e as pastas de etapas anteriores não rastreadas. Foram preservados. Arquivos criados nesta missão: módulos v2/gateway, configuração v2, fixture de estresse, scripts de auditoria/experimentos/benchmark, testes v2 e relatórios `autonomous_*`/`experiment_log.md`. Arquivos modificados: `README.md` e `scripts/evaluate_stage5_hybrid.py`. Modelos, dados brutos, bancos anteriores e relatórios das Etapas 1–5 permaneceram nos caminhos anteriores.

Riscos abertos: descrições originais ficam em SQLite sem criptografia de aplicação; regex não detecta toda informação pessoal; escritores que ignorem o store podem inserir conflitos; `family_id` confirmado pelo usuário não prova independência de estabelecimentos; regra exata e recuperação podem confundir comerciante com finalidade. O gateway ainda precisa de teste na aplicação consumidora real. Para qualquer automação, são necessários dados brasileiros autorizados, rótulos humanos, separação prévia por famílias, avaliação independente por classe e política de proteção/retensão local. Até lá, manter o componente experimental desativado por padrão e revisão obrigatória.
