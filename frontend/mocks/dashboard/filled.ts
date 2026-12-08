// Estado "Preenchido" (Figma 14:116): seis meses de histórico, novembro/2026.
// Dados demonstrativos e fictícios, consistentes com o Perfil Financeiro.

import type { MonthlyTotals, PopulatedDashboard } from "./types";

// Série mensal de dez/2025 a nov/2026. Média de despesas jun–nov = R$ 3.908,73;
// saldo médio set–nov = R$ 2.172,53 (citado na recomendação de reserva).
export const monthlyTotals: MonthlyTotals[] = [
  { month: "2025-12", income: 6100, expenses: 3900 },
  { month: "2026-01", income: 6150, expenses: 3650 },
  { month: "2026-02", income: 6100, expenses: 3600 },
  { month: "2026-03", income: 6200, expenses: 3700 },
  { month: "2026-04", income: 6150, expenses: 3600 },
  { month: "2026-05", income: 6200, expenses: 3650 },
  { month: "2026-06", income: 5850, expenses: 3720 },
  { month: "2026-07", income: 5850, expenses: 3910 },
  { month: "2026-08", income: 6100, expenses: 3640 },
  { month: "2026-09", income: 6049.99, expenses: 4020 },
  { month: "2026-10", income: 6200, expenses: 3850 },
  { month: "2026-11", income: 6450, expenses: 4312.4 },
];

