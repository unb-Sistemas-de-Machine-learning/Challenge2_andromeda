"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import PageHeader from "@/components/layout/PageHeader";
import Button, { ButtonLink } from "@/components/ui/Button";
import Card, { CardHeader } from "@/components/ui/Card";
import Icon from "@/components/ui/Icon";
import Pagination from "@/components/ui/Pagination";
import SourceTag from "@/components/ui/SourceTag";
import StatePanel from "@/components/ui/StatePanel";
import Toast from "@/components/ui/Toast";
import { SelectField } from "@/components/ui/forms";
import { DisclaimerFooter } from "@/components/ui/primitives";
import { routes } from "@/lib/routes";
import {
  DEFAULT_FILTERS,
  DEFAULT_SORT,
  SORT_LABELS,
  applyFilters,
  filteredSubtitle,
  hasActiveFilters,
  inPeriod,
  lowConfidenceText,
  merchantKey,
  nextSort,
  noResultsText,
  pageCount,
  paginate,
  PAGE_SIZE,
  periodMonths,
  rangeText,
  sortDescription,
  sortTransactions,
  totalsStats,
  type FilterKey,
  type SortDirection,
  type SortKey,
  type SortState,
} from "@/lib/transactions";
import type {
  Transaction,
  TransactionFilters as Filters,
  TransactionsDataset,
  TransactionsState,
} from "@/mocks/transactions/types";

import TransactionFilters from "./TransactionFilters";
import TransactionTable from "./TransactionTable";
import TransactionTotals from "./TransactionTotals";
import styles from "./transactions.module.css";

type Status = "pronto" | "carregando" | "erro";

// Tempo simulado de resposta ao tentar carregar de novo.
const RETRY_DELAY = 900;

const DISCLAIMER = {
  demo: "Dados demonstrativos para o protótipo acadêmico SML Challenge 2. Nomes e valores são fictícios e consistentes com o Dashboard (novembro/2026). Categorias sugeridas pela IA podem conter erros: corrija quando necessário.",
  real: "Lançamentos importados dos seus extratos. As categorias aparecem quando a classificação automática estiver disponível; até lá, a correção de categoria fica indisponível.",
};

const SUBTITLE = {
  demo: "Todas as movimentações importadas dos seus extratos. Filtre, ordene e corrija categorias.",
  real: "Todas as movimentações importadas dos seus extratos. Filtre e ordene os lançamentos.",
};

const SORT_OPTIONS = (Object.keys(SORT_LABELS) as SortKey[]).flatMap((key) =>
  (["desc", "asc"] as SortDirection[]).map((direction) => ({
    value: `${key}:${direction}`,
    label: sortDescription({ key, direction }).replace(/^ordenado por /, ""),
  })),
);

function firstLowConfidence(items: Transaction[]) {
  return items.find((item) => item.classification === "baixa-confianca") ?? null;
}

