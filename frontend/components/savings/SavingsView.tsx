"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import PageHeader from "@/components/layout/PageHeader";
import Button, { ButtonLink } from "@/components/ui/Button";
import Card, { CardHeader } from "@/components/ui/Card";
import DataNotice from "@/components/ui/DataNotice";
import StatePanel from "@/components/ui/StatePanel";
import Toast from "@/components/ui/Toast";
import { DisclaimerFooter, Skeleton } from "@/components/ui/primitives";
import { monthName } from "@/lib/dashboard";
import { formatCurrency } from "@/lib/format";
import { routes } from "@/lib/routes";
import {
  balanceLabel,
  goalProgress,
  rankOpportunities,
  totalImpact,
  type Scenario,
} from "@/lib/savings";
import type { Feedback, SavingsDataset, SavingsState } from "@/mocks/savings/types";

import {
  AllocationCard,
  EstimateBadge,
  OpportunityRow,
  RecommendationCard,
  SimulationCard,
} from "./SavingsCards";
import styles from "./savings.module.css";

type Status = "pronto" | "carregando" | "erro";

// Tempo simulado de resposta ao tentar carregar de novo.
const RETRY_DELAY = 900;

const SUBTITLE =
  "Onde você pode economizar, quanto isso representaria e sugestões de planejamento, com base no seu histórico e perfil. Valores são estimativas.";
const DISCLAIMER =
  "Dados demonstrativos para o protótipo acadêmico SML Challenge 2, consistentes com o Dashboard e o Perfil Financeiro (novembro/2026). Economias, simulações e alocações são estimativas e não constituem consultoria financeira.";
const OPPORTUNITIES_SUBTITLE =
  "Ordenadas pelo maior impacto estimado · consideram despesas recorrentes, categorias com aumento e seus objetivos";

// Recomendação ocultada no estado "Feedback registrado" (Figma 120:595).
const HIDDEN_ON_FEEDBACK = "reserva";

