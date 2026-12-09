"use client";

import { useState } from "react";

import {
  useAlertsStore,
  usePendingAlertsCount,
} from "@/components/alerts/AlertsProvider";
import { alertName } from "@/lib/alerts";
import { DisclaimerFooter } from "@/components/ui/primitives";
import { formatCurrency } from "@/lib/format";
import {
  addMonths,
  alertsInWindow,
  categoriesForWindow,
  monthLabel,
  monthName,
  periodWindow,
  summarizePeriod,
} from "@/lib/dashboard";
import { routes } from "@/lib/routes";
import type {
  AlertItem,
  Notice,
  PeriodKey,
  PopulatedDashboard,
  RealDashboard,
} from "@/mocks/dashboard/types";

import AlertsCard from "./AlertsCard";
import CategorySpendingCard from "./CategorySpendingCard";
import KpiCard from "./KpiCard";
import MainGoalCard from "./MainGoalCard";
import PeriodFilter, { type CustomRange } from "./PeriodFilter";
import RecentTransactionsCard, { TRANSACTIONS_ANCHOR } from "./RecentTransactionsCard";
import RecommendationsCard from "./RecommendationsCard";
import RecommendationsSummary, { RECOMMENDATIONS_ANCHOR } from "./RecommendationsSummary";
import RecurringCard from "./RecurringCard";
import SpendingEvolutionCard from "./SpendingEvolutionCard";
import UnavailableCard from "./UnavailableCard";
import styles from "./dashboard.module.css";

// Avisos dos cartões sem API no modo real (sem números demonstrativos).
const UNAVAILABLE: Record<
  "categories" | "alerts" | "recurring" | "goal" | "recommendations",
  Notice
> = {
  categories: {
    icon: "pie-chart",
    title: "Categorias aguardando classificação",
    description:
      "Suas transações foram importadas, mas a classificação automática por categoria ainda não foi executada. Os gastos por categoria aparecem aqui quando ela estiver ativa.",
    action: { label: "Ver transações", href: routes.transacoes },
  },
  alerts: {
    icon: "bell",
    title: "Alertas ainda não disponíveis",
    description:
      "A detecção de gastos acima do habitual e de possíveis cobranças duplicadas ainda não está conectada aos seus extratos.",
  },
  recurring: {
    icon: "repeat",
    title: "Detecção de recorrências em breve",
    description:
      "Assinaturas e despesas fixas serão identificadas automaticamente quando a mesma cobrança se repetir nos seus extratos.",
  },
  goal: {
    icon: "target",
    title: "Objetivos ainda não integrados",
    description:
      "O cadastro de objetivos ainda não está disponível. Quando estiver, o progresso do seu objetivo principal aparece aqui.",
  },
  recommendations: {
    icon: "lightbulb",
    title: "Recomendações em breve",
    description:
      "As sugestões de economia e planejamento dependem da classificação das transações e do seu histórico, que ainda estão sendo preparados.",
  },
};

