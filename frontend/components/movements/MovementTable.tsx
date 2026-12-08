"use client";

import { useState } from "react";
import Pagination from "@/components/ui/Pagination";
import type { PersonTransaction } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { cents, money } from "@/lib/personTransactions";
import PersonEditor from "./PersonEditor";
import styles from "./movements.module.css";

export default function MovementTable({
  rows,
  names,
  onSave,
  income = false,
}: {
  rows: PersonTransaction[];
  names: string[];
  onSave: (
    id: string,
    person: { pessoa_id: string | null; pessoa_nome: string | null },
  ) => void;
  income?: boolean;
}) {
  const [page, setPage] = useState(1);
  const pages = Math.max(1, Math.ceil(rows.length / 15));
  const current = Math.min(page, pages);
  const start = (current - 1) * 15;
  const visible = rows.slice(start, start + 15);
  return (
    <>
      <div className={styles.tableScroll}>
        <table className={styles.table}>
          <caption className="sr-only">
            {income ? "Receitas do período" : "Movimentações do período"}
          </caption>
          <thead>
            <tr>
              <th scope="col">Data</th>
              <th scope="col">Descrição e conta</th>
              <th scope="col">Pessoa física</th>
              <th scope="col">{income ? "Recebido" : "Valor"}</th>
            </tr>
          </thead>
          <tbody>
            {visible.map((row) => {
              const amount = cents(row.valor);
              return (
                <tr key={row.transaction_id}>
                  <td className={styles.date}>{formatDate(row.data)}</td>
                  <td>
                    <strong>{row.description}</strong>
                    <small>
                      {row.method ? `${row.method} · ` : ""}
                      {row.account_key}
                    </small>
                  </td>
                  <td>
                    <PersonEditor row={row} names={names} onSave={onSave} />
                  </td>
                  <td
                    className={`${styles.amount} ${amount > BigInt(0) ? styles.positive : amount < BigInt(0) ? styles.negative : ""}`}
                  >
                    <small>
                      {amount > BigInt(0)
                        ? "Entrada"
                        : amount < BigInt(0)
                          ? "Saída"
                          : "Sem movimentação"}
                    </small>
                    {money(amount)}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <Pagination
        page={current}
        pages={pages}
        onChange={setPage}
        range={`${rows.length ? start + 1 : 0}–${Math.min(start + 15, rows.length)} de ${rows.length} lançamentos`}
      />
    </>
  );
}