// Economia (T14). Simulação e feedback são estado local: nada vai para a API.
export default function SavingsView({
  data,
  initialState,
}: {
  data: SavingsDataset;
  initialState: SavingsState;
}) {
  const startFeedback = initialState === "feedback";
  const [status, setStatus] = useState<Status>(
    initialState === "carregando" ? "carregando" : initialState === "erro" ? "erro" : "pronto",
  );
  const [selected, setSelected] = useState(data.defaultSimulation);
  const [scenario, setScenario] = useState<Scenario>(0.2);
  const [feedback, setFeedback] = useState<Record<string, Feedback>>(() => {
    const initial: Record<string, Feedback> = {};
    if (startFeedback) initial[HIDDEN_ON_FEEDBACK] = "nao-util";
    return initial;
  });
  const [toast, setToast] = useState<{ title: string; description: string } | null>(() => {
    const hidden = data.recommendations.find((item) => item.id === HIDDEN_ON_FEEDBACK);
    return startFeedback && hidden ? hiddenToast(hidden.title) : null;
  });
  const retryTimer = useRef<number | undefined>(undefined);

  useEffect(() => () => window.clearTimeout(retryTimer.current), []);
  const closeToast = useCallback(() => setToast(null), []);

  function retry() {
    setStatus("carregando");
    window.clearTimeout(retryTimer.current);
    retryTimer.current = window.setTimeout(() => setStatus("pronto"), RETRY_DELAY);
  }

  function toggle(id: string) {
    setSelected((current) =>
      current.includes(id) ? current.filter((item) => item !== id) : [...current, id],
    );
  }

  // "Não útil" oculta a recomendação (Figma 120:595; equivalência com descartar
  // ainda em aberto, C31). "Útil" e "Já faço" só registram o retorno.
  function giveFeedback(id: string, title: string, value: Feedback) {
    setFeedback((current) => ({ ...current, [id]: value }));
    setToast(
      value === "nao-util"
        ? hiddenToast(title)
        : {
            title: "Feedback registrado",
            description: "Obrigado! Seu retorno ajuda a priorizar as próximas sugestões.",
          },
    );
  }

  const header = (
    <PageHeader
      title="Economia"
      subtitle={SUBTITLE}
      actions={
        <ButtonLink href={routes.importar} variant="primary" icon="upload">
          Importar dados
        </ButtonLink>
      }
    />
  );
  const footer = <DisclaimerFooter>{DISCLAIMER}</DisclaimerFooter>;

  if (status === "erro") {
    return (
      <>
        {header}
        <Card>
          <StatePanel
            icon="alert-triangle"
            tone="danger"
            role="alert"
            title="Não foi possível carregar as análises de economia"
            actions={<Button onClick={retry}>Tentar novamente</Button>}
          >
            Ocorreu um problema ao buscar oportunidades, simulações e recomendações. Verifique sua
            conexão e tente novamente em alguns instantes.
          </StatePanel>
        </Card>
        {footer}
      </>
    );
  }

  const loading = status === "carregando";
  const { monthsAvailable, monthsRequired } = data.history;

  // Histórico insuficiente (C32: mínimo provisório de 2 meses).
  if (!loading && monthsAvailable < monthsRequired) {
    return (
      <>
        {header}
        <Card labelledBy="oportunidades">
          <CardHeader
            id="oportunidades"
            title="Oportunidades de economia"
            subtitle={OPPORTUNITIES_SUBTITLE}
            aside={<EstimateBadge />}
          />
          <DataNotice
            icon="clock"
            title="Precisamos de mais meses para sugerir economias"
            description={`Oportunidades, simulações e recomendações comparam seus gastos com meses anteriores e ficam disponíveis com ${monthsRequired} meses de extratos (mínimo provisório). Até lá, seu planejamento usa os dados informados no Perfil financeiro.`}
            progress={{ current: monthsAvailable, total: monthsRequired, unit: "meses" }}
            action={{ label: "Importar meses anteriores", href: routes.importar }}
          />
        </Card>
        {footer}
      </>
    );
  }

  const rate = data.referenceReduction;
  const ranked = rankOpportunities(data.opportunities, rate);
  const possible = totalImpact(data.opportunities, rate);
  const visibleRecommendations = data.recommendations.filter(
    (item) => feedback[item.id] !== "nao-util",
  );
  const hiddenCount = data.recommendations.length - visibleRecommendations.length;
  const reference = `${monthName(data.referenceMonth)}/${data.referenceMonth.slice(0, 4)}`;

  const stats = [
    {
      label: "Saldo médio · últimos 3 meses",
      value: balanceLabel(data.averageBalance),
      className: data.averageBalance < 0 ? styles.negative : "",
    },
    { label: "Oportunidades encontradas", value: String(ranked.length), className: "" },
    {
      label: "Economia possível (estimativa)",
      value: ranked.length > 0 ? `≈ ${formatCurrency(possible)}/mês` : "—",
      className: ranked.length > 0 ? styles.brand : "",
    },
    {
      label: "Objetivo principal",
      value: `${data.goal.shortName} · ${goalProgress(data.goal)}%`,
      className: "",
    },
  ];

  return (
    <>
      {header}

      {data.hypotheticalNote && (
        <p className={`t-small ${styles.hypothetical}`} role="note">
          {data.hypotheticalNote}
        </p>
      )}

      <section className={styles.totals} aria-label="Resumo de economia" aria-busy={loading}>
        {stats.map((stat) => (
          <div key={stat.label} className={styles.stat}>
            <p className={`t-caption ${styles.secondary}`}>{stat.label}</p>
            {loading ? (
              <Skeleton width={stat.label.startsWith("Oportunidades") ? 24 : 88} height={14} />
            ) : (
              <p className={`t-num-lg ${stat.className}`}>{stat.value}</p>
            )}
          </div>
        ))}
      </section>

      <Card className={styles.opportunitiesCard} labelledBy="oportunidades">
        <CardHeader
          id="oportunidades"
          title="Oportunidades de economia"
          subtitle={OPPORTUNITIES_SUBTITLE}
          aside={<EstimateBadge />}
        />
        {loading &&
          Array.from({ length: 3 }, (_, index) => (
            <Skeleton key={index} width="100%" height={40} radius={10} />
          ))}
        {!loading && ranked.length > 0 && (
          <ol className={styles.opportunityList}>
            {ranked.map((item, index) => (
              <OpportunityRow key={item.id} item={item} rank={index + 1} rate={rate} />
            ))}
          </ol>
        )}
        {!loading && ranked.length === 0 && (
          <StatePanel icon="check-circle" title="Nenhuma oportunidade de economia no momento">
            Em {reference} não encontramos categorias com aumento nem despesas recorrentes com
            espaço para redução. Continue importando seus extratos para manter as análises em dia.
          </StatePanel>
        )}
      </Card>

      {loading ? (
        <div className={styles.columns} aria-hidden="true">
          <Skeleton width="100%" height={360} radius={14} />
          <Skeleton width="100%" height={360} radius={14} />
        </div>
      ) : (
        <div className={`${styles.columns} ${ranked.length === 0 ? styles.columnsSingle : ""}`}>
          {ranked.length > 0 && (
            <SimulationCard
              data={data}
              selected={selected}
              onToggle={toggle}
              scenario={scenario}
              onScenario={setScenario}
            />
          )}
          <AllocationCard
            items={data.allocation}
            averageBalance={data.averageBalance}
            income={data.income}
          />
        </div>
      )}

      {!loading && (
        <Card className={styles.recommendationsCard} labelledBy="recomendacoes">
          <CardHeader
            id="recomendacoes"
            title="Recomendações para você"
            subtitle="Cada recomendação mostra os dados em que se baseia. Diga se foi útil para melhorarmos as próximas."
          />
          <div className={styles.recommendationRow}>
            {visibleRecommendations.map((item) => (
              <RecommendationCard
                key={item.id}
                item={item}
                feedback={feedback[item.id] ?? null}
                onFeedback={(value) => giveFeedback(item.id, item.title, value)}
              />
            ))}
          </div>
          {hiddenCount > 0 && (
            <p className={`t-small ${styles.secondary}`} role="status">
              {hiddenCount === 1
                ? "1 recomendação ocultada após seu retorno “Não útil”. Ela não vai reaparecer de imediato."
                : `${hiddenCount} recomendações ocultadas após seu retorno “Não útil”. Elas não vão reaparecer de imediato.`}
            </p>
          )}
        </Card>
      )}

      {footer}

      {toast && <Toast title={toast.title} description={toast.description} onClose={closeToast} />}
    </>
  );
}

// Toast "Obrigado pelo retorno" (Figma 120:957).
function hiddenToast(title: string) {
  return {
    title: "Obrigado pelo retorno",
    description: `A recomendação “${title}” foi ocultada. Seu retorno ajuda a priorizar as próximas sugestões.`,
  };
}
