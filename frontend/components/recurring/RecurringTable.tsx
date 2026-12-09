import Icon from "@/components/ui/Icon";
import SourceTag from "@/components/ui/SourceTag";
import { Skeleton } from "@/components/ui/primitives";
import { formatCurrency, formatDate } from "@/lib/format";
import { frequencyLabel } from "@/lib/recurring";
import type { RecurringItem } from "@/mocks/recurring/types";

import styles from "./recurring.module.css";

const LOADING_ROWS = 4;

function SkeletonRow() {
  return (
    <tr aria-hidden="true" className={styles.skeletonRow}>
      <td className={styles.colName}>
        <span className={styles.nameCell}>
          <Skeleton width={32} height={32} radius={10} />
          <span className={styles.nameText}>
            <Skeleton width="min(180px, 70%)" height={10} />
            <Skeleton width={90} height={8} />
          </span>
        </span>
      </td>
      <td className={styles.colAverage}>
        <Skeleton width={80} height={10} />
      </td>
      <td className={styles.colFrequency}>
        <Skeleton width={96} height={10} />
      </td>
      <td className={styles.colLast}>
        <Skeleton width={80} height={10} />
      </td>
      <td className={styles.colOrigin}>
        <Skeleton width={120} height={18} />
      </td>
    </tr>
  );
}

// Recurring Table Header + Rows (Figma 102:306 e 102:334): nome, valor médio,
// frequência, última cobrança e origem (US05.03).
export default function RecurringTable({
  items,
  loading = false,
  highlightId,
}: {
  items: RecurringItem[];
  loading?: boolean;
  // Recorrência recém-confirmada, destacada na tabela.
  highlightId?: string | null;
}) {
  return (
    <table className={styles.table} aria-busy={loading}>
      <caption className="sr-only">Recorrências</caption>
      <thead className="t-overline">
        <tr>
          <th scope="col" className={styles.colName}>
            Recorrência
          </th>
          <th scope="col" className={styles.colAverage}>
            Valor médio
          </th>
          <th scope="col" className={styles.colFrequency}>
            Frequência
          </th>
          <th scope="col" className={styles.colLast}>
            Última cobrança
          </th>
          <th scope="col" className={styles.colOrigin}>
            Origem
          </th>
        </tr>
      </thead>
      <tbody>
        {loading && Array.from({ length: LOADING_ROWS }, (_, index) => <SkeletonRow key={index} />)}
        {!loading &&
          items.map((item) => (
            <tr key={item.id} className={item.id === highlightId ? styles.rowHighlight : undefined}>
              <td className={styles.colName}>
                <span className={styles.nameCell}>
                  <span className={styles.iconTile}>
                    <Icon name="repeat" size={16} />
                  </span>
                  <span className={styles.nameText}>
                    <span className="t-body-md">{item.name}</span>
                    <span className={`t-caption ${styles.muted}`}>{item.meta}</span>
                  </span>
                </span>
              </td>
              <td className={`t-num-md ${styles.colAverage}`}>
                <span className={styles.mobileLabel}>Valor médio </span>
                {formatCurrency(item.average)}
              </td>
              <td className={`t-small ${styles.colFrequency} ${styles.secondary}`}>
                {frequencyLabel(item.dayOfMonth)}
              </td>
              <td className={`t-small ${styles.colLast} ${styles.secondary}`}>
                <span className={styles.mobileLabel}>Última cobrança: </span>
                {item.lastCharge ? formatDate(item.lastCharge) : "—"}
              </td>
              <td className={styles.colOrigin}>
                <span className={styles.originCell}>
                  <SourceTag source={item.origin} />
                  <span className={`t-caption ${styles.muted}`}>{item.originNote}</span>
                </span>
              </td>
            </tr>
          ))}
      </tbody>
    </table>
  );
}
