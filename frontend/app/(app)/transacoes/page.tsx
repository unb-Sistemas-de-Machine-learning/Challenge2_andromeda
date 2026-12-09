import type { Metadata } from "next";

import TransactionsLoader from "@/components/transactions/TransactionsLoader";
import TransactionsView from "@/components/transactions/TransactionsView";
import { parseFilters } from "@/lib/transactions";
import { getTransactionsMock, parseTransactionsState } from "@/mocks/transactions";

export const metadata: Metadata = {
  title: "Transações · FinApp",
};

type SearchParams = Record<string, string | string[] | undefined>;

// Transações (T11, Figma 104:312). Por padrão mostra os lançamentos reais das
// importações (TransactionsLoader). O modo demonstrativo, com o selo "Dados
// demonstrativos", continua disponível por ?estado=lista|correcao|carregando|erro|vazio.
// Filtros iniciais vêm de ?tipo=&periodo=&min=&max=&categoria=.
export default async function TransacoesPage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const query = await searchParams;

  if (query.estado === undefined) {
    return (
      <TransactionsLoader
        key={JSON.stringify(query)}
        initialFilters={parseFilters(query, true)}
      />
    );
  }

  const state = parseTransactionsState(query.estado);
  const data = getTransactionsMock(state);

  return (
    <TransactionsView
      // key reinicia filtros e interações ao trocar de estado pela URL.
      key={JSON.stringify(query)}
      data={data}
      initialState={state}
      initialFilters={parseFilters(query)}
      fromDashboard={query.origem === "dashboard"}
    />
  );
}
