import Icon from "./Icon";
import styles from "./ui.module.css";

// Números exibidos na paginação: 1 2 3 … 8, com a página atual e vizinhas.
export function pageItems(current: number, total: number): (number | "gap")[] {
  if (total <= 7) return Array.from({ length: total }, (_, index) => index + 1);
  const pages = new Set([1, total, current - 1, current, current + 1]);
  if (current <= 3) [2, 3].forEach((page) => pages.add(page));
  if (current >= total - 2) [total - 1, total - 2].forEach((page) => pages.add(page));
  const sorted = [...pages].filter((page) => page >= 1 && page <= total).sort((a, b) => a - b);
  const result: (number | "gap")[] = [];
  sorted.forEach((page, index) => {
    if (index > 0 && page - sorted[index - 1] > 1) result.push("gap");
    result.push(page);
  });
  return result;
}

// Paginação (Figma 101:404). Com uma página só, mostra apenas o intervalo.
export default function Pagination({
  page,
  pages,
  range,
  onChange,
  label = "Paginação",
}: {
  page: number;
  pages: number;
  range: string;
  onChange: (page: number) => void;
  label?: string;
}) {
  return (
    <div className={styles.pagination}>
      <p className={`t-small ${styles.paginationRange}`} aria-live="polite">
        {range}
      </p>
      {pages > 1 && (
        <nav aria-label={label} className={styles.pages}>
          <button
            type="button"
            className={styles.page}
            disabled={page === 1}
            onClick={() => onChange(page - 1)}
            aria-label="Página anterior"
          >
            <Icon name="chevron-left" size={16} />
          </button>
          {pageItems(page, pages).map((item, index) =>
            item === "gap" ? (
              <span key={`gap-${index}`} className={`t-label ${styles.pageGap}`} aria-hidden="true">
                …
              </span>
            ) : (
              <button
                key={item}
                type="button"
                className={`t-label ${styles.page}`}
                aria-current={item === page ? "page" : undefined}
                aria-label={`Página ${item}`}
                onClick={() => onChange(item)}
              >
                {item}
              </button>
            ),
          )}
          <button
            type="button"
            className={styles.page}
            disabled={page === pages}
            onClick={() => onChange(page + 1)}
            aria-label="Próxima página"
          >
            <Icon name="chevron-right" size={16} />
          </button>
        </nav>
      )}
    </div>
  );
}
