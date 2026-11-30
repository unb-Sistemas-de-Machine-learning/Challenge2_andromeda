# Conclusão da Etapa 5

O componente experimental `src/inference/hybrid_expense.py` combina regras versionadas (`config/stage5_rules.json`), baseline v1 congelado, recuperação TF-IDF local de correções confirmadas e revisão obrigatória. Não foi alterado `BankExpenseClassifier.predict()` nem o modelo padrão. Correções ficam em SQLite local em `data/private/stage5_corrections.sqlite` por padrão, fora do versionamento. Há operações de adicionar, consultar, listar, editar e excluir. Alias exige confirmação explícita adicional; previsões do baseline não são persistidas como rótulos. Sem histórico, regras e baseline ainda funcionam.

A avaliação em `data/synthetic/stage5_cases.json` usa 10 correções fictícias de adaptação e 25 casos fictícios de avaliação (20 rotulados, 5 ambíguos), sem sobreposição de família ou descrição. O script `scripts/evaluate_stage5_hybrid.py` grava `stage5_results.json` e `stage5_hybrid_evaluation.md`. Macro-F1 sintético de sugestões: baseline 0,230; regras 0,400; recuperação após correções 0,667; híbrido antes 0,470; híbrido depois 0,863. A melhora aqui reflete exemplos desenhados com termos compartilhados e aliases exatos, **não** desempenho em transações brasileiras reais. O híbrido após correções ainda errou uma das 17 sugestões em casos rotulados. Todas as saídas seguem com `requer_revisao=true`; cobertura automática zero e erro entre previsões aceitas indefinido.

Comandos executados na raiz:

```powershell
.venv\Scripts\python.exe scripts\evaluate_stage5_hybrid.py
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

**34 testes passaram**. Os testes novos cobrem CRUD e confirmação, aliases, normalização, casos genéricos/sensíveis, regras, suporte de duas famílias para recuperação, conflito, operação sem histórico, isolamento de adaptação/avaliação e compatibilidade da interface vigente. O índice TF-IDF e SQLite foram medidos no relatório; não houve dependência pesada nem serviço externo.

Limites: regras com aliases predefinidos não foram validadas em extratos reais; o filtro de dados pessoais é incompleto; a família declarada pelo usuário pode estar errada; TF-IDF lexical pode confundir serviços distintos com termos comuns; a avaliação sintética é pequena e construída para demonstrar o mecanismo. A integração na aplicação exigiria teste real autorizado, avaliação de segurança por classe/família e revisão da experiência de correção. Saúde continua não validada para automação. Nenhum limiar ou modelo foi selecionado pelo teste sintético, e a revisão humana permanece obrigatória.
