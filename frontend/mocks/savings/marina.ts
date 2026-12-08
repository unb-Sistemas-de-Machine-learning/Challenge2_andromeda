// Economia demonstrativa da Marina (Figma 119:343), consistente com o Dashboard,
// o Perfil Financeiro, Recorrentes e Alertas de novembro/2026.

import { filledDashboard, monthlyTotals } from "@/mocks/dashboard/filled";
import { marinaProfile } from "@/mocks/profile/marina";

import type { SavingsDataset, SavingsGoal } from "./types";

const REFERENCE_MONTH = "2026-11";

// Saldo médio set–nov/2026 (receitas − despesas da série do Dashboard): R$ 2.172,53.
const lastThree = monthlyTotals.slice(-3);
const averageBalance =
  Math.round(
    (lastThree.reduce((acc, month) => acc + month.income - month.expenses, 0) / lastThree.length) *
      100,
  ) / 100;

const income = marinaProfile.incomes.reduce((acc, item) => acc + item.amount, 0);

const principal = marinaProfile.goals.find((goal) => goal.principal);
const goal: SavingsGoal = {
  name: principal?.name ?? "Objetivo principal",
  shortName: principal?.name.split(" ")[0] ?? "Objetivo",
  target: principal?.target ?? 0,
  saved: principal?.progress?.current ?? 0,
  // Ritmo atual de aportes (Dashboard: R$ 250,00/mês em out e nov).
  monthlyContribution: filledDashboard.goal.contributions[0]?.value ?? 0,
};

const [deliveryRecommendation, reserveRecommendation] = filledDashboard.recommendations.items;

// Estado "Visão geral" (Figma 119:344).
export const marinaSavings: SavingsDataset = {
  referenceMonth: REFERENCE_MONTH,
  history: { monthsAvailable: 6, monthsRequired: 2 },
  income,
  averageBalance,
  referenceReduction: 0.2,
  opportunities: [
    {
      id: "delivery",
      name: "Delivery",
      kind: "categoria-aumento",
      reason: "R$ 610,00 em novembro, 42% acima da sua média de jun–out (R$ 430,00).",
      monthlyAmount: 610,
    },
    {
      id: "transporte",
      name: "Transporte",
      kind: "categoria-aumento",
      reason:
        "R$ 468,30 em novembro, 38% acima da média de jun–set (R$ 339,30). Veja o alerta de mudança de hábito.",
      monthlyAmount: 468.3,
    },
    {
      id: "assinaturas",
      name: "Assinaturas",
      kind: "despesa-recorrente",
      reason:
        "Academia Movimento e Música Plus somam R$ 151,80 por mês, confirmadas em Recorrentes.",
      monthlyAmount: 151.8,
    },
  ],
  defaultSimulation: ["delivery", "transporte"],
  // Valores ilustrativos (C30): a regra de divisão ainda não foi definida.
  allocation: [
    { id: "reserva", label: "Reserva de emergência", note: "Prioridade: é o seu objetivo principal", value: 400, color: "var(--color-bg-brand)" },
    { id: "economia", label: "Economia", note: "Para gastos planejados e metas de curto prazo", value: 300, color: "var(--color-chart-cat-2)" },
    { id: "investimentos", label: "Investimentos", note: "Perfil de risco moderado (informado por você)", value: 200, color: "var(--color-chart-cat-4)" },
    { id: "livre", label: "Livre para gastos variáveis", note: "Margem para imprevistos do mês", value: 1272.53, color: "var(--color-bg-muted)" },
  ],
  goal,
  recommendations: [deliveryRecommendation, reserveRecommendation],
};

// Sem oportunidades (Figma 120:973): sem simulação; só o planejamento.
export const marinaSavingsNoOpportunities: SavingsDataset = {
  ...marinaSavings,
  opportunities: [],
  defaultSimulation: [],
  recommendations: [reserveRecommendation],
};

// Saldo negativo (Figma 120:1251, C33): cenário hipotético. Mudam só o saldo
// médio, a alocação e o efeito no objetivo; a reserva sai das recomendações (RN07).
export const marinaSavingsNegative: SavingsDataset = {
  ...marinaSavings,
  averageBalance: -370,
  allocation: null,
  recommendations: [deliveryRecommendation],
  hypotheticalNote:
    "Cenário hipotético para demonstrar a regra de saldo negativo ou nulo (US07.04): só o saldo médio, o cartão de alocação e o efeito no objetivo mudam em relação à tela padrão.",
};

// Histórico insuficiente (Figma 120:1624): 1 de 2 meses (mínimo provisório, C32).
export const marinaSavingsInsufficient: SavingsDataset = {
  ...marinaSavings,
  history: { monthsAvailable: 1, monthsRequired: 2 },
};
