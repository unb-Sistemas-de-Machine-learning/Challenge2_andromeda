"use client";

import { useState } from "react";

import { usePendingAlertsCount } from "@/components/alerts/AlertsProvider";
import { DisclaimerFooter } from "@/components/ui/primitives";
import {
  addMonths,
  alertsInWindow,
  categoriesForWindow,
  monthLabel,
  monthName,
  periodWindow,
  summarizePeriod,
} from "@/lib/dashboard";
import type { PeriodKey, PopulatedDashboard } from "@/mocks/dashboard/types";

import AlertsCard from "./AlertsCard";
import CategorySpendingCard from "./CategorySpendingCard";
import KpiCard from "./KpiCard";
import MainGoalCard from "./MainGoalCard";
import PeriodFilter, { type CustomRange } from "./PeriodFilter";
import RecentTransactionsCard, { TRANSACTIONS_ANCHOR } from "./RecentTransactionsCard";
import RecommendationsCard from "./RecommendationsCard";
import RecommendationsSummary from "./RecommendationsSummary";
import RecurringCard from "./RecurringCard";
import SpendingEvolutionCard from "./SpendingEvolutionCard";
import styles from "./dashboard.module.css";

// Dashboard com dados (estados "preenchido" e "histórico insuficiente").
// Período e filtro de categoria são estado local: nada é enviado à API.
export default function DashboardView({ data }: { data: PopulatedDashboard }) {
  const months = data.monthlyTotals.map((item) => item.month);
  const [period, setPeriod] = useState<PeriodKey>("mes");
  const [custom, setCustom] = useState<CustomRange>({
    from: months[Math.max(0, months.length - 3)],
    to: data.currentMonth,
  });
  const [categoryFilter, setCategoryFilter] = useState<string | null>(null);
  // Contador da Central de alertas: cai quando um alerta é tratado em T13.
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

      <RecommendationsSummary summary={data.recommendationsSummary} />

      <div className={styles.rowWide}>
        <SpendingEvolutionCard
          evolution={data.evolution}
          monthlyTotals={data.monthlyTotals}
        />
        <AlertsCard
          items={alertsInWindow(data.alerts.items, selectedMonths)}
          pendingCount={pendingAlerts}
          pendingAnalyses={data.alerts.pendingAnalyses}
        />
      </div>

      <div className={styles.rowThree}>
        <CategorySpendingCard
          items={categories.items}
          partialNote={
            categories.partial && evolution
              ? `detalhamento desde ${monthLabel(evolution.months[0])}`
              : undefined
          }
          selected={categoryFilter}
          onSelect={selectCategory}
        />
        <RecurringCard data={data.recurring} monthExpenses={currentExpenses} />
        <MainGoalCard goal={data.goal} />
      </div>

      <div className={styles.rowWide}>
        <RecentTransactionsCard
          data={data.transactions}
          categories={data.categories.map((item) => item.name)}
          categoryFilter={categoryFilter}
          onClearFilter={() => setCategoryFilter(null)}
        />
        <RecommendationsCard data={data.recommendations} />
      </div>

      <DisclaimerFooter>{data.disclaimer}</DisclaimerFooter>
    </>
  );
}
