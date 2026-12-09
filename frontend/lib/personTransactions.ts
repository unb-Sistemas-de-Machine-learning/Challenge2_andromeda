import type { PersonTransaction } from "./api";

export type Direction = "all" | "income" | "expense";
export interface MovementFilters {
  query: string;
  start: string;
  end: string;
  direction: Direction;
}

// The API returns decimal strings. Keep cents exact throughout aggregation.
export function cents(value: string): bigint {
  const match = /^(-?)(\d+)(?:\.(\d{1,2}))?$/.exec(value);
  if (!match) throw new Error("Valor monetário inválido.");
  const magnitude =
    BigInt(match[2]) * BigInt(100) + BigInt((match[3] ?? "").padEnd(2, "0"));
  return match[1] ? -magnitude : magnitude;
}

export function money(value: bigint): string {
  const absolute = value < BigInt(0) ? -value : value;
  return `${value < BigInt(0) ? "− " : ""}R$ ${new Intl.NumberFormat("pt-BR").format(absolute / BigInt(100))},${String(absolute % BigInt(100)).padStart(2, "0")}`;
}

function searchable(value: string) {
  return value
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLocaleLowerCase("pt-BR");
}

export function filterMovements(
  rows: PersonTransaction[],
  filters: MovementFilters,
) {
  const query = searchable(filters.query.trim());
  return rows.filter((row) => {
    const amount = cents(row.valor);
    return (
      (!filters.start || row.data >= filters.start) &&
      (!filters.end || row.data <= filters.end) &&
      (filters.direction !== "income" || amount > BigInt(0)) &&
      (filters.direction !== "expense" || amount < BigInt(0)) &&
      (!query ||
        searchable(
          `${row.pessoa_nome ?? ""} ${row.description} ${row.method ?? ""} ${row.account_key}`,
        ).includes(query))
    );
  });
}

export function movementTotals(rows: PersonTransaction[]) {
  let income = BigInt(0),
    expense = BigInt(0);
  for (const row of rows) {
    const value = cents(row.valor);
    if (value > BigInt(0)) income += value;
    else expense -= value;
  }
  return { income, expense, balance: income - expense };
}

export function groupPeople(rows: PersonTransaction[]) {
  const groups = new Map<
    string,
    { id: string; name: string; rows: PersonTransaction[] }
  >();
  for (const row of rows) {
    // No name heuristics: only persisted associations identify a person.
    if (!row.pessoa_id || !row.pessoa_nome) continue;
    let group = groups.get(row.pessoa_id);
    if (!group) {
      group = { id: row.pessoa_id, name: row.pessoa_nome, rows: [] };
      groups.set(group.id, group);
    }
    group.rows.push(row);
  }
  return [...groups.values()].map((group) => ({
    ...group,
    ...movementTotals(group.rows),
  }));
}
