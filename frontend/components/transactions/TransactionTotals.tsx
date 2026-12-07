import { Skeleton } from "@/components/ui/primitives";
import type { TotalsStat } from "@/lib/transactions";

import styles from "./transactions.module.css";

const LOADING_LABELS = ["Transações exibidas", "Receitas", "Despesas", "Saldo das transações exibidas"];
const LOADING_WIDTHS = [48, 140, 140, 140];

// Totals (Figma 104:483): totais das transações exibidas. Sem `stats`, mostra
// o esqueleto do estado "Carregando".
export default function TransactionTotals({ stats }: { stats: TotalsStat[] | null }) {
  return (
    <section className={styles.totals} aria-label="Totais das transações exibidas" aria-busy={!stats}>
      {stats
        ? stats.map((stat) => (
            <div key={stat.label} className={styles.stat}>
              <p className={`t-caption ${styles.statLabel}`}>{stat.label}</p>
              <p className={`t-num-lg ${stat.tone ? styles[`stat-${stat.tone}`] : ""}`}>
                {stat.value}
              </p>
            </div>
          ))
        : LOADING_LABELS.map((label, index) => (
            <div key={label} className={styles.stat}>
              <p className={`t-caption ${styles.statLabel}`}>{label}</p>
              <Skeleton width={LOADING_WIDTHS[index]} height={22} />
            </div>
          ))}
    </section>
  );
}
