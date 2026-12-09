// Tipos de domínio do Dashboard (T7). Os mocks seguem estes contratos para que a
// troca por dados reais da API altere só a origem dos dados, não os componentes.

import type { IconName } from "@/components/ui/Icon";

export type DashboardState = "preenchido" | "insuficiente" | "vazio";

export type PeriodKey = "mes" | "3m" | "6m" | "personalizado";

// Mês no formato "2026-11".
export type MonthKey = `${number}-${number}`;

export interface MonthlyTotals {
  month: MonthKey;
  income: number;
  expenses: number;
}

export interface Notice {
  icon: IconName;
  title: string;
  description: string;
  progress?: { current: number; total: number; unit: string };
  action?: { label: string; href: string | null };
}

export interface RecommendationSummaryItem {
  id: string;
  icon: IconName;
  overline: string;
  title: string;
  impact: string;
  impactNote: string;
}

export interface EvolutionChart {
  kind: "chart";
  subtitle: string;
  // Meses exibidos, do mais antigo ao mais recente.
  months: MonthKey[];
  categories: string[];
  // Despesas por categoria em cada mês (mesma ordem de `months`).
  expensesByCategory: Record<string, number[]>;
  insight: string;
}

export interface EvolutionNotice {
  kind: "notice";
  subtitle: string;
  notice: Notice;
}

export type AlertLevel = "atencao" | "verificar" | "informativo";

export interface AlertItem {
  id: string;
  level: AlertLevel;
  title: string;
  description: string;
  method: string;
  date: string; // ISO
}

export interface AlertsData {
  pendingCount: number;
  items: AlertItem[];
  // Análises que ainda dependem de histórico.
  pendingAnalyses?: Notice;
}

export interface CategorySpending {
  name: string;
  value: number;
}

export interface RecurringItem {
  id: string;
  name: string;
  meta: string;
  value: number;
}

export type RecurringData =
  | {
      kind: "detected";
      subtitle: string;
      items: RecurringItem[];
      // Recorrência encontrada nos extratos que aguarda confirmação do usuário.
      suggestion?: { title: string; description: string; item: RecurringItem };
    }
  | {
      // Sem histórico suficiente: mostra as despesas fixas informadas no perfil.
      kind: "profile";
      subtitle: string;
      notice: Notice;
      items: RecurringItem[];
    };

export interface GoalData {
  category: string;
  name: string;
  target: number;
  deadlineLabel: string;
  saved: number;
  progressLabel: string;
  remainingLabel: string;
  contributions: { label: string; value: number }[];
  status: { tone: "success" | "info"; icon: IconName; message: string };
}

export interface TransactionItem {
  id: string;
  date: string; // ISO
  description: string;
  source: string;
  category: string;
  amount: number; // negativo = despesa
  lowConfidence?: boolean;
}

export interface TransactionsData {
  // Total de transações do mês e nome do mês, para o subtítulo do cartão.
  totalInMonth: number;
  monthLabel: string;
  // Lista resumida, da mais recente para a mais antiga.
  items: TransactionItem[];
  // Dados reais: lançamentos do mês ainda sem categoria (Gold sem predição).
  pendingClassification?: number;
}

export interface RecommendationItem {
  id: string;
  type: "economia" | "planejamento";
  title: string;
  description: string;
  impact: string;
  impactNote: string;
  basis: string;
}

export interface RecommendationsData {
  subtitle: string;
  pending?: Notice;
  items: RecommendationItem[];
}

export interface PopulatedDashboard {
  state: "preenchido" | "insuficiente";
  greeting: string;
  // Série mensal usada para KPIs e filtro de período.
  monthlyTotals: MonthlyTotals[];
  // Mês de referência ("Mês atual").
  currentMonth: MonthKey;
  // Períodos que exigem mais histórico ficam desabilitados.
  availablePeriods: PeriodKey[];
  periodNote?: string;
  recommendationsSummary: {
    subtitle: string;
    items: RecommendationSummaryItem[];
    pendingNote?: string;
  };
  evolution: EvolutionChart | EvolutionNotice;
  alerts: AlertsData;
  categories: CategorySpending[];
  recurring: RecurringData;
  goal: GoalData;
  transactions: TransactionsData;
  recommendations: RecommendationsData;
  disclaimer: string;
}

export interface ProfileHighlight {
  icon: IconName;
  label: string;
  value: number;
  note: string;
}

export interface EmptyDashboard {
  state: "vazio";
  greeting: string;
  profileHighlights: ProfileHighlight[];
  disclaimer: string;
}

export type DashboardData = PopulatedDashboard | EmptyDashboard;

// Dashboard com dados reais (GET /imports e /imports/{id}/transactions): só o
// que pode ser calculado a partir dos lançamentos importados. Alertas,
// recorrências, objetivo e recomendações ainda não têm API.
export interface RealDashboard {
  state: "real";
  greeting: string;
  monthlyTotals: MonthlyTotals[];
  currentMonth: MonthKey;
  availablePeriods: PeriodKey[];
  periodNote?: string;
  evolution: EvolutionChart | EvolutionNotice;
  // Despesas do mês atual por categoria classificada (vazio sem a Gold).
  categories: CategorySpending[];
  // Há pelo menos um lançamento com categoria vinda da API.
  hasCategories: boolean;
  // Despesas do mês atual ainda sem categoria (fora do cartão de categorias).
  uncategorizedExpenses: number;
  transactions: TransactionsData;
  disclaimer: string;
}
