// Transações demonstrativas da Marina (jun–nov/2026), consistentes com o Dashboard:
// novembro tem 87 transações, R$ 6.450,00 de receitas, R$ 4.312,40 de despesas e
// os mesmos totais por categoria do cartão "Gastos por categoria". Os meses
// anteriores seguem a série mensal e a evolução por categoria do Dashboard.

import { filledDashboard, monthlyTotals } from "@/mocks/dashboard/filled";
import type { MonthKey } from "@/mocks/dashboard/types";

import type { Classification, Transaction, TransactionsDataset } from "./types";

const DEBITO = "Cartão de débito";
const CREDITO = "Cartão de crédito";
const PIX = "PIX";
const TRANSFERENCIA = "Transferência";

type Row = [
  day: number,
  description: string,
  source: string,
  category: string,
  amount: number,
  extra?: { classification?: Classification; aiCategory?: string; possibleDuplicate?: boolean },
];

function build(month: MonthKey, rows: Row[]): Transaction[] {
  return rows.map(([day, description, source, category, amount, extra], index) => ({
    id: `${month}-${String(index + 1).padStart(2, "0")}`,
    date: `${month}-${String(day).padStart(2, "0")}`,
    description,
    source,
    category,
    aiCategory: extra?.aiCategory ?? category,
    classification: extra?.classification ?? "automatica",
    amount,
    ...(extra?.possibleDuplicate ? { possibleDuplicate: true } : {}),
  }));
}

// Repete uma despesa em vários dias (ex.: metrô, estacionamento).
function repeat(
  days: number[],
  description: string,
  source: string,
  category: string,
  value: number,
): Row[] {
  return days.map((day) => [day, description, source, category, -value]);
}

// Novembro/2026 (Figma 104:313): as 12 primeiras linhas por data são as do
// frame "Lista"; as 9 de Alimentação são as do frame "Filtrada".
const november: Row[] = [
  [29, "Mercado Bom Preço", DEBITO, "Alimentação", -286.4],
  [28, "iFood · Restaurante Sabor", CREDITO, "Alimentação", -64.9],
  [27, "Uber · Viagem", CREDITO, "Transporte", -32.7],
  [26, "Padaria Pão Quente", DEBITO, "Alimentação", -18.5],
  [25, "PIX recebido · Cliente freelance", PIX, "Receita", 650],
  [24, "PAG*LOJAXYZ 3/5", CREDITO, "Outros", -189, { classification: "baixa-confianca" }],
  [23, "Posto Avenida", DEBITO, "Transporte", -150],
  [22, "iFood · Pizzaria Forno", CREDITO, "Alimentação", -72.4],
  [21, "Cinema Lux", CREDITO, "Lazer", -56, { classification: "corrigida", aiCategory: "Outros" }],
  [20, "Restaurante Villa", CREDITO, "Alimentação", -486],
  [18, "Drogaria Saúde+", DEBITO, "Saúde", -89.9],
  [18, "Música Plus", CREDITO, "Assinaturas", -21.9],
  // Demais transações do mês (páginas 2 a 8).
  [16, "Uber · Viagem", CREDITO, "Transporte", -24.8],
  [15, "Mercado Bom Preço", DEBITO, "Alimentação", -112.3],
  [14, "Academia Movimento", CREDITO, "Assinaturas", -129.9],
  [14, "Academia Movimento", CREDITO, "Assinaturas", -129.9, { possibleDuplicate: true }],
  [13, "Livraria Página", CREDITO, "Lazer", -74],
  [12, "iFood · Sushi Kai", CREDITO, "Alimentação", -58.9],
  [11, "Uber · Viagem", CREDITO, "Transporte", -18.9],
  [10, "Internet fibra", CREDITO, "Moradia", -100],
  [9, "Uber · Viagem", CREDITO, "Transporte", -27.4],
  [8, "Padaria Pão Quente", DEBITO, "Alimentação", -15.2],
  [8, "Armazenamento em nuvem", CREDITO, "Assinaturas", -7.9],
  [7, "Teatro Municipal", CREDITO, "Lazer", -120],
  [6, "Laboratório Vida", DEBITO, "Saúde", -120],
  [5, "Salário · Empresa Aurora", TRANSFERENCIA, "Receita", 5800],
  [5, "Aluguel", TRANSFERENCIA, "Moradia", -1350],
  [4, "Uber · Viagem", CREDITO, "Transporte", -21.6],
  [3, "Café Central", DEBITO, "Alimentação", -10],
  [3, "Bike compartilhada", CREDITO, "Transporte", -9.6],
  [2, "Uber · Viagem", CREDITO, "Transporte", -15.3],
  [2, "Drogaria Saúde+", DEBITO, "Saúde", -45],
  [1, "Parque Aventura", CREDITO, "Lazer", -62],
  ...repeat(
    [17, 17, 13, 13, 12, 12, 11, 11, 10, 10, 9, 9, 6, 6, 5, 5, 4, 4, 3, 3],
    "Metrô · Bilhete único",
    DEBITO,
    "Transporte",
    8.4,
  ),
  ...repeat(
    [17, 16, 15, 13, 12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 17, 13, 10, 6, 3],
    "Estacionamento Centro",
    DEBITO,
    "Outros",
    6,
  ),
  ...repeat([15, 13, 11, 9, 7, 5, 3, 1], "Lavanderia Bolha", DEBITO, "Outros", 10),
  ...repeat([16, 14, 12, 10, 8, 4], "Papelaria Ponto", DEBITO, "Outros", 4),
];

