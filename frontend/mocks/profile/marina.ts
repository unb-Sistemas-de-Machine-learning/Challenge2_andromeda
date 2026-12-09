// Perfil demonstrativo da persona Marina Costa (Figma 76:209 e 78:580).
// Valores consistentes com o Dashboard de novembro/2026: renda R$ 6.450,00,
// despesas fixas confirmadas R$ 1.601,80 e parcela "PAG*LOJAXYZ 3/5" de R$ 189,00.

import { currentUser } from "@/mocks/session";

import type { FinancialProfile } from "./types";

export const marinaProfile: FinancialProfile = {
  personal: {
    name: currentUser.name,
    email: currentUser.email,
    createdAt: "2026-11-18",
    usage: "Individual",
  },
  incomes: [
    {
      id: "inc-salario",
      description: "Salário · Empresa Aurora",
      kind: "fixa",
      amount: 5800,
      day: 5,
      source: "manual",
      detail: "Confirmado nos extratos: R$ 5.800,00 recebidos em 05/11.",
    },
    {
      id: "inc-freelance",
      description: "Freelance",
      kind: "variavel",
      amount: 650,
      day: null,
      source: "manual",
      detail:
        "Média detectada nos extratos (jun–nov): R$ 266,67/mês, abaixo do valor informado.",
      amountHint: "Média nos extratos: R$ 266,67/mês.",
    },
  ],
  expenses: [
    {
      id: "exp-aluguel",
      name: "Aluguel",
      type: "aluguel",
      amount: 1350,
      dueDay: 5,
      source: "manual",
      status: "confirmada",
      detail: "Encontrado nos extratos todos os meses desde jun/2026.",
    },
    {
      id: "exp-internet",
      name: "Internet fibra",
      type: "assinatura",
      amount: 100,
      dueDay: 10,
      source: "manual",
      status: "confirmada",
    },
    {
      id: "exp-academia",
      name: "Academia Movimento",
      type: "assinatura",
      amount: 129.9,
      dueDay: 14,
      source: "manual",
      status: "confirmada",
      detail: "Em 14/11 houve duas cobranças: veja o alerta de possível duplicidade.",
    },
    {
      id: "exp-musica",
      name: "Música Plus",
      type: "assinatura",
      amount: 21.9,
      dueDay: 18,
      source: "detected",
      status: "confirmada",
      detail: "Identificada por 6 cobranças mensais de R$ 21,90.",
    },
    {
      id: "exp-nuvem",
      name: "Armazenamento em nuvem",
      type: "assinatura",
      amount: 7.9,
      dueDay: 22,
      source: "detected",
      status: "sugerida",
      detail: "3 cobranças mensais de R$ 7,90 (set–nov).",
    },
  ],
  debts: [
    {
      id: "debt-lojaxyz",
      description: "Loja XYZ",
      type: "parcelamento",
      installment: 189,
      remainingInstallments: 2,
      source: "detected",
      meta: "Parcelamento no cartão · parcela 3 de 5 · termina em jan/2027",
      detail: "Detectado em “PAG*LOJAXYZ 3/5”.",
    },
  ],
  goals: [
    {
      id: "goal-reserva",
      type: "economizar",
      name: "Reserva de emergência",
      target: 5000,
      deadline: "2027-12",
      principal: true,
      source: "manual",
      progress: { current: 2250 },
    },
    {
      id: "goal-delivery",
      type: "controlar",
      name: "Limite mensal de delivery",
      target: 450,
      deadline: null,
      principal: false,
      source: "manual",
      progress: { current: 610, periodLabel: "novembro" },
    },
  ],
  preferences: {
    purposes: ["economizar", "controlar"],
    risk: "moderado",
    allocationSuggestions: true,
    learnFromCorrections: true,
  },
  dataSources: {
    summary: "6 extratos importados · jun–nov/2026",
    items: [
      {
        id: "src-nov",
        name: "extrato-nov-2026.pdf",
        description: "PDF digital · importado em 29/11/2026 · 87 transações",
        icon: "file-text",
        available: true,
      },
      {
        id: "src-openfinance",
        name: "Open Finance",
        description: "Conexão direta com o banco · em breve",
        icon: "landmark",
        available: false,
      },
    ],
  },
};
