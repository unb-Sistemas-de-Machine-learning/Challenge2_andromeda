// Alertas demonstrativos da Marina (Figma 116:343). Os 4 pendentes de
// novembro/2026 são os mesmos do Dashboard (contador = 4); os resolvidos de
// outubro formam o histórico do filtro "Resolvidos".

import type { AlertsDataset, FinancialAlert } from "./types";

const CREDITO = "Cartão de crédito";
const SEM_IDENTIFICADOR = null;

export const villaAlert: FinancialAlert = {
  id: "alerta-villa",
  type: "gasto-acima",
  level: "atencao",
  date: "2026-11-20",
  category: "Alimentação",
  subject: "Restaurante Villa",
  headline: { kind: "currency", amount: 486 },
  description:
    "Este gasto foi 3,2× a sua mediana em Alimentação, que é de R$ 152,00 por compra. Confira se foi algo planejado.",
  evidence: {
    kind: "comparacao",
    current: { label: "Esta transação", value: 486 },
    baseline: { label: "Sua mediana em Alimentação", value: 152 },
  },
  method:
    "Método: Z-Score robusto, com percentil 90 como critério complementar · comparado com seu histórico em Alimentação (jun–out)",
};

const unusualPurchase: FinancialAlert = {
  id: "alerta-eletronicos",
  type: "compra-incomum",
  level: "verificar",
  date: "2026-11-16",
  category: "Outros",
  subject: "Eletrônicos Prime",
  headline: { kind: "currency", amount: 224 },
  description:
    "Esta compra é diferente do seu comportamento habitual quando valor, frequência, categoria e estabelecimento são considerados juntos.",
  evidence: {
    kind: "caracteristicas",
    title: "O que tornou esta compra incomum",
    items: [
      "Estabelecimento: primeira compra em Eletrônicos Prime",
      "Valor: 2,6× a sua média em Outros (R$ 86,00)",
      "Frequência: 1ª compra acima de R$ 200 em Outros desde jun/2026",
    ],
  },
  method:
    "Método: Isolation Forest · considera valor, frequência, categoria e estabelecimento do seu histórico",
};

const DUPLICATE_METHOD =
  "Método: regra de duplicidade · compara valor, data, horário, estabelecimento e identificador (quando disponível)";

export const gymDuplicateAlert: FinancialAlert = {
  id: "alerta-academia",
  type: "duplicidade",
  level: "verificar",
  date: "2026-11-14",
  category: "Assinaturas",
  subject: "Academia Movimento",
  headline: { kind: "repeated", count: 2, amount: 129.9 },
  description:
    "Duas cobranças com o mesmo valor e o mesmo estabelecimento, com 3 minutos de diferença. Confira se ambas são suas antes de contestar.",
  evidence: {
    kind: "duplicidade",
    gap: "3 min",
    charges: [
      { description: "Academia Movimento", date: "2026-11-14", time: "07:02", source: CREDITO, identifier: SEM_IDENTIFICADOR, amount: -129.9 },
      { description: "Academia Movimento", date: "2026-11-14", time: "07:05", source: CREDITO, identifier: SEM_IDENTIFICADOR, amount: -129.9 },
    ],
  },
  method: DUPLICATE_METHOD,
};

const habitChange: FinancialAlert = {
  id: "alerta-transporte",
  type: "mudanca-habito",
  level: "informativo",
  date: "2026-11-28",
  category: "Transporte",
  subject: "out–nov/2026",
  headline: { kind: "percent", value: 38 },
  description:
    "Seus gastos com Transporte subiram 38% em relação à média de jun–set e continuam acima do padrão há 2 meses seguidos.",
  evidence: {
    kind: "serie",
    points: [
      { label: "Jun", value: 332.1, highlight: false },
      { label: "Jul", value: 348.5, highlight: false },
      { label: "Ago", value: 330.2, highlight: false },
      { label: "Set", value: 346.4, highlight: false },
      { label: "Out", value: 471.8, highlight: true },
      { label: "Nov", value: 468.3, highlight: true },
    ],
    summary: "Média jun–set: R$ 339,30 · média out–nov: R$ 470,05",
  },
  method:
    "Método: Change Point Detection (CUSUM) · só sinaliza aumentos persistentes, não um mês isolado",
};

// Histórico de alertas já tratados (frame "Filtro: Resolvidos").
const resolvedHistory: FinancialAlert[] = [
  {
    id: "alerta-uber-out",
    type: "duplicidade",
    level: "verificar",
    date: "2026-10-30",
    category: "Transporte",
    subject: "Uber",
    headline: { kind: "repeated", count: 2, amount: 24.9 },
    description:
      "Duas cobranças com o mesmo valor e o mesmo estabelecimento, com 11 minutos de diferença.",
    evidence: {
      kind: "duplicidade",
      gap: "11 min",
      charges: [
        { description: "Uber · Viagem", date: "2026-10-30", time: "18:41", source: CREDITO, identifier: SEM_IDENTIFICADOR, amount: -24.9 },
        { description: "Uber · Viagem", date: "2026-10-30", time: "18:52", source: CREDITO, identifier: SEM_IDENTIFICADOR, amount: -24.9 },
      ],
    },
    method: DUPLICATE_METHOD,
    resolution: { status: "resolvido", reason: "nao-duplicada", date: "2026-10-31" },
  },
  {
    id: "alerta-mercado-out",
    type: "gasto-acima",
    level: "atencao",
    date: "2026-10-12",
    category: "Alimentação",
    subject: "Mercado Bom Preço",
    headline: { kind: "currency", amount: 540 },
    description: "Este gasto foi 3,6× a sua mediana em Alimentação, que é de R$ 152,00 por compra.",
    evidence: {
      kind: "comparacao",
      current: { label: "Esta transação", value: 540 },
      baseline: { label: "Sua mediana em Alimentação", value: 152 },
    },
    method:
      "Método: Z-Score robusto, com percentil 90 como critério complementar · comparado com seu histórico em Alimentação (jun–set)",
    resolution: { status: "resolvido", date: "2026-10-13" },
  },
];

// Estado padrão: 6 meses de extratos, 4 alertas pendentes em nov/2026.
export const marinaAlerts: AlertsDataset = {
  referenceMonth: "2026-11",
  history: { monthsAvailable: 6, monthsRequired: 3 },
  alerts: [villaAlert, unusualPurchase, gymDuplicateAlert, habitChange, ...resolvedHistory],
};

// Histórico insuficiente (Figma 117:1156): só nov/2026; apenas a regra de
// duplicidade está ativa (C7).
export const marinaAlertsInsufficient: AlertsDataset = {
  referenceMonth: "2026-11",
  history: { monthsAvailable: 1, monthsRequired: 3 },
  alerts: [gymDuplicateAlert],
};

// Nenhum alerta pendente (Figma 117:1508): só o histórico já tratado.
export const marinaAlertsNone: AlertsDataset = {
  referenceMonth: "2026-11",
  history: { monthsAvailable: 6, monthsRequired: 3 },
  alerts: resolvedHistory,
};

// Data usada para registrar ações nesta demonstração (último dia de nov/2026).
export const DEMO_TODAY = "2026-11-30";