export const filledDashboard: PopulatedDashboard = {
  state: "preenchido",
  greeting: "Olá, Marina. Este é o resumo das suas finanças em novembro de 2026.",
  monthlyTotals,
  currentMonth: "2026-11",
  availablePeriods: ["mes", "3m", "6m", "personalizado"],
  recommendationsSummary: {
    subtitle: "2 novas · nov/2026",
    items: [
      {
        id: "delivery",
        icon: "lightbulb",
        overline: "Economia",
        title: "Reduza o delivery em 20%",
        impact: "R$ 122,00/mês",
        impactNote: "economia estimada",
      },
      {
        id: "reserva",
        icon: "target",
        overline: "Planejamento",
        title: "Reserve R$ 400 por mês",
        impact: "jun/2027",
        impactNote: "meta antecipada",
      },
    ],
  },
  evolution: {
    kind: "chart",
    subtitle: "Receitas e despesas · últimos 6 meses",
    months: ["2026-06", "2026-07", "2026-08", "2026-09", "2026-10", "2026-11"],
    categories: [
      "Moradia",
      "Alimentação",
      "Transporte",
      "Outros",
      "Lazer",
      "Assinaturas",
      "Saúde",
    ],
    expensesByCategory: {
      Moradia: [1450, 1450, 1450, 1450, 1450, 1450],
      Alimentação: [860, 905, 840, 1010, 940, 1124.6],
      Transporte: [330, 340, 325, 330, 450, 468.3],
      Outros: [380, 490, 360, 420, 400, 413],
      Lazer: [320, 330, 290, 360, 300, 312],
      Assinaturas: [281.7, 281.7, 281.7, 281.7, 281.7, 289.6],
      Saúde: [98.3, 113.3, 93.3, 168.3, 28.3, 254.9],
    },
    insight:
      "Suas despesas de novembro estão 10,3% acima da média dos últimos 6 meses (R$ 3.908,73). O maior aumento foi em Alimentação.",
  },
  alerts: {
    pendingCount: 4,
    items: [
      {
        id: "a1",
        level: "atencao",
        title: "Gasto acima do habitual",
        description:
          "R$ 486,00 em Restaurante Villa (Alimentação): 3,2× a sua mediana nessa categoria, que é de R$ 152,00.",
        method: "Método: Z-Score robusto",
        date: "2026-11-20",
      },
      {
        id: "a2",
        level: "verificar",
        title: "Possível cobrança duplicada",
        description:
          "Duas cobranças de R$ 129,90 da Academia Movimento em 14/11, com 3 minutos de diferença. Confira se ambas são suas.",
        method: "Método: regra de duplicidade",
        date: "2026-11-14",
      },
      {
        id: "a3",
        level: "informativo",
        title: "Mudança no padrão de consumo",
        description:
          "Transporte subiu 38% em relação à média de jun–set e se manteve acima do padrão por 2 meses seguidos.",
        method: "Método: Change Point Detection",
        date: "2026-11-28",
      },
    ],
  },
  categories: [
    { name: "Moradia", value: 1450 },
    { name: "Alimentação", value: 1124.6 },
    { name: "Transporte", value: 468.3 },
    { name: "Outros", value: 413 },
    { name: "Lazer", value: 312 },
    { name: "Assinaturas", value: 289.6 },
    { name: "Saúde", value: 254.9 },
  ],
  recurring: {
    kind: "detected",
    subtitle: "Identificadas pela frequência e valor",
    items: [
      { id: "r1", name: "Aluguel", meta: "Mensal · dia 05", value: 1350 },
      { id: "r2", name: "Academia Movimento", meta: "Mensal · dia 14", value: 129.9 },
      { id: "r3", name: "Internet fibra", meta: "Mensal · dia 10", value: 100 },
      { id: "r4", name: "Música Plus", meta: "Mensal · dia 18", value: 21.9 },
    ],
    suggestion: {
      title: "Nova recorrência sugerida",
      description:
        "Armazenamento em nuvem · R$ 7,90 · 3 cobranças em intervalos mensais.",
      item: {
        id: "r5",
        name: "Armazenamento em nuvem",
        meta: "Mensal · dia 22",
        value: 7.9,
      },
    },
  },
  goal: {
    category: "Economizar dinheiro",
    name: "Reserva de emergência",
    target: 5000,
    deadlineLabel: "dez/2027",
    saved: 2250,
    progressLabel: "45% concluído",
    remainingLabel: "Faltam 13 meses",
    contributions: [
      { label: "Novembro", value: 250 },
      { label: "Outubro", value: 250 },
      { label: "Setembro", value: 200 },
    ],
    status: {
      tone: "success",
      icon: "check-circle",
      message:
        "No ritmo atual (R$ 250,00/mês), você atinge a meta em out/2027 — dentro do prazo.",
    },
  },
  transactions: {
    totalInMonth: 87,
    monthLabel: "novembro",
    items: [
      { id: "t1", date: "2026-11-29", description: "Mercado Bom Preço", source: "Cartão de débito", category: "Alimentação", amount: -286.4 },
      { id: "t2", date: "2026-11-28", description: "iFood · Restaurante Sabor", source: "Cartão de crédito", category: "Alimentação", amount: -64.9 },
      { id: "t3", date: "2026-11-27", description: "Uber · Viagem", source: "Cartão de crédito", category: "Transporte", amount: -32.7 },
      { id: "t4", date: "2026-11-25", description: "PIX recebido · Cliente freelance", source: "PIX", category: "Receita", amount: 650 },
      { id: "t5", date: "2026-11-24", description: "PAG*LOJAXYZ 3/5", source: "Cartão de crédito", category: "Outros", amount: -189, lowConfidence: true },
      { id: "t6", date: "2026-11-20", description: "Restaurante Villa", source: "Cartão de crédito", category: "Alimentação", amount: -486 },
      { id: "t7", date: "2026-11-18", description: "Drogaria Saúde+", source: "Cartão de débito", category: "Saúde", amount: -89.9 },
      { id: "t8", date: "2026-11-05", description: "Salário · Empresa Aurora", source: "Transferência", category: "Receita", amount: 5800 },
    ],
  },
  recommendations: {
    subtitle: "Com base no seu histórico e perfil",
    items: [
      {
        id: "delivery",
        type: "economia",
        title: "Reduza o delivery em 20%",
        description:
          "Você gastou R$ 610,00 com delivery em novembro, 42% acima da sua média de jun–out (R$ 430,00).",
        impact: "R$ 122,00/mês",
        impactNote: "≈ R$ 1.464,00 por ano",
        basis:
          "Baseado em: 14 pedidos de delivery em novembro e na média dos 5 meses anteriores.",
      },
      {
        id: "reserva",
        type: "planejamento",
        title: "Reserve R$ 400 por mês",
        description:
          "Seu saldo médio nos últimos 3 meses foi de R$ 2.172,53. Reservar R$ 400 antecipa sua meta para jun/2027.",
        impact: "R$ 400,00/mês",
        impactNote: "18% do saldo médio",
        basis:
          "Baseado em: renda informada, despesas fixas e objetivo “Reserva de emergência”. Orientação geral, não é consultoria financeira.",
      },
    ],
  },
  disclaimer:
    "Dados demonstrativos para o protótipo acadêmico SML Challenge 2. Nomes, valores e análises são fictícios. Alertas indicam possíveis anomalias, não fraudes; estimativas e sugestões não constituem consultoria financeira.",
};
