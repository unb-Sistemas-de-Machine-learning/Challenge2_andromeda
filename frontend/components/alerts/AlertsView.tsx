"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import PageHeader from "@/components/layout/PageHeader";
import Button, { ButtonLink } from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import DataNotice from "@/components/ui/DataNotice";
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
  withResolutions,
  type StatusFilter,
  type TypeFilter,
} from "@/lib/alerts";
import { monthName } from "@/lib/dashboard";
import { routes } from "@/lib/routes";
import { DEMO_TODAY, villaAlert } from "@/mocks/alerts/marina";
import type {
  AlertResolution,
  AlertsDataset,
  AlertsState,
  FinancialAlert,
} from "@/mocks/alerts/types";

import AlertDetailCard from "./AlertDetailCard";
import { useAlertsStore } from "./AlertsProvider";
import styles from "./alerts.module.css";

type Status = "pronto" | "carregando" | "erro";

// Tempo simulado de resposta ao tentar carregar de novo.
const RETRY_DELAY = 900;
const LOADING_CARDS = 3;

const SUBTITLE =
  "Possíveis anomalias encontradas nos seus gastos, com o motivo e o método de cada alerta. Alertas indicam situações para conferir, não fraudes.";
const DISCLAIMER =
  "Dados demonstrativos para o protótipo acadêmico SML Challenge 2. Alertas indicam possíveis anomalias, não fraudes. Marcar como “esperado” ou “resolvido” tira o alerta da contagem de pendentes do Dashboard.";

const DESTINATION = { esperado: "Esperados", resolvido: "Resolvidos" } as const;