// Divide um total em parcelas proporcionais aos pesos, em centavos exatos.
function split(total: number, weights: number[]): number[] {
  const cents = Math.round(total * 100);
  const sum = weights.reduce((acc, weight) => acc + weight, 0);
  const parts = weights.map((weight) => Math.floor((cents * weight) / sum));
  parts[parts.length - 1] += cents - parts.reduce((acc, part) => acc + part, 0);
  return parts.map((part) => part / 100);
}

type Template = [day: number, description: string, source: string, weight: number];

// Modelos dos meses anteriores: cada categoria é dividida entre estes itens.
const CATEGORY_TEMPLATES: Record<string, Template[]> = {
  Alimentação: [
    [27, "Mercado Bom Preço", DEBITO, 30],
    [23, "iFood · Restaurante Sabor", CREDITO, 8],
    [19, "Restaurante Villa", CREDITO, 15],
    [14, "Mercado Bom Preço", DEBITO, 22],
    [11, "iFood · Pizzaria Forno", CREDITO, 9],
    [8, "Padaria Pão Quente", DEBITO, 4],
    [4, "iFood · Sushi Kai", CREDITO, 8],
    [2, "Café Central", DEBITO, 4],
  ],
  Transporte: [
    [24, "Posto Avenida", DEBITO, 45],
    [17, "Uber · Viagem", CREDITO, 12],
    [12, "Metrô · Bilhete único", DEBITO, 20],
    [6, "Uber · Viagem", CREDITO, 10],
    [3, "Metrô · Bilhete único", DEBITO, 13],
  ],
  Outros: [
    [21, "Estacionamento Centro", DEBITO, 30],
    [15, "Lavanderia Bolha", DEBITO, 40],
    [9, "Papelaria Ponto", DEBITO, 30],
  ],
  Lazer: [
    [26, "Cinema Lux", CREDITO, 30],
    [16, "Livraria Página", CREDITO, 30],
    [7, "Parque Aventura", CREDITO, 40],
  ],
  Saúde: [
    [18, "Drogaria Saúde+", DEBITO, 60],
    [6, "Laboratório Vida", DEBITO, 40],
  ],
  Assinaturas: [
    [20, "Loja de aplicativos", CREDITO, 50],
    [12, "Jornal Digital", CREDITO, 50],
  ],
};

// Itens fixos por categoria, descontados do total antes da divisão.
const FIXED: Record<string, Row[]> = {
  Moradia: [
    [10, "Internet fibra", CREDITO, "Moradia", -100],
    [5, "Aluguel", TRANSFERENCIA, "Moradia", -1350],
  ],
  Assinaturas: [
    [18, "Música Plus", CREDITO, "Assinaturas", -21.9],
    [14, "Academia Movimento", CREDITO, "Assinaturas", -129.9],
  ],
};

// "Armazenamento em nuvem": 3 cobranças mensais (08/09, 08/10 e 08/11), a
// recorrência sugerida em T12.
const CLOUD_STORAGE: Row = [8, "Armazenamento em nuvem", CREDITO, "Assinaturas", -7.9];
const CLOUD_STORAGE_SINCE: MonthKey = "2026-09";

// Parcelamento "PAG*LOJAXYZ": parcelas 1/5 em set e 2/5 em out (3/5 em novembro).
const INSTALLMENTS: Partial<Record<MonthKey, Row>> = {
  "2026-09": [24, "PAG*LOJAXYZ 1/5", CREDITO, "Outros", -189],
  "2026-10": [24, "PAG*LOJAXYZ 2/5", CREDITO, "Outros", -189],
};

const SALARY = 5800;

function previousMonth(month: MonthKey): Row[] {
  const evolution = filledDashboard.evolution;
  if (evolution.kind !== "chart") return [];
  const index = evolution.months.indexOf(month);
  const income = monthlyTotals.find((item) => item.month === month)?.income ?? SALARY;
  const rows: Row[] = [[5, "Salário · Empresa Aurora", TRANSFERENCIA, "Receita", SALARY]];
  const freelance = Math.round((income - SALARY) * 100) / 100;
  if (freelance > 0) {
    rows.push([25, "PIX recebido · Cliente freelance", PIX, "Receita", freelance]);
  }

  for (const category of evolution.categories) {
    const total = evolution.expensesByCategory[category][index];
    const fixed = [...(FIXED[category] ?? [])];
    const installment = INSTALLMENTS[month];
    if (installment && installment[3] === category) fixed.push(installment);
    if (category === CLOUD_STORAGE[3] && month >= CLOUD_STORAGE_SINCE) fixed.push(CLOUD_STORAGE);
    rows.push(...fixed);
    const rest = total + fixed.reduce((acc, row) => acc + row[4], 0);
    const templates = CATEGORY_TEMPLATES[category];
    if (!templates || rest <= 0) continue;
    const parts = split(rest, templates.map((template) => template[3]));
    templates.forEach(([day, description, source], position) => {
      rows.push([day, description, source, category, -parts[position]]);
    });
  }
  return rows;
}

const PREVIOUS_MONTHS: MonthKey[] = ["2026-06", "2026-07", "2026-08", "2026-09", "2026-10"];

export const marinaTransactions: TransactionsDataset = {
  currentMonth: "2026-11",
  importSummary: "6 extratos importados (jun–nov/2026)",
  transactions: [
    ...build("2026-11", november),
    ...PREVIOUS_MONTHS.flatMap((month) => build(month, previousMonth(month))),
  ],
};
