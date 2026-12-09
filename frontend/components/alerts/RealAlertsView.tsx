"use client";

import { useState } from "react";

import PageHeader from "@/components/layout/PageHeader";
import Button, { ButtonLink } from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import Icon from "@/components/ui/Icon";
import StatePanel from "@/components/ui/StatePanel";
import Toast from "@/components/ui/Toast";
import { SelectField } from "@/components/ui/forms";
import { DisclaimerFooter, SegmentedControl, Skeleton } from "@/components/ui/primitives";
import {
  LEVELS,
  LEVEL_META,
  alertName,
  countsByLevel,
  orderNote,
  pendingCount,
  periodLabel,
  typeOptions,
  visibleAlerts,
  type StatusFilter,
  type TypeFilter,
} from "@/lib/alerts";
import { monthName } from "@/lib/dashboard";
import type { MonthKey } from "@/mocks/dashboard/types";

import AlertDetailCard from "./AlertDetailCard";
import { useAlertsStore } from "./AlertsProvider";
import styles from "./alerts.module.css";

const SUBTITLE =
  "Possíveis anomalias encontradas nos seus gastos, com o motivo e o método de cada alerta. Alertas indicam situações para conferir, não fraudes.";

const DISCLAIMER =
  "Os alertas são calculados a partir das transações dos seus extratos. Indicam possíveis anomalias, não fraudes. Marcar como esperado ou resolvido retira o alerta da contagem de pendentes.";

const LOADING_CARDS = 3;

