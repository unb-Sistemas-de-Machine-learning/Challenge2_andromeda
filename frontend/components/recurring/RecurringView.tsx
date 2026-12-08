"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";

import PageHeader from "@/components/layout/PageHeader";
import Button, { ButtonLink } from "@/components/ui/Button";
import Card, { CardHeader } from "@/components/ui/Card";
import DataNotice from "@/components/ui/DataNotice";
import Icon from "@/components/ui/Icon";
import SourceTag from "@/components/ui/SourceTag";
import StatePanel from "@/components/ui/StatePanel";
import Toast from "@/components/ui/Toast";
import { DisclaimerFooter, Skeleton } from "@/components/ui/primitives";
import { monthLabel } from "@/lib/dashboard";
import { formatCurrency } from "@/lib/format";
import {
  monthlyTotal,
  shareOfExpenses,
  sortByAverage,
  suggestionToItem,
} from "@/lib/recurring";
import { demoProfileHref } from "@/lib/profile";
import { routes } from "@/lib/routes";
import type {
  RecurringDataset,
  RecurringState,
  RecurringSuggestion,
} from "@/mocks/recurring/types";

import RecurrenceSuggestion from "./RecurrenceSuggestion";
import RecurringTable from "./RecurringTable";
import styles from "./recurring.module.css";

type Status = "pronto" | "carregando" | "erro";

// Tempo simulado de resposta ao tentar carregar de novo.
const RETRY_DELAY = 900;

const SUBTITLE =
  "Despesas fixas e assinaturas identificadas nos seus extratos. Confirme ou descarte as sugestões.";
const SUBTITLE_INSUFFICIENT =
  "Despesas fixas e assinaturas identificadas nos seus extratos. Precisamos de mais meses para sugerir recorrências.";
const DISCLAIMER =
  "Dados demonstrativos para o protótipo acadêmico SML Challenge 2. Valores consistentes com o Dashboard e o Perfil Financeiro (novembro/2026). Recorrências sugeridas são detecções automáticas e só contam depois de confirmadas.";
const TOTAL_NOTE =
  "O total considera só recorrências confirmadas. Sugestões entram no total depois que você confirma.";

function plural(count: number, singular: string, pluralForm: string) {
  return `${count} ${count === 1 ? singular : pluralForm}`;
}

