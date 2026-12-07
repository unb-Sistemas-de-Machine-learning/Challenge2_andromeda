// Estado "Vazio" (Figma 22:633): perfil concluído, nenhum extrato importado.

import type { EmptyDashboard } from "./types";

export const emptyDashboard: EmptyDashboard = {
  state: "vazio",
  greeting: "Olá, Marina. Para começar, importe suas movimentações financeiras.",
  profileHighlights: [
    {
      icon: "trending-up",
      label: "Renda mensal informada",
      value: 6450,
      note: "2 fontes: salário (fixa) e freelance (variável)",
    },
    {
      icon: "repeat",
      label: "Despesas fixas informadas",
      value: 1579.9,
      note: "Aluguel, internet e academia",
    },
    {
      icon: "target",
      label: "Objetivo principal",
      value: 5000,
      note: "Reserva de emergência · até dez/2027",
    },
  ],
  disclaimer:
    "Dados demonstrativos para o protótipo acadêmico SML Challenge 2. Estado vazio: o usuário concluiu o perfil, mas ainda não importou movimentações. Nenhum gráfico é exibido sem dados.",
};