// Transações (T11). No modo "real" os lançamentos vêm da API (TransactionsLoader);
// no "demo", dos mocks. Filtros, ordenação, paginação e a correção de categoria
// (só no demo) são estado local: nada é enviado à API.
export default function TransactionsView({
  mode = "demo",
  data,
  initialState,
  initialFilters,
  fromDashboard: initialFromDashboard,
  onRetry,
}: {
  mode?: "demo" | "real";
  data: TransactionsDataset;
  initialState: TransactionsState;
  initialFilters: Filters;
  // Lista aberta pelo cartão "Gastos por categoria" do Dashboard (US04.02).
  fromDashboard: boolean;
  // Nova busca na API; sem ela, "Tentar novamente" só simula a resposta.
  onRetry?: () => void;
}) {
  const real = mode === "real";
  const [status, setStatus] = useState<Status>(
    initialState === "carregando" ? "carregando" : initialState === "erro" ? "erro" : "pronto",
  );
  const [transactions, setTransactions] = useState(data.transactions);
  const [personFilter, setPersonFilter] = useState("");
  const [filters, setFilters] = useState(initialFilters);
  const [fromDashboard, setFromDashboard] = useState(initialFromDashboard);
  const [resetCount, setResetCount] = useState(0);
  const [sort, setSort] = useState<SortState>(DEFAULT_SORT);
  const [page, setPage] = useState(1);
  const [menuFor, setMenuFor] = useState<string | null>(() =>
    initialState === "correcao" ? (firstLowConfidence(data.transactions)?.id ?? null) : null,
  );
  const [toast, setToast] = useState<{ title: string; description: string } | null>(null);
  const retryTimer = useRef<number | undefined>(undefined);
  const tableRef = useRef<HTMLDivElement>(null);

  useEffect(() => () => window.clearTimeout(retryTimer.current), []);

  const closeToast = useCallback(() => setToast(null), []);
  const closeMenu = useCallback(() => setMenuFor(null), []);

  const months = periodMonths(filters.period, data.currentMonth);
  const people = [...new Map(
    transactions.filter((item) => item.personCounterpartyId).map((item) => [
      item.personCounterpartyId!, item.personName ?? item.description,
    ]),
  ).entries()].sort((left, right) => left[1].localeCompare(right[1], "pt-BR"));
  const personTransactions = personFilter
    ? transactions.filter((item) => item.personCounterpartyId === personFilter)
    : transactions;
  const inSelectedPeriod = personTransactions.filter((item) => inPeriod(item, months));
  const filtered = applyFilters(personTransactions, filters, data.currentMonth);
  const sorted = sortTransactions(filtered, sort);
  const pages = pageCount(sorted.length);
  const currentPage = Math.min(page, pages);
  const visible = paginate(sorted, currentPage);
  const pending = sorted.filter((item) => item.classification === "baixa-confianca");
  const filtering = hasActiveFilters(filters) || Boolean(personFilter);
  const isEmpty = status === "pronto" && data.transactions.length === 0;

  function updateFilters(next: Filters) {
    setFilters(next);
    setPage(1);
    setMenuFor(null);
  }

  function removeFilter(key: FilterKey) {
    updateFilters({ ...filters, [key]: DEFAULT_FILTERS[key] });
  }

  function clearFilters() {
    updateFilters(DEFAULT_FILTERS);
    setPersonFilter("");
    setFromDashboard(false);
    setResetCount((count) => count + 1);
  }

  function retry() {
    if (onRetry) {
      onRetry();
      return;
    }
    setStatus("carregando");
    window.clearTimeout(retryTimer.current);
    retryTimer.current = window.setTimeout(() => setStatus("pronto"), RETRY_DELAY);
  }

  function changeSort(next: SortState) {
    setSort(next);
    setPage(1);
    setMenuFor(null);
  }

  function changePage(next: number) {
    setPage(next);
    setMenuFor(null);
    tableRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  // "Revisar classificação": vai até a primeira transação de confiança baixa
  // e abre o menu de categoria nela.
  function reviewFirst() {
    const target = pending[0];
    if (!target) return;
    setPage(Math.floor(sorted.indexOf(target) / PAGE_SIZE) + 1);
    setMenuFor(target.id);
  }

  // Correção de categoria (US03.03/RN03): atualiza só esta transação e passa
  // a valer para as próximas classificações da mesma descrição.
  function correct(item: Transaction, category: string) {
    setMenuFor(null);
    if (category === item.category) return;
    setTransactions((current) =>
      current.map((entry) =>
        entry.id === item.id ? { ...entry, category, classification: "corrigida" } : entry,
      ),
    );
    setToast({
      title: `Categoria atualizada para ${category}`,
      description: `Vale para as próximas classificações de “${merchantKey(item.description)}” e não altera transações anteriores.`,
    });
  }

  const header = (
    <PageHeader
      title="Transações"
      subtitle={SUBTITLE[mode]}
      demo={!real}
      actions={
        <ButtonLink href={routes.importar} variant="primary" icon="upload">
          Importar dados
        </ButtonLink>
      }
    />
  );

  const footer = <DisclaimerFooter>{DISCLAIMER[mode]}</DisclaimerFooter>;

  // Nenhum extrato importado: só o painel com o caminho para a importação.
  if (isEmpty) {
    return (
      <>
        {header}
        <Card className={styles.tableCard}>
          <CardHeader title="Lista de transações" subtitle={data.importSummary} />
          <StatePanel
            icon="file-text"
            title="Nenhuma transação por aqui ainda"
            actions={
              <ButtonLink href={routes.importar} variant="primary" icon="upload">
                Importar dados
              </ButtonLink>
            }
          >
            {real
              ? "Importe um extrato em PDF digital, CSV ou OFX com movimentações de crédito, débito ou PIX. Os lançamentos aparecem aqui assim que o processamento do arquivo terminar."
              : "Importe um extrato em PDF digital, CSV ou OFX com movimentações de crédito, débito ou PIX. As transações aparecem aqui com categorias sugeridas automaticamente, que você pode corrigir."}
          </StatePanel>
        </Card>
        {footer}
      </>
    );
  }

  const subtitle =
    status === "carregando"
      ? "Carregando transações…"
      : status === "erro"
        ? "Não foi possível atualizar a lista"
        : sorted.length === 0
          ? "Nenhuma transação com os filtros atuais"
          : filtering
            ? `${filteredSubtitle(sorted.length, filters, months)} · ordenado por ${SORT_LABELS[sort.key]}`
            : real
              ? `${data.importSummary} · ${sortDescription(sort)}`
              : `${data.importSummary} · ${
                  pending.length === 0
                    ? "nenhuma classificação aguardando revisão"
                    : sortDescription(sort)
                }`;

  const review = lowConfidenceText(pending);

  return (
    <>
      {header}

      <TransactionFilters
        filters={filters}
        currentMonth={data.currentMonth}
        resetKey={resetCount}
        categoryUnavailable={real}
        note={
          fromDashboard
            ? "aberto a partir de Dashboard › Gastos por categoria"
            : "filtros podem ser combinados"
        }
        onChange={updateFilters}
        onRemove={removeFilter}
        onClear={clearFilters}
      />

      {real && people.length > 0 && (
        <SelectField
          id="filtrar-pessoa"
          label="Agrupar por pessoa física"
          options={[
            { value: "", label: "Todas as transações" },
            ...people.map(([value, label]) => ({ value, label })),
          ]}
          value={personFilter}
          onChange={(event) => {
            setPersonFilter(event.target.value);
            setPage(1);
          }}
        />
      )}

      {status !== "erro" && (
        <TransactionTotals
          stats={status === "carregando" ? null : totalsStats(sorted, inSelectedPeriod, filters)}
        />
      )}

      <div ref={tableRef} className={styles.anchor}>
        <Card className={styles.tableCard} labelledBy="lista-transacoes">
          <CardHeader id="lista-transacoes" title="Lista de transações" subtitle={subtitle} />

          {status === "erro" && (
            <StatePanel
              icon="alert-triangle"
              tone="danger"
              role="alert"
              title="Não foi possível carregar as transações"
              actions={<Button onClick={retry}>Tentar novamente</Button>}
            >
              Ocorreu um problema ao buscar seus dados. Verifique sua conexão e tente novamente em
              alguns instantes.
            </StatePanel>
          )}

          {status === "pronto" && sorted.length === 0 && (
            <StatePanel
              icon="search"
              title="Nenhuma transação encontrada"
              actions={<Button onClick={clearFilters}>Limpar filtros</Button>}
            >
              {noResultsText(filters, months)}
            </StatePanel>
          )}

          {(status === "carregando" || (status === "pronto" && sorted.length > 0)) && (
            <>
              {status === "pronto" && review && (
                <div className={styles.callout}>
                  <Icon name="sparkles" size={16} className={styles.calloutIcon} />
                  <p className="t-small">{review}</p>
                  <Button size="sm" onClick={reviewFirst}>
                    Revisar classificação
                  </Button>
                </div>
              )}

              {status === "pronto" && real && (
                <div className={styles.legend}>
                  <span className={`t-caption ${styles.muted}`}>Origem:</span>
                  <SourceTag source="detected" />
                  {transactions.some((item) => item.classification === "sem-categoria") && (
                    <>
                      <span className={`t-caption ${styles.muted}`}>Categoria:</span>
                      <span className={`t-caption ${styles.legendItem}`}>
                        <Icon name="clock" size={12} />
                        aguardando classificação automática
                      </span>
                    </>
                  )}
                </div>
              )}

              {status === "pronto" && !real && (
                <div className={styles.legend}>
                  <span className={`t-caption ${styles.muted}`}>Origem:</span>
                  <SourceTag source="detected" />
                  <span className={`t-caption ${styles.muted}`}>Categoria:</span>
                  <span className={`t-caption ${styles.legendItem}`}>
                    <Icon name="sparkles" size={12} />
                    sugerida pela IA
                  </span>
                  <span className={`t-caption ${styles.legendItem}`}>
                    <Icon name="pencil" size={12} className={styles.brandIcon} />
                    corrigida por você
                  </span>
                  <span className={`t-caption ${styles.legendItem}`}>
                    <Icon name="alert-triangle" size={12} className={styles.warningIcon} />
                    confiança baixa: revise
                  </span>
                </div>
              )}

              {status === "pronto" && (
                <SelectField
                  id="ordenar-por"
                  label="Ordenar por"
                  className={styles.mobileSort}
                  options={SORT_OPTIONS}
                  value={`${sort.key}:${sort.direction}`}
                  onChange={(event) => {
                    const [key, direction] = event.target.value.split(":") as [
                      SortKey,
                      SortDirection,
                    ];
                    changeSort({ key, direction });
                  }}
                />
              )}

              <TransactionTable
                items={visible}
                loading={status === "carregando"}
                sort={sort}
                onSort={(key) => changeSort(nextSort(sort, key))}
                menuFor={menuFor}
                onOpenMenu={setMenuFor}
                onCloseMenu={closeMenu}
                onCorrect={correct}
              />

              {status === "pronto" && (
                <Pagination
                  page={currentPage}
                  pages={pages}
                  range={rangeText(currentPage, sorted.length)}
                  onChange={changePage}
                  label="Páginas de transações"
                />
              )}
            </>
          )}
        </Card>
      </div>

      {footer}

      {toast && (
        <Toast title={toast.title} description={toast.description} onClose={closeToast} />
      )}
    </>
  );
}