// Central de alertas (T13). Marcar como esperado/resolvido fica no estado da
// sessão (AlertsProvider): a sidebar e o Dashboard acompanham o contador.
export default function AlertsView({
  data,
  datasetKey,
  initialState,
}: {
  data: AlertsDataset;
  datasetKey: string;
  initialState: AlertsState;
}) {
  const { resolutions, resolve } = useAlertsStore();
  const [status, setStatus] = useState<Status>(
    initialState === "carregando" ? "carregando" : initialState === "erro" ? "erro" : "pronto",
  );
  const [statusFilter, setStatusFilter] = useState<StatusFilter>(
    initialState === "resolvidos" ? "resolvidos" : "pendentes",
  );
  const [typeFilter, setTypeFilter] = useState<TypeFilter>("todos");
  // "esperado" abre a tela logo depois de marcar o gasto do Restaurante Villa.
  const startExpected = initialState === "esperado";
  const [toast, setToast] = useState<{ title: string; description: string } | null>(() =>
    startExpected ? handledToast(villaAlert, { status: "esperado" }) : null,
  );
  const retryTimer = useRef<number | undefined>(undefined);

  useEffect(() => () => window.clearTimeout(retryTimer.current), []);
  useEffect(() => {
    if (startExpected) {
      resolve(datasetKey, villaAlert.id, { status: "esperado", date: DEMO_TODAY });
    }
  }, [startExpected, datasetKey, resolve]);

  const closeToast = useCallback(() => setToast(null), []);

  const sessionResolutions = {
    ...(startExpected
      ? { [villaAlert.id]: { status: "esperado", date: DEMO_TODAY } as AlertResolution }
      : {}),
    ...resolutions[datasetKey],
  };
  const alerts = withResolutions(data.alerts, sessionResolutions);
  const pending = pendingCount(alerts);
  const levels = countsByLevel(alerts);
  const visible = visibleAlerts(alerts, statusFilter, typeFilter);
  const insufficient = data.history.monthsAvailable < data.history.monthsRequired;
  const loading = status === "carregando";

  function retry() {
    setStatus("carregando");
    window.clearTimeout(retryTimer.current);
    retryTimer.current = window.setTimeout(() => setStatus("pronto"), RETRY_DELAY);
  }

  function handle(alert: FinancialAlert, resolution: Omit<AlertResolution, "date">) {
    resolve(datasetKey, alert.id, { ...resolution, date: DEMO_TODAY });
    setToast(handledToast(alert, resolution));
  }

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

  const reference = `${monthName(data.referenceMonth)}/${data.referenceMonth.slice(0, 4)}`;

  return (
    <>
      <PageHeader
        title="Central de alertas"
        subtitle={SUBTITLE}
        actions={
          <ButtonLink href={routes.importar} variant="primary" icon="upload">
            Importar dados
          </ButtonLink>
        }
      />

      {status !== "erro" && statusFilter === "pendentes" && (
        <section className={styles.totals} aria-label="Alertas pendentes por nível" aria-busy={loading}>
          {stats.map((stat) => (
            <div key={stat.label} className={styles.stat}>
              <p className={`t-caption ${styles.statLabel}`}>{stat.label}</p>
              {loading ? (
                <Skeleton width={40} height={22} />
              ) : (
                <p className={`t-num-lg ${stat.tone ? styles[`level-${stat.tone}`] : ""}`}>
                  {stat.value}
                </p>
              )}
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
            <span className={`t-label ${styles.filterLabel}`}>Status</span>
            <SegmentedControl
              label="Status dos alertas"
              options={statusOptions}
              value={statusFilter}
              onChange={setStatusFilter}
            />
          </div>
          <SelectField
            id="filtro-tipo-alerta"
            label="Tipo de alerta"
            className={styles.typeFilter}
            options={typeOptions()}
            value={typeFilter}
            onChange={(event) => setTypeFilter(event.target.value as TypeFilter)}
          />
          <p className={`t-small-strong ${styles.period}`}>
            <Icon name="calendar" size={16} />
            {periodLabel(alerts, statusFilter, data.referenceMonth)}
          </p>
        </div>
        <p className={`t-caption ${styles.muted}`}>{orderNote(statusFilter)}</p>
      </Card>

      <div className={styles.list}>
        {status === "erro" && (
          <Card>
            <StatePanel
              icon="alert-triangle"
              tone="danger"
              role="alert"
              title="Não foi possível carregar os alertas"
              actions={<Button onClick={retry}>Tentar novamente</Button>}
            >
              Ocorreu um problema ao buscar seus alertas. Verifique sua conexão e tente novamente em
              alguns instantes.
            </StatePanel>
          </Card>
        )}

        {loading &&
          Array.from({ length: LOADING_CARDS }, (_, index) => (
            <Skeleton key={index} width="100%" height={200} radius={14} />
          ))}

        {status === "pronto" && insufficient && (
          <DataNotice
            icon="clock"
            title="Alguns alertas precisam de mais histórico"
            description={`Gasto acima do habitual, compra incomum e mudança de hábito comparam seus gastos com meses anteriores e começam a funcionar com ${data.history.monthsRequired} meses de extratos (mínimo provisório). A verificação de possíveis cobranças duplicadas já está ativa.`}
            progress={{
              current: data.history.monthsAvailable,
              total: data.history.monthsRequired,
              unit: "meses",
            }}
            action={{ label: "Importar meses anteriores", href: routes.importar }}
          />
        )}

        {status === "pronto" &&
          visible.map((alert) => (
            <AlertDetailCard
              key={alert.id}
              alert={alert}
              onExpected={() => handle(alert, { status: "esperado" })}
              onResolve={() => handle(alert, { status: "resolvido" })}
              onNotDuplicate={() => handle(alert, { status: "resolvido", reason: "nao-duplicada" })}
            />
          ))}

        {status === "pronto" && visible.length === 0 && (
          <Card>
            {typeFilter !== "todos" ? (
              <StatePanel
                icon="search"
                title="Nenhum alerta deste tipo"
                actions={<Button onClick={() => setTypeFilter("todos")}>Ver todos os tipos</Button>}
              >
                Não há alertas desse tipo com o status selecionado. Escolha outro tipo ou veja todos.
              </StatePanel>
            ) : statusFilter === "pendentes" ? (
              <StatePanel
                icon="check-circle"
                title="Nenhum alerta pendente"
                actions={
                  <Button onClick={() => setStatusFilter("resolvidos")}>
                    Ver alertas resolvidos
                  </Button>
                }
              >
                Tudo certo em {reference}. Quando um gasto fugir do seu padrão, o alerta aparece aqui
                com o motivo e o método da detecção.
              </StatePanel>
            ) : (
              <StatePanel icon="search" title={`Nenhum alerta em ${statusOptions.find((option) => option.value === statusFilter)?.label}`}>
                Os alertas que você marcar como esperados ou resolvidos aparecem aqui.
              </StatePanel>
            )}
          </Card>
        )}
      </div>

      <DisclaimerFooter>{DISCLAIMER}</DisclaimerFooter>

      {toast && <Toast title={toast.title} description={toast.description} onClose={closeToast} />}
    </>
  );
}

// Toast de sucesso (Figma 117:809): o alerta sai dos pendentes.
function handledToast(alert: FinancialAlert, resolution: Omit<AlertResolution, "date">) {
  return {
    title:
      resolution.reason === "nao-duplicada"
        ? "Marcado como não duplicada"
        : `Alerta marcado como ${resolution.status}`,
    description: `“${alertName(alert)}” saiu da contagem de pendentes e está em ${
      DESTINATION[resolution.status]
    }.`,
  };
}