// Dashboard com dados: estados demonstrativos "preenchido" e "histórico
// insuficiente" ou dados reais dos extratos (state "real").
// Período e filtro de categoria são estado local: nada é enviado à API.
export default function DashboardView({ data }: { data: PopulatedDashboard | RealDashboard }) {
  const { realAlerts } = useAlertsStore();
  const real = data.state === "real";

  const realAlertItems: AlertItem[] = realAlerts.map((alert) => ({
    id: alert.id,
    level: alert.level,
    title: alertName(alert),
    description: alert.description,
    method: alert.method,
    date: alert.date,
  }));

  const months = data.monthlyTotals.map((item) => item.month);
  const [period, setPeriod] = useState<PeriodKey>("mes");
  const [custom, setCustom] = useState<CustomRange>({
    from: months[Math.max(0, months.length - 3)],
    to: data.currentMonth,
  });
  const [categoryFilter, setCategoryFilter] = useState<string | null>(null);
  // Contador da Central de alertas (demonstrativa): cai quando um alerta é
  // tratado em T13. No modo real não há alertas.
  const pendingAlerts = usePendingAlertsCount(data.state);

  const selectedMonths = periodWindow(period, data.currentMonth, custom);
  const summary = summarizePeriod(data.monthlyTotals, selectedMonths);
  const single = selectedMonths.length === 1;
  const previousMonth = addMonths(selectedMonths[0], -1);
  const previousLabel = single
    ? `${monthName(previousMonth)}/${previousMonth.slice(0, 4)}`
    : `${monthLabel(addMonths(selectedMonths[0], -selectedMonths.length))} – ${monthLabel(previousMonth)}`;
  const comparison = summary.previous
    ? `comparado com ${previousLabel}`
    : (data.periodNote ?? "sem período anterior completo para comparar");
  const emptyComparison = single
    ? "Sem mês anterior para comparar"
    : "Sem período anterior para comparar";

  const evolution = data.evolution.kind === "chart" ? data.evolution : null;
  const categories = categoriesForWindow(
    selectedMonths,
    data.currentMonth,
    data.categories,
    evolution,
  );
  const currentExpenses =
    data.monthlyTotals.find((item) => item.month === data.currentMonth)?.expenses ?? 0;

  function selectCategory(category: string | null) {
    setCategoryFilter(category);
    if (category) {
      document
        .getElementById(TRANSACTIONS_ANCHOR)
        ?.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }

  return (
    <>
      <PeriodFilter
        value={period}
        onChange={setPeriod}
        available={data.availablePeriods}
        months={months}
        custom={custom}
        onCustomChange={setCustom}
        window={selectedMonths}
        comparison={comparison}
      />

      <div className={styles.kpis}>
        <KpiCard
          label="Receitas"
          icon="trending-up"
          value={summary.current.income}
          previous={summary.previous?.income ?? null}
          previousLabel={summary.previousLabel}
          higherIsBetter
          emptyComparison={emptyComparison}
        />
        <KpiCard
          label="Despesas"
          icon="pie-chart"
          value={summary.current.expenses}
          previous={summary.previous?.expenses ?? null}
          previousLabel={summary.previousLabel}
          higherIsBetter={false}
          emptyComparison={emptyComparison}
        />
        <KpiCard
          label="Saldo estimado (receitas − despesas)"
          icon="wallet"
          value={summary.current.balance}
          previous={summary.previous?.balance ?? null}
          previousLabel={summary.previousLabel}
          higherIsBetter
          emptyComparison={emptyComparison}
          brand
        />
      </div>

      <RecommendationsSummary
        summary={
          real
            ? {
                subtitle: "Ainda não disponíveis",
                items: [],
                pendingNote:
                  "Sugestões de economia e planejamento aparecem quando houver histórico classificado.",
              }
            : data.recommendationsSummary
        }
      />

      <div className={styles.rowWide}>
        <SpendingEvolutionCard
          evolution={data.evolution}
          monthlyTotals={data.monthlyTotals}
        />
        {real ? (
          <AlertsCard
            items={alertsInWindow(realAlertItems, selectedMonths)}
            pendingCount={pendingAlerts}
            href={routes.alertas}
          />
        ) : (
          <AlertsCard
            items={alertsInWindow(data.alerts.items, selectedMonths)}
            pendingCount={pendingAlerts}
            pendingAnalyses={data.alerts.pendingAnalyses}
          />
        )}
      </div>

      <div className={styles.rowThree}>
        {real && !data.hasCategories ? (
          <UnavailableCard
            title="Gastos por categoria"
            subtitle={`${formatCurrency(currentExpenses)} em despesas no mês`}
            notice={UNAVAILABLE.categories}
          />
        ) : (
          <CategorySpendingCard
            items={categories.items}
            partialNote={
              categories.partial && evolution
                ? `detalhamento desde ${monthLabel(evolution.months[0])}`
                : real &&
                    selectedMonths.length === 1 &&
                    selectedMonths[0] === data.currentMonth &&
                    data.uncategorizedExpenses > 0
                  ? `${formatCurrency(data.uncategorizedExpenses)} aguardando classificação`
                  : undefined
            }
            selected={categoryFilter}
            onSelect={selectCategory}
            demo={!real}
          />
        )}
        {real ? (
          <>
            <UnavailableCard
              title="Recorrentes e assinaturas"
              subtitle="Identificadas pela frequência e valor"
              notice={UNAVAILABLE.recurring}
            />
            <UnavailableCard
              title="Objetivo principal"
              subtitle="Progresso e aportes"
              notice={UNAVAILABLE.goal}
            />
          </>
        ) : (
          <>
            <RecurringCard data={data.recurring} monthExpenses={currentExpenses} />
            <MainGoalCard goal={data.goal} />
          </>
        )}
      </div>

      <div className={styles.rowWide}>
        <RecentTransactionsCard
          data={data.transactions}
          categories={data.categories.map((item) => item.name)}
          categoryFilter={categoryFilter}
          onClearFilter={() => setCategoryFilter(null)}
        />
        {real ? (
          <UnavailableCard
            id={RECOMMENDATIONS_ANCHOR}
            className={styles.recommendationsCard}
            title="Recomendações"
            subtitle="Com base no seu histórico e perfil"
            notice={UNAVAILABLE.recommendations}
          />
        ) : (
          <RecommendationsCard data={data.recommendations} />
        )}
      </div>

      <DisclaimerFooter>{data.disclaimer}</DisclaimerFooter>
    </>
  );
}
