# Demonstração gratuita com ngrok

Esta alternativa usa o mesmo `finapp_demo` e o mesmo gateway local da demonstração.
O ngrok fornece uma URL HTTPS do plano gratuito e a política em
`docker/demo/ngrok-policy.json` exige login Google com os endereços
`dvmrnapi@gmail.com` e `obolzanMGB@gmail.com`. O token do ngrok não entra no Git.

1. Crie uma conta gratuita em https://dashboard.ngrok.com/signup e obtenha o
   **authtoken** em https://dashboard.ngrok.com/get-started/your-authtoken.
2. Na raiz do repositório, com Docker Desktop aberto, execute:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\demo.ps1 -Action up
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start_demo_ngrok.ps1
```

O segundo script pede o authtoken sem mostrá-lo na tela e salva `.env.ngrok`,
ignorado pelo Git. Ele publica somente o gateway no ngrok; os demais serviços
permanecem internos ao Docker. Para verificar a aplicação local ou ler logs:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\demo.ps1 -Action check
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\demo.ps1 -Action logs
```

Abra a URL HTTPS mostrada pelo ngrok em outro navegador. O plano gratuito exibe
uma tela inicial de aviso; prossiga por ela e autentique com a conta Google
permitida. Confirme que a página de login do FinApp e `/api/health` abrem depois
do login Google com cada uma das duas contas. Teste também uma conta Google
diferente: ela deve receber 403.

Para encerrar o túnel e a stack:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\demo.ps1 -Action down
```

O PC e o Docker precisam permanecer ligados. O plano gratuito fornece um domínio
de desenvolvimento estável e limita a 3 identidades OAuth por mês, 1 GB de saída
e 20.000 requisições por mês. Há uma tela inicial de aviso no navegador. Consulte
os [limites oficiais](https://ngrok.com/docs/pricing-limits/free-plan-limits/) e a
[política OAuth](https://ngrok.com/docs/gateway/traffic-policy/examples/oauth-protection).