// Recorrentes e assinaturas (T12). Confirmar e descartar sugestões são estado
// local: nada é enviado à API nesta etapa.
export default function RecurringView({
  data,
  initialState,
}: {
  data: RecurringDataset;
  initialState: RecurringState;
}) {
  // "sucesso" abre a tela como logo depois de confirmar a primeira sugestão.
  const startConfirmed = initialState === "sucesso" ? data.suggestions[0] : undefined;
  const [status, setStatus] = useState<Status>(
    initialState === "carregando" ? "carregando" : initialState === "erro" ? "erro" : "pronto",
  );
  const [confirmed, setConfirmed] = useState(() =>
    startConfirmed ? [...data.confirmed, suggestionToItem(startConfirmed)] : data.confirmed,
  );
  const [suggestions, setSuggestions] = useState(() =>
    data.suggestions.filter((item) => item !== startConfirmed),
  );
  const [highlightId, setHighlightId] = useState<string | null>(startConfirmed?.id ?? null);
  const [toast, setToast] = useState<{ title: string; description: string } | null>(() =>
    startConfirmed
      ? {
          title: "Recorrência confirmada",
          description: `${startConfirmed.name} entrou no total mensal: ${formatCurrency(
            monthlyTotal([...data.confirmed, suggestionToItem(startConfirmed)]),
          )}.`,
        }
      : null,
  );
  const retryTimer = useRef<number | undefined>(undefined);

  useEffect(() => () => window.clearTimeout(retryTimer.current), []);
  const closeToast = useCallback(() => setToast(null), []);

  const rows = sortByAverage(confirmed);
  const total = monthlyTotal(confirmed);
  const insufficient = data.history.monthsAvailable < data.history.monthsRequired;
  const isEmpty = data.history.monthsAvailable === 0;
  const reference = monthLabel(data.referenceMonth);

  function retry() {
    setStatus("carregando");
    window.clearTimeout(retryTimer.current);
    retryTimer.current = window.setTimeout(() => setStatus("pronto"), RETRY_DELAY);
  }

  function confirm(suggestion: RecurringSuggestion) {
    const next = [...confirmed, suggestionToItem(suggestion)];
    setConfirmed(next);
    setSuggestions((current) => current.filter((item) => item.id !== suggestion.id));
    setHighlightId(suggestion.id);
    setToast({
      title: "Recorrência confirmada",
      description: `${suggestion.name} entrou no total mensal: ${formatCurrency(monthlyTotal(next))}.`,
    });
  }

  // Descartar remove a sugestão, sem "Desfazer" (C27: comportamento não documentado).
  function discard(suggestion: RecurringSuggestion) {
    setSuggestions((current) => current.filter((item) => item.id !== suggestion.id));
    setToast({
      title: "Sugestão descartada",
      description: `${suggestion.name} não entra no total mensal.`,
    });
  }

  const header = (
    <PageHeader
      title="Recorrentes e assinaturas"
      subtitle={insufficient && !isEmpty ? SUBTITLE_INSUFFICIENT : SUBTITLE}
      actions={
        <ButtonLink href={routes.importar} variant="primary" icon="upload">
          Importar dados
        </ButtonLink>
      }
    />
  );
  const footer = <DisclaimerFooter>{DISCLAIMER}</DisclaimerFooter>;

  if (isEmpty) {
    return (
      <>
        {header}
        <Card>
          <CardHeader title="Recorrentes e assinaturas" subtitle="Nenhum extrato importado" />
          <StatePanel
            icon="repeat"
            title="Nenhuma recorrência por enquanto"
            actions={
              <ButtonLink href={routes.importar} variant="primary" icon="upload">
                Importar dados
              </ButtonLink>
            }
          >
            Importe extratos (PDF digital, CSV ou OFX) de alguns meses. Com pelo menos 3 cobranças
            semelhantes, sugerimos suas despesas fixas e assinaturas para você confirmar.
          </StatePanel>
        </Card>
        {footer}
      </>
    );
  }

  if (status === "erro") {
    return (
      <>
        {header}
        <Card>
          <CardHeader title="Recorrências confirmadas" subtitle="Não foi possível atualizar a lista" />
          <StatePanel
            icon="alert-triangle"
            tone="danger"
            role="alert"
            title="Não foi possível carregar as recorrências"
            actions={<Button onClick={retry}>Tentar novamente</Button>}
          >
            Ocorreu um problema ao buscar seus dados. Verifique sua conexão e tente novamente em
            alguns instantes.
          </StatePanel>
        </Card>
        {footer}
      </>
    );
  }

  const loading = status === "carregando";

  // Histórico insuficiente (C7, C29): aviso no lugar das sugestões e itens do
  // perfil como estimativa.
  if (insufficient && !loading) {
    const { monthsAvailable, monthsRequired, months } = data.history;
    return (
      <>
        {header}
        <Card>
          <CardHeader
            title="Detecção de recorrências"
            subtitle={`Disponível a partir de ${monthsRequired} cobranças semelhantes`}
          />
          <DataNotice
            icon="clock"
            title="Histórico insuficiente para identificar recorrências"
            description={`Uma recorrência é sugerida quando encontramos pelo menos ${monthsRequired} cobranças com descrição e valor semelhantes, em intervalos aproximadamente mensais. Hoje há ${plural(
              monthsAvailable,
              "mês",
              "meses",
            )} de extratos (${months.map(monthLabel).join(", ")}).`}
            progress={{ current: monthsAvailable, total: monthsRequired, unit: "meses" }}
            action={{ label: "Importar meses anteriores", href: routes.importar }}
          />
        </Card>

        <Card className={styles.tableCard} labelledBy="recorrencias-perfil">
          <CardHeader
            id="recorrencias-perfil"
            title="Informadas no seu perfil"
            subtitle={`${plural(rows.length, "despesa fixa", "despesas fixas")} · ainda não verificadas nos extratos`}
          />
          <div className={styles.legend}>
            <span className={styles.legendItem}>
              <SourceTag source="manual" />
              <span className="t-caption">cadastrada por você no Perfil financeiro</span>
            </span>
          </div>
          <RecurringTable items={rows} />
          <div className={styles.totalRow}>
            <span className="t-small-strong">Total informado no perfil (estimativa)</span>
            <span className={`t-num-md ${styles.brand}`}>{formatCurrency(total)} por mês</span>
          </div>
          <p className={`t-caption ${styles.note}`}>
            <Icon name="info" size={14} />
            <span>
              Enquanto não houver histórico suficiente, usamos os valores do seu perfil. Eles podem
              ser editados em <Link href={demoProfileHref(routes.perfil)}>Perfil financeiro</Link>.
            </span>
          </p>
        </Card>
        {footer}
      </>
    );
  }

  const stats = [
    { label: "Total mensal recorrente", value: formatCurrency(total), brand: true },
    { label: "Recorrências confirmadas", value: String(rows.length) },
    {
      label: `Participação nas despesas de ${reference}`,
      value: shareOfExpenses(total, data.monthExpenses),
    },
    { label: "Sugestões aguardando você", value: String(suggestions.length) },
  ];

  return (
    <>
      {header}

      <section className={styles.totals} aria-label="Totais das recorrências" aria-busy={loading}>
        <div className={styles.stats}>
          {stats.map((stat) => (
            <div key={stat.label} className={styles.stat}>
              <p className={`t-caption ${styles.statLabel}`}>{stat.label}</p>
              {loading ? (
                <Skeleton width={stat.brand ? 140 : 56} height={22} />
              ) : (
                <p className={`t-num-lg ${stat.brand ? styles.brand : ""}`}>{stat.value}</p>
              )}
            </div>
          ))}
        </div>
        <p className={`t-caption ${styles.note}`}>
          <Icon name="info" size={14} />
          <span>{TOTAL_NOTE}</span>
        </p>
      </section>

      <Card labelledBy="sugestoes">
        <CardHeader
          id="sugestoes"
          title="Sugestões para confirmar"
          subtitle={
            loading
              ? "Carregando…"
              : suggestions.length > 0
                ? `Detectadas automaticamente nos extratos · ${plural(
                    suggestions.length,
                    "pendente",
                    "pendentes",
                  )}`
                : "Nenhuma sugestão pendente"
          }
        />
        {loading && <Skeleton width="100%" height={120} radius={10} />}
        {!loading &&
          suggestions.map((suggestion) => (
            <RecurrenceSuggestion
              key={suggestion.id}
              suggestion={suggestion}
              onConfirm={() => confirm(suggestion)}
              onDiscard={() => discard(suggestion)}
            />
          ))}
        {!loading && suggestions.length === 0 && (
          <p className={`t-small ${styles.secondary}`}>
            Você está em dia. Novas sugestões aparecem aqui quando um padrão mensal for encontrado
            nos próximos extratos.
          </p>
        )}
      </Card>

      <Card className={styles.tableCard} labelledBy="recorrencias-confirmadas">
        <CardHeader
          id="recorrencias-confirmadas"
          title="Recorrências confirmadas"
          subtitle={
            loading
              ? "Carregando recorrências…"
              : `${plural(rows.length, "recorrência", "recorrências")} · ordenadas pelo valor médio`
          }
        />
        {!loading && (
          <div className={styles.legend}>
            <span className={styles.legendItem}>
              <SourceTag source="manual" />
              <span className="t-caption">
                cadastrada no seu perfil e relacionada à cobrança encontrada nos extratos
              </span>
            </span>
            <span className={styles.legendItem}>
              <SourceTag source="detected" />
              <span className="t-caption">identificada nos extratos e confirmada por você</span>
            </span>
          </div>
        )}
        <RecurringTable items={rows} loading={loading} highlightId={highlightId} />
        {!loading && (
          <>
            <div className={styles.totalRow}>
              <span className="t-small-strong">Total mensal confirmado</span>
              <span className={`t-num-md ${styles.brand}`}>{formatCurrency(total)} por mês</span>
            </div>
            <p className={`t-caption ${styles.note}`}>
              <Icon name="info" size={14} />
              <span>Recorrências confirmadas não geram alerta de gasto acima do habitual.</span>
            </p>
          </>
        )}
      </Card>

      {footer}

      {toast && <Toast title={toast.title} description={toast.description} onClose={closeToast} />}
    </>
  );
}
