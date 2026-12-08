// Estado "Histórico insuficiente" (Figma 23:758): apenas novembro/2026 importado.
// Mínimos provisórios (C7): evolução = 2 meses; recorrências = 3 cobranças;
// alertas por histórico = 3 meses; recomendações de economia = 2 meses.

import { routes } from "@/lib/routes";

import { filledDashboard } from "./filled";
import type { PopulatedDashboard } from "./types";

export const insufficientDashboard: PopulatedDashboard = {
  state: "insuficiente",
  greeting:
    "Olá, Marina. Este é o seu primeiro mês de dados: algumas análises ainda estão sendo construídas.",
  monthlyTotals: [{ month: "2026-11", income: 6450, expenses: 4312.4 }],
  currentMonth: "2026-11",
  availablePeriods: ["mes", "personalizado"],
  periodNote: "primeiro mês importado, sem período anterior",
  recommendationsSummary: {
    subtitle: "1 disponível · nov/2026",
    items: [
      {
        id: "reserva",
        icon: "target",
        overline: "Planejamento · perfil",
        title: "Reserve R$ 400 por mês",
        impact: "R$ 400,00/mês",
        impactNote: "baseado no perfil",
      },
    ],
    pendingNote: "Sugestões de economia aparecem após 2 meses de histórico.",
  },
  evolution: {
    kind: "notice",
    subtitle: "Receitas e despesas por mês",
    notice: {
      icon: "line-chart",
      title: "A evolução aparece a partir de 2 meses de dados",
      description:
        "Você importou apenas novembro/2026. Importe o extrato de outubro ou de meses anteriores para comparar receitas e despesas ao longo do tempo.",
      progress: { current: 1, total: 2, unit: "meses" },
      action: { label: "Importar meses anteriores", href: routes.importar },
    },
  },
  alerts: {
    pendingCount: 1,
    items: [filledDashboard.alerts.items[1]],
    pendingAnalyses: {
      icon: "clock",
      title: "Outros alertas em preparação",
      description:
        "Gasto acima do habitual, compra incomum e mudança de padrão comparam suas compras com o seu histórico. Eles serão ativados com 3 meses de dados.",
      progress: { current: 1, total: 3, unit: "meses" },
    },
  },
  categories: filledDashboard.categories,
  recurring: {
    kind: "profile",
    subtitle: "Despesas fixas informadas no perfil",
    notice: {
      icon: "repeat",
      title: "Detecção automática a partir de 3 cobranças",
      description:
        "Assinaturas e despesas fixas são identificadas quando a mesma cobrança se repete por 3 meses. Por enquanto, mostramos o que você informou no perfil.",
      progress: { current: 1, total: 3, unit: "meses" },
    },
    items: [
      { id: "p1", name: "Aluguel", meta: "Informado no perfil · mensal", value: 1350 },
      { id: "p2", name: "Academia Movimento", meta: "Informado no perfil · mensal", value: 129.9 },
      { id: "p3", name: "Internet fibra", meta: "Informado no perfil · mensal", value: 100 },
    ],
  },
  goal: {
    category: "Economizar dinheiro",
    name: "Reserva de emergência",
    target: 5000,
    deadlineLabel: "dez/2027",
    saved: 0,
    progressLabel: "0% · iniciado em nov/2026",
    remainingLabel: "Faltam 13 meses",
    contributions: [],
    status: {
      tone: "info",
      icon: "clock",
      message:
        "Para atingir a meta até dez/2027, reserve cerca de R$ 385,00 por mês. A previsão de ritmo aparece após 2 meses de aportes.",
    },
  },
  transactions: filledDashboard.transactions,
  recommendations: {
    subtitle: "Com base no seu perfil, por enquanto",
    pending: {
      icon: "lightbulb",
      title: "Recomendações de economia em preparação",
      description:
        "Precisamos de pelo menos 2 meses de histórico para comparar seus gastos com a sua média e sugerir onde economizar.",
      progress: { current: 1, total: 2, unit: "meses" },
    },
    items: [
      {
        id: "reserva",
        type: "planejamento",
        title: "Reserve R$ 400 por mês",
        description:
          "Com renda informada de R$ 6.450,00 e despesas fixas de R$ 1.579,90, reservar R$ 400 por mês permite atingir sua meta até dez/2027 (são necessários R$ 385,00/mês).",
        impact: "R$ 400,00/mês",
        impactNote: "6% da renda informada",
        basis:
          "Baseado em: dados do seu perfil (critério provisório enquanto não há histórico). Orientação geral, não é consultoria financeira.",
      },
    ],
  },
  disclaimer:
    "Dados demonstrativos para o protótipo acadêmico SML Challenge 2. Histórico insuficiente: apenas novembro/2026 foi importado. Análises que dependem de histórico mostram o que falta em vez de resultados.",
};
