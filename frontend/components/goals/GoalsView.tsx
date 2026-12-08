"use client";

import { useEffect, useRef, useState } from "react";

import PageHeader from "@/components/layout/PageHeader";
import Button, { ButtonLink } from "@/components/ui/Button";
import DataNotice from "@/components/ui/DataNotice";
import SourceTag from "@/components/ui/SourceTag";
import StatePanel from "@/components/ui/StatePanel";
import { DisclaimerFooter, Skeleton } from "@/components/ui/primitives";
import { formatCurrency } from "@/lib/format";
import { statusOf, summarize } from "@/lib/goals";
import { demoProfileHref } from "@/lib/profile";
import { routes } from "@/lib/routes";
import type { GoalsDataset, GoalsState } from "@/mocks/goals/types";

import { AccumulationGoalCard, EstimateBadge, LimitGoalCard } from "./GoalCards";
import styles from "./goals.module.css";

type Status = "pronto" | "carregando" | "erro";

// Tempo simulado de resposta ao tentar carregar de novo.
const RETRY_DELAY = 900;

const SUBTITLE = "Acompanhe o progresso dos objetivos definidos no seu Perfil financeiro.";
const DISCLAIMER =
  "Dados demonstrativos para o protótipo acadêmico SML Challenge 2, consistentes com o Dashboard e o Perfil Financeiro (novembro/2026). Objetivos são editados no Perfil financeiro; projeções são estimativas e não constituem consultoria financeira.";

function LoadingGoal({ details }: { details: boolean }) {
  return (
    <div className={styles.goal} aria-hidden="true">
      <div className={styles.top}>
        <Skeleton width={32} height={32} radius={10} />
        <div className={styles.titleColumn}>
          <Skeleton width={110} height={10} />
          <Skeleton width={240} height={14} />
        </div>
      </div>
      <Skeleton width={200} height={30} radius={10} />
      <Skeleton width="100%" height={8} />
      {details && (
        <div className={styles.details}>
          <Skeleton width="100%" height={120} radius={10} />
          <Skeleton width="100%" height={120} radius={10} />
        </div>
      )}
    </div>
  );
}

// Objetivos (T15, RF22). Só acompanha: criar e editar objetivos é feito no
// Perfil financeiro (não há fluxo próprio documentado, C34).
export default function GoalsView({
  data,
  initialState,
}: {
  data: GoalsDataset;
  initialState: GoalsState;
}) {
  const [status, setStatus] = useState<Status>(
    initialState === "carregando" ? "carregando" : initialState === "erro" ? "erro" : "pronto",
  );
  const retryTimer = useRef<number | undefined>(undefined);
  useEffect(() => () => window.clearTimeout(retryTimer.current), []);

  function retry() {
    setStatus("carregando");
    window.clearTimeout(retryTimer.current);
    retryTimer.current = window.setTimeout(() => setStatus("pronto"), RETRY_DELAY);
  }

  const empty = status === "pronto" && data.goals.length === 0;
  const editButton = (
    <ButtonLink href={demoProfileHref(routes.perfilEditar)} icon="pencil">
      Editar objetivos no perfil
    </ButtonLink>
  );
  const header = (
    <PageHeader title="Objetivos" subtitle={SUBTITLE} actions={empty ? undefined : editButton} />
  );
  const footer = <DisclaimerFooter>{DISCLAIMER}</DisclaimerFooter>;

  if (status === "erro") {
    return (
      <>
        {header}
        <StatePanel
          icon="alert-triangle"
          tone="danger"
          role="alert"
          title="Não foi possível carregar seus objetivos"
          actions={<Button onClick={retry}>Tentar novamente</Button>}
        >
          Ocorreu um problema ao buscar os dados. Seus objetivos e transações importadas não foram
          alterados.
        </StatePanel>
        {footer}
      </>
    );
  }

  if (empty) {
    return (
      <>
        {header}
        <StatePanel
          icon="target"
          title="Você ainda não definiu objetivos"
          actions={<ButtonLink href={demoProfileHref(routes.perfilEditar)}>Definir objetivos no perfil</ButtonLink>}
        >
          Objetivos são definidos no Perfil financeiro. Depois de salvos, o progresso aparece aqui e
          é atualizado a cada importação de extrato.
        </StatePanel>
        {footer}
      </>
    );
  }

  if (status === "carregando") {
    return (
      <>
        {header}
        <section className={styles.totals} aria-busy="true" aria-label="Resumo dos objetivos">
          {Array.from({ length: 4 }, (_, index) => (
            <div key={index} className={styles.stat}>
              <Skeleton width={110} height={8} />
              <Skeleton width={84} height={14} />
            </div>
          ))}
        </section>
        <LoadingGoal details />
        <LoadingGoal details={false} />
        <p className={`t-caption ${styles.muted}`} role="status">
          Carregando objetivos…
        </p>
        {footer}
      </>
    );
  }

  const { monthsAvailable, monthsRequired } = data.history;
  const canProject = monthsAvailable >= monthsRequired;
  const summary = summarize(data.goals, canProject, data.referenceMonth);
  const stats = [
    { label: "Objetivos ativos", value: String(summary.active), className: "" },
    {
      label: "No prazo",
      value: summary.onTrack === null ? "—" : String(summary.onTrack),
      className: summary.onTrack === null ? "" : styles.positive,
    },
    { label: "Precisam de atenção", value: String(summary.attention), className: styles.danger },
    {
      label: "Reservado para o objetivo principal",
      value: formatCurrency(summary.reservedForPrincipal),
      className: styles.brand,
    },
  ];

  return (
    <>
      {header}

      {!canProject && (
        <DataNotice
          icon="clock"
          title="Histórico insuficiente para projeções"
          description={`Importe pelo menos ${monthsRequired} meses de extratos para estimar a data de conclusão dos objetivos. As metas informadas por você continuam visíveis.`}
          progress={{ current: monthsAvailable, total: monthsRequired, unit: "meses importados" }}
        />
      )}

      <section className={styles.totals} aria-label="Resumo dos objetivos">
        {stats.map((stat) => (
          <div key={stat.label} className={styles.stat}>
            <p className={`t-caption ${styles.secondary}`}>{stat.label}</p>
            <p className={`t-num-lg ${stat.className}`}>{stat.value}</p>
          </div>
        ))}
      </section>

      <div className={styles.legend}>
        <span className={`t-caption ${styles.muted}`}>Origem dos dados:</span>
        <span className={styles.legendItem}>
          <SourceTag source="manual" />
          <span className="t-caption">meta, prazo e limite</span>
        </span>
        <span className={styles.legendItem}>
          <SourceTag source="detected" />
          <span className="t-caption">aportes e gastos</span>
        </span>
        <span className={styles.legendItem}>
          <EstimateBadge />
          <span className="t-caption">projeções calculadas pela aplicação</span>
        </span>
      </div>

      {data.goals.map((goal) => {
        const goalStatus = statusOf(goal, canProject, data.referenceMonth);
        return goal.kind === "acumular" ? (
          <AccumulationGoalCard
            key={goal.id}
            goal={goal}
            status={goalStatus}
            canProject={canProject}
            referenceMonth={data.referenceMonth}
            monthsRequired={monthsRequired}
            monthsAvailable={monthsAvailable}
          />
        ) : (
          <LimitGoalCard
            key={goal.id}
            goal={goal}
            status={goalStatus}
            referenceMonth={data.referenceMonth}
            monthsRequired={monthsRequired}
          />
        );
      })}

      {footer}
    </>
  );
}