export default function RealAlertsView() {
  const {
    realAlerts,
    realAlertsStatus,
    realAlertsError,
    refreshRealAlerts,
    detectRealAlerts,
    updateRealAlertStatus,
  } = useAlertsStore();

  const [statusFilter, setStatusFilter] =
    useState<StatusFilter>("pendentes");
  const [typeFilter, setTypeFilter] = useState<TypeFilter>("todos");

  const [detecting, setDetecting] = useState(false);
  const [updating, setUpdating] = useState(false);
  const [historyInsufficient, setHistoryInsufficient] = useState(false);

  const [toast, setToast] = useState<{
    title: string;
    description: string;
  } | null>(null);

  const loading = realAlertsStatus === "loading";
  const ready = realAlertsStatus === "ready";

  const today = new Date();
  const currentMonth =
    `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, "0")}` as MonthKey;

  const referenceMonth = (
    realAlerts[0]?.date.slice(0, 7) ?? currentMonth
  ) as MonthKey;

  const reference = `${monthName(referenceMonth)}/${referenceMonth.slice(0, 4)}`;

  const pending = pendingCount(realAlerts);
  const levels = countsByLevel(realAlerts);
  const visible = visibleAlerts(realAlerts, statusFilter, typeFilter);

  const statusOptions: { value: StatusFilter; label: string }[] = [
    { value: "pendentes", label: `Pendentes (${pending})` },
    { value: "esperados", label: "Esperados" },
    { value: "resolvidos", label: "Resolvidos" },
    { value: "todos", label: "Todos" },
  ];

  const stats = [
    { label: "Alertas pendentes", value: pending, tone: null },
    ...LEVELS.map((level) => ({
      label: LEVEL_META[level].label,
      value: levels[level],
      tone: LEVEL_META[level].tone,
    })),
  ];

  async function runDetection() {
    if (detecting) return;

    setDetecting(true);
    setToast(null);

    try {
      const result = await detectRealAlerts();

      setHistoryInsufficient(result.insufficient_history);

      setToast({
        title: "Análise concluída",
        description:
          `${result.transactions_analyzed} transações analisadas. ` +
          `${result.alerts_created} novos alertas identificados.`,
      });
    } catch (error) {
      setToast({
        title: "Não foi possível analisar os extratos",
        description:
          error instanceof Error
            ? error.message
            : "Verifique a conexão e tente novamente.",
      });
    } finally {
      setDetecting(false);
    }
  }

  async function handleAlert(
    alert: (typeof realAlerts)[number],
    status: "expected" | "resolved",
  ) {
    if (updating) return;

    setUpdating(true);
    setToast(null);

    try {
      await updateRealAlertStatus(alert.id, status);

      setToast({
        title:
          status === "expected"
            ? "Alerta marcado como esperado"
            : "Alerta marcado como resolvido",
        description: `${alertName(alert)} teve seu status atualizado.`,
      });
    } catch (error) {
      setToast({
        title: "Não foi possível atualizar o alerta",
        description:
          error instanceof Error
            ? error.message
            : "Verifique a conexão e tente novamente.",
      });
    } finally {
      setUpdating(false);
    }
  }

  return (
    <>
      <PageHeader
        title="Central de alertas"
        subtitle={SUBTITLE}
        actions={
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <Button
              variant="primary"
              disabled={detecting || loading}
              onClick={() => void runDetection()}
            >
              {detecting ? "Analisando..." : "Analisar extratos"}
            </Button>

            <ButtonLink
              href="/importar"
              variant="secondary"
              icon="upload"
            >
              Importar dados
            </ButtonLink>
          </div>
        }
      />

      {ready && statusFilter === "pendentes" && (
        <section
          className={styles.totals}
          aria-label="Alertas pendentes por nível"
        >
          {stats.map((stat) => (
            <div key={stat.label} className={styles.stat}>
              <p className={`t-caption ${styles.statLabel}`}>
                {stat.label}
              </p>

              <p
                className={`t-num-lg ${
                  stat.tone ? styles[`level-${stat.tone}`] : ""
                }`}
              >
                {stat.value}
              </p>
            </div>
          ))}
        </section>
      )}

      <Card className={styles.filtersCard} labelledBy="filtros-alertas">
        <h2 id="filtros-alertas" className="sr-only">
          Filtros
        </h2>

        <div className={styles.filtersRow}>
          <div className={styles.statusFilter}>
            <span className={`t-label ${styles.filterLabel}`}>
              Status
            </span>

            <SegmentedControl
              label="Status dos alertas"
              options={statusOptions}
              value={statusFilter}
              onChange={setStatusFilter}
            />
          </div>

          <SelectField
            id="filtro-tipo-alerta-real"
            label="Tipo de alerta"
            className={styles.typeFilter}
            options={typeOptions()}
            value={typeFilter}
            onChange={(event) =>
              setTypeFilter(event.target.value as TypeFilter)
            }
          />

          <p className={`t-small-strong ${styles.period}`}>
            <Icon name="calendar" size={16} />
            {periodLabel(realAlerts, statusFilter, referenceMonth)}
          </p>
        </div>

        <p className={`t-caption ${styles.muted}`}>
          {orderNote(statusFilter)}
        </p>
      </Card>

      <div className={styles.list}>
        {loading &&
          Array.from({ length: LOADING_CARDS }, (_, index) => (
            <Skeleton
              key={index}
              width="100%"
              height={200}
              radius={14}
            />
          ))}

        {realAlertsStatus === "error" && (
          <Card>
            <StatePanel
              icon="alert-triangle"
              tone="danger"
              role="alert"
              title="Não foi possível carregar os alertas"
              actions={
                <Button
                  onClick={() =>
                    void refreshRealAlerts().catch(() => undefined)
                  }
                >
                  Tentar novamente
                </Button>
              }
            >
              {realAlertsError ??
                "Verifique sua conexão e tente novamente."}
            </StatePanel>
          </Card>
        )}

        {ready && historyInsufficient && (
          <Card>
            <StatePanel
              icon="clock"
              title="Histórico ainda limitado"
            >
              Ainda não há observações suficientes de estabelecimentos
              recorrentes para avaliar gastos incomuns com confiança.
              A verificação de possíveis cobranças duplicadas continua ativa.
            </StatePanel>
          </Card>
        )}

        {ready &&
          visible.map((alert) => (
            <AlertDetailCard
              key={alert.id}
              alert={alert}
              onExpected={() =>
                void handleAlert(alert, "expected")
              }
              onResolve={() =>
                void handleAlert(alert, "resolved")
              }
              onNotDuplicate={() =>
                void handleAlert(alert, "resolved")
              }
            />
          ))}

        {ready && visible.length === 0 && (
          <Card>
            {typeFilter !== "todos" ? (
              <StatePanel
                icon="search"
                title="Nenhum alerta deste tipo"
                actions={
                  <Button onClick={() => setTypeFilter("todos")}>
                    Ver todos os tipos
                  </Button>
                }
              >
                Não há alertas desse tipo com o status selecionado.
              </StatePanel>
            ) : statusFilter === "pendentes" ? (
              <StatePanel
                icon="check-circle"
                title="Nenhum alerta pendente"
                actions={
                  <Button
                    onClick={() => setStatusFilter("resolvidos")}
                  >
                    Ver alertas resolvidos
                  </Button>
                }
              >
                {realAlerts.length === 0
                  ? `Nenhum alerta foi registrado em ${reference}. Execute a análise dos extratos para procurar possíveis anomalias.`
                  : `Não há alertas pendentes em ${reference}.`}
              </StatePanel>
            ) : (
              <StatePanel
                icon="search"
                title="Nenhum alerta neste filtro"
              >
                Os alertas que correspondem ao status selecionado
                aparecerão aqui.
              </StatePanel>
            )}
          </Card>
        )}
      </div>

      <DisclaimerFooter>{DISCLAIMER}</DisclaimerFooter>

      {toast && (
        <Toast
          title={toast.title}
          description={toast.description}
          onClose={() => setToast(null)}
        />
      )}
    </>
  );
}
