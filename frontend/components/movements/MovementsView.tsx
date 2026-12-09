"use client";

import { useEffect, useMemo, useState } from "react";
import { useSession } from "@/components/auth/SessionProvider";
import PageHeader from "@/components/layout/PageHeader";
import Button, { ButtonLink } from "@/components/ui/Button";
import Card, { CardHeader } from "@/components/ui/Card";
import Pagination from "@/components/ui/Pagination";
import StatePanel from "@/components/ui/StatePanel";
import { listPersonTransactions, type PersonTransaction } from "@/lib/api";
import { isUnauthorizedError } from "@/lib/auth";
import {
  cents,
  filterMovements,
  groupPeople,
  money,
  movementTotals,
  type Direction,
} from "@/lib/personTransactions";
import { routes } from "@/lib/routes";
import MovementTable from "./MovementTable";
import styles from "./movements.module.css";

export default function MovementsView({ mode }: { mode: "people" | "income" }) {
  const income = mode === "income";
  const { expire } = useSession();
  const [rows, setRows] = useState<PersonTransaction[]>([]);
  const [phase, setPhase] = useState<"loading" | "ready" | "error">("loading");
  const [retry, setRetry] = useState(0);
  const [query, setQuery] = useState("");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [direction, setDirection] = useState<Direction>(
    income ? "income" : "all",
  );
  const [view, setView] = useState<"groups" | "unlinked">("groups");
  const [sort, setSort] = useState<"expense" | "income" | "name">("expense");
  const [page, setPage] = useState(1);
  const [notice, setNotice] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    setPhase("loading");
    listPersonTransactions(controller.signal)
      .then((data) => {
        // Validate decimal payloads before showing any totals.
        data.forEach((row) => cents(row.valor));
        if (!controller.signal.aborted) {
          setRows(data);
          setPhase("ready");
        }
      })
      .catch((error) => {
        if (controller.signal.aborted) return;
        if (isUnauthorizedError(error)) {
          void expire();
          return;
        }
        setPhase("error");
      });
    return () => controller.abort();
  }, [retry, expire]);

  const invalidPeriod = Boolean(start && end && start > end);
  const filtered = useMemo(
    () =>
      invalidPeriod
        ? []
        : filterMovements(rows, {
            query,
            start,
            end,
            direction: income ? "income" : direction,
          }),
    [rows, query, start, end, direction, income, invalidPeriod],
  );
  const groups = useMemo(
    () =>
      groupPeople(filtered).sort((a, b) => {
        if (sort !== "name" && a[sort] !== b[sort])
          return a[sort] > b[sort] ? -1 : 1;
        return a.name.localeCompare(b.name, "pt-BR");
      }),
    [filtered, sort],
  );
  const unlinked = filtered.filter((row) => !row.pessoa_id);
  const linked = filtered.filter((row) => row.pessoa_id);
  const totals = movementTotals(income ? filtered : linked);
  const names = [
    ...new Set(
      rows.flatMap((row) => (row.pessoa_nome ? [row.pessoa_nome] : [])),
    ),
  ].sort();
  const groupPages = Math.max(1, Math.ceil(groups.length / 12));
  const currentPage = Math.min(page, groupPages);
  const groupStart = (currentPage - 1) * 12;
  const filterKey = JSON.stringify([query, start, end, direction]);
  const filtering = Boolean(
    query || start || end || (!income && direction !== "all"),
  );

  function saved(
    id: string,
    person: { pessoa_id: string | null; pessoa_nome: string | null },
  ) {
    setRows((current) =>
      current.map((row) =>
        row.transaction_id === id ? { ...row, ...person } : row,
      ),
    );
    setNotice(
      person.pessoa_nome
        ? `Transação vinculada a ${person.pessoa_nome}. Totais atualizados.`
        : "Vínculo removido. A transação foi mantida.",
    );
  }
  function clearFilters() {
    setQuery("");
    setStart("");
    setEnd("");
    setDirection(income ? "income" : "all");
    setPage(1);
  }

  return (
    <>
      <PageHeader
        title={income ? "Receitas" : "Pessoas"}
        demo={false}
        subtitle={
          income
            ? "Acompanhe as entradas e veja de quem você recebeu."
            : "Veja quanto você enviou e recebeu de cada pessoa física."
        }
        actions={
          <ButtonLink href={routes.importar} variant="primary" icon="upload">
            Importar dados
          </ButtonLink>
        }
      />
      <nav className={styles.links} aria-label="Visões das movimentações">
        <ButtonLink href={routes.transacoes}>Todas as transações</ButtonLink>
        <ButtonLink href={income ? routes.pessoas : routes.receitas}>
          {income ? "Ver por pessoa" : "Ver receitas"}
        </ButtonLink>
      </nav>

      {phase === "loading" ? (
        <Card>
          <StatePanel
            icon="transactions"
            title="Carregando movimentações"
            role="status"
          >
            Buscando seus lançamentos e vínculos com pessoas…
          </StatePanel>
        </Card>
      ) : phase === "error" ? (
        <Card>
          <StatePanel
            icon="alert-triangle"
            tone="danger"
            title="Não foi possível carregar as movimentações"
            role="alert"
            actions={
              <Button onClick={() => setRetry((value) => value + 1)}>
                Tentar novamente
              </Button>
            }
          >
            Não foi possível atualizar os dados. Tente novamente em instantes.
          </StatePanel>
        </Card>
      ) : (
        <>
          <section
            className={styles.filters}
            aria-label="Filtrar movimentações"
          >
            <label className={styles.search}>
              Buscar
              <input
                type="search"
                placeholder="Pessoa, descrição ou conta"
                value={query}
                onChange={(event) => {
                  setQuery(event.target.value);
                  setPage(1);
                }}
              />
            </label>
            <label>
              De
              <input
                type="date"
                value={start}
                aria-invalid={invalidPeriod || undefined}
                aria-describedby={invalidPeriod ? "period-error" : undefined}
                onChange={(event) => {
                  setStart(event.target.value);
                  setPage(1);
                }}
              />
            </label>
            <label>
              Até
              <input
                type="date"
                value={end}
                aria-invalid={invalidPeriod || undefined}
                aria-describedby={invalidPeriod ? "period-error" : undefined}
                onChange={(event) => {
                  setEnd(event.target.value);
                  setPage(1);
                }}
              />
            </label>
            {!income && (
              <label>
                Movimentação
                <select
                  value={direction}
                  onChange={(event) => {
                    setDirection(event.target.value as Direction);
                    setPage(1);
                  }}
                >
                  <option value="all">Entradas e saídas</option>
                  <option value="income">Recebido</option>
                  <option value="expense">Enviado</option>
                </select>
              </label>
            )}
            {filtering && (
              <Button variant="ghost" onClick={clearFilters}>
                Limpar filtros
              </Button>
            )}
          </section>
          {invalidPeriod && (
            <p id="period-error" className={styles.error} role="alert">
              A data inicial deve ser anterior ou igual à data final.
            </p>
          )}
          <p className={styles.scope}>
            {filtering
              ? "Totais dos lançamentos que correspondem aos filtros."
              : "Todo o histórico importado."}{" "}
            {!income &&
              "Os totais abaixo incluem apenas pessoas identificadas."}
          </p>
          <section className={styles.stats} aria-label="Resumo do período">
            <Card>
              <p>{income ? "Total recebido" : "Recebido de pessoas"}</p>
              <strong className={styles.positive}>
                {money(totals.income)}
              </strong>
            </Card>
            <Card>
              <p>{income ? "Entradas no período" : "Enviado a pessoas"}</p>
              <strong className={income ? "" : styles.negative}>
                {income ? filtered.length : money(totals.expense)}
              </strong>
            </Card>
            <Card>
              <p>
                {income ? "Recebido de pessoas físicas" : "Saldo com pessoas"}
              </p>
              <strong>
                {money(income ? movementTotals(linked).income : totals.balance)}
              </strong>
            </Card>
          </section>
          <p className={styles.note}>
            {income
              ? "Receitas são as entradas positivas do extrato, incluindo transferências e devoluções. Não representam necessariamente renda. Não exigem categoria de despesa."
              : "A identificação é feita pelo vínculo com a pessoa. Transações sem vínculo não são consideradas automaticamente de empresas."}
          </p>
          <p className={styles.notice} role="status" aria-live="polite">
            {notice}
          </p>

          {!income && (
            <div
              className={styles.tabs}
              role="group"
              aria-label="Exibição de pessoas"
            >
              <Button
                variant={view === "groups" ? "primary" : "secondary"}
                aria-pressed={view === "groups"}
                onClick={() => setView("groups")}
              >
                Por pessoa ({groups.length})
              </Button>
              <Button
                variant={view === "unlinked" ? "primary" : "secondary"}
                aria-pressed={view === "unlinked"}
                onClick={() => setView("unlinked")}
              >
                Sem pessoa identificada ({unlinked.length})
              </Button>
            </div>
          )}

          {rows.length === 0 ? (
            <Card>
              <StatePanel
                icon="file-text"
                title="Nenhuma movimentação importada"
                actions={
                  <ButtonLink href={routes.importar} variant="primary">
                    Importar extrato
                  </ButtonLink>
                }
              >
                Importe um extrato. As movimentações aparecem após o
                processamento, mesmo sem classificação automática.
              </StatePanel>
            </Card>
          ) : filtered.length === 0 ? (
            <Card>
              <StatePanel
                icon="transactions"
                title={
                  income && !filtering
                    ? "Nenhuma receita encontrada"
                    : "Nenhum resultado neste período"
                }
                actions={
                  filtering ? (
                    <Button onClick={clearFilters}>Limpar filtros</Button>
                  ) : undefined
                }
              >
                {income
                  ? "Não há entradas positivas para exibir com os filtros atuais."
                  : "Ajuste as datas ou a busca para encontrar suas movimentações."}
              </StatePanel>
            </Card>
          ) : income || view === "unlinked" ? (
            <Card>
              <CardHeader
                title={income ? "Entradas recebidas" : "Identificar pessoas"}
                subtitle={
                  income
                    ? "Entradas de pessoas e demais origens, sem categorias de despesa."
                    : "Identifique apenas as movimentações de pessoas físicas que você reconhece."
                }
              />
              {!income && unlinked.length === 0 ? (
                <StatePanel
                  icon="user"
                  title="Nenhuma movimentação sem vínculo"
                >
                  Todas as movimentações deste filtro já estão vinculadas a uma
                  pessoa.
                </StatePanel>
              ) : (
                <MovementTable
                  key={filterKey}
                  rows={income ? filtered : unlinked}
                  names={names}
                  onSave={saved}
                  income={income}
                />
              )}
            </Card>
          ) : groups.length === 0 ? (
            <Card>
              <StatePanel
                icon="user"
                title="Nenhuma pessoa identificada"
                actions={
                  <Button variant="primary" onClick={() => setView("unlinked")}>
                    Identificar pessoas
                  </Button>
                }
              >
                Vincule uma movimentação ao nome da pessoa para reunir os
                valores enviados e recebidos.
              </StatePanel>
            </Card>
          ) : (
            <section
              className={styles.people}
              aria-label="Movimentações agrupadas por pessoa"
            >
              <div className={styles.sort}>
                <p>
                  {groups.length}{" "}
                  {groups.length === 1
                    ? "pessoa identificada"
                    : "pessoas identificadas"}
                </p>
                <label>
                  Ordenar por
                  <select
                    value={sort}
                    onChange={(event) => {
                      setSort(event.target.value as typeof sort);
                      setPage(1);
                    }}
                  >
                    <option value="expense">Maior valor enviado</option>
                    <option value="income">Maior valor recebido</option>
                    <option value="name">Nome</option>
                  </select>
                </label>
              </div>
              {groups.slice(groupStart, groupStart + 12).map((person) => (
                <details key={person.id} className={styles.person}>
                  <summary>
                    <span className={styles.identity}>
                      <span className={styles.avatar} aria-hidden="true">
                        {person.name.slice(0, 1).toLocaleUpperCase("pt-BR")}
                      </span>
                      <span>
                        <strong>{person.name}</strong>
                        <small>
                          {person.rows.length} lançamentos · Ver detalhes
                        </small>
                      </span>
                    </span>
                    <span>
                      <small>Enviado</small>
                      <strong className={styles.negative}>
                        {money(person.expense)}
                      </strong>
                    </span>
                    <span>
                      <small>Recebido</small>
                      <strong className={styles.positive}>
                        {money(person.income)}
                      </strong>
                    </span>
                    <span>
                      <small>Saldo</small>
                      <strong>{money(person.balance)}</strong>
                    </span>
                  </summary>
                  <MovementTable
                    key={filterKey}
                    rows={person.rows}
                    names={names}
                    onSave={saved}
                  />
                </details>
              ))}
              <Pagination
                page={currentPage}
                pages={groupPages}
                onChange={setPage}
                label="Paginação de pessoas"
                range={`${groupStart + 1}–${Math.min(groupStart + 12, groups.length)} de ${groups.length} pessoas`}
              />
            </section>
          )}
        </>
      )}
    </>
  );
}
