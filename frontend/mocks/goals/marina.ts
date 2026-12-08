// Objetivos demonstrativos da Marina (Figma 123:343), derivados do Perfil
// Financeiro, do Dashboard e da Economia para manter os mesmos valores.

import { formatCurrency } from "@/lib/format";
import { demoRoutes } from "@/lib/routes";
import { impactOf, simulate } from "@/lib/savings";
import { filledDashboard } from "@/mocks/dashboard/filled";
import type { MonthKey } from "@/mocks/dashboard/types";
import { marinaProfile } from "@/mocks/profile/marina";
import { marinaSavings } from "@/mocks/savings/marina";

import type { AccumulationGoal, GoalsDataset, LimitGoal } from "./types";

const REFERENCE_MONTH: MonthKey = "2026-11";

const [reserveProfile, deliveryProfile] = marinaProfile.goals;

// Aportes do Dashboard (nov, out e set/2026).
const contributions = filledDashboard.goal.contributions.map((item, index) => ({
  month: `2026-${String(11 - index).padStart(2, "0")}` as MonthKey,
  value: item.value,
}));
const currentPace = contributions[0]?.value ?? 0;

// Simulação padrão de Economia (Delivery + Transporte, −20%): R$ 215,66/mês.
const simulated = simulate(
  marinaSavings.opportunities,
  marinaSavings.defaultSimulation,
  marinaSavings.referenceReduction,
).monthly;
const reserveRecommendation = filledDashboard.recommendations.items.find(
  (item) => item.id === "reserva",
);
const deliveryOpportunity = marinaSavings.opportunities.find((item) => item.id === "delivery");

const reserve: AccumulationGoal = {
  kind: "acumular",
  id: reserveProfile.id,
  type: reserveProfile.type,
  name: reserveProfile.name,
  principal: reserveProfile.principal,
  target: reserveProfile.target,
  saved: reserveProfile.progress?.current ?? 0,
  deadline: reserveProfile.deadline,
  contributions,
  scenarios: [
    { label: "No ritmo atual", monthly: currentPace, showMonthly: true, alternative: false },
    {
      label: `Com a recomendação “${reserveRecommendation?.title ?? "Reserve R$ 400 por mês"}”`,
      monthly: 400,
      showMonthly: false,
      alternative: true,
    },
    {
      label: "Com a simulação de economia",
      monthly: Math.round((currentPace + simulated) * 100) / 100,
      showMonthly: true,
      alternative: true,
    },
  ],
};

const delivery: LimitGoal = {
  kind: "limite",
  id: deliveryProfile.id,
  type: deliveryProfile.type,
  name: deliveryProfile.name,
  principal: deliveryProfile.principal,
  limit: deliveryProfile.target,
  spent: deliveryProfile.progress?.current ?? 0,
  // Média de jun–out citada na oportunidade de delivery (T14).
  average: { period: "jun–out", value: 430 },
  opportunity: deliveryOpportunity
    ? {
        text: `Oportunidade de economia ligada a este limite: reduzir o delivery em 20% (≈ ${formatCurrency(
          impactOf(deliveryOpportunity, 0.2),
        )}/mês). Gasto calculado a partir dos extratos.`,
        href: `${demoRoutes.economia}#oportunidades`,
      }
    : null,
};

// Estado "Acompanhamento" (Figma 123:344): 6 meses de extratos.
export const marinaGoals: GoalsDataset = {
  referenceMonth: REFERENCE_MONTH,
  history: { monthsAvailable: 6, monthsRequired: 3 },
  goals: [reserve, delivery],
};

// Histórico insuficiente (Figma 124:703): só nov/2026 importado; a projeção
// fica indisponível e a média do delivery ainda não existe.
export const marinaGoalsInsufficient: GoalsDataset = {
  referenceMonth: REFERENCE_MONTH,
  history: { monthsAvailable: 1, monthsRequired: 3 },
  goals: [
    { ...reserve, contributions: contributions.slice(0, 1) },
    { ...delivery, average: null },
  ],
};

// Sem objetivos (Figma 124:483).
export const marinaGoalsEmpty: GoalsDataset = {
  ...marinaGoals,
  goals: [],
};
