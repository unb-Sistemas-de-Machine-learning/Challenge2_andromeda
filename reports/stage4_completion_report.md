# Conclusão da Etapa 4

Data: 29/11/2026. A investigação adicional está em [stage4_data_acquisition.md](stage4_data_acquisition.md), com estados separados de descoberta, acesso, inspeção e uso. Nenhuma transação pessoal brasileira real foi adquirida, importada ou inspecionada. O artigo BTG continua como possibilidade condicionada a acesso e autorização; o CPGF da CGU é transação governamental sem rótulo compatível de finalidade, com identificadores pessoais no esquema.

Foi implementado fluxo **local e isolado** de CSV/OFX em `scripts/import_stage4_transactions.py`, agregação em `scripts/validate_stage4_dataset.py`, esquema em `config/stage4_schema.json`, modelos fictícios em `config/` e `examples/`, e testes em `tests/test_stage4.py`. O importador exige manifesto de consentimento afirmativo, usa HMAC para IDs, elimina campos financeiros da saída, rejeita padrões óbvios de identificadores, bloqueia duplicatas e separa rótulo importado não verificado de confirmação humana. Saúde exige escopo específico. O validador não divulga descrições e nunca declara teste independente pronto. Não houve retreinamento nem alteração da interface ou do modelo padrão.

Comando executado:

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Resultado: **26 testes passaram**, incluindo os 17 anteriores e 9 testes novos de consentimento, escopo de uso, mapeamento CSV, privacidade, duplicatas, rótulos, OFX, fluxo CLI completo e portão de qualidade. Os testes usam somente dados fictícios em memória/temporários. O importador mínimo não cobre todos os OFX/CSV bancários, não reconhece toda informação pessoal em texto livre e não comprova que o portador do manifesto é titular; essas verificações exigem processo humano antes de dados reais.

Próximo bloqueio: obter consentimentos reais documentados e exportações voluntárias, depois confirmar rótulos e diversidade por classe/banco/família. A base de treinamento brasileira e o teste independente **continuam pendentes**. Não há candidato de modelo ou limiar aprovado nesta etapa.
