"use client";

import Badge from "@/components/ui/Badge";
import Icon from "@/components/ui/Icon";
import { Skeleton } from "@/components/ui/primitives";
import { formatDateShort, formatSignedCurrency } from "@/lib/format";
import {
  INCOME_CATEGORY,
  SORT_LABELS,
  isExpense,
  type SortKey,
  type SortState,
} from "@/lib/transactions";
import type { Transaction } from "@/mocks/transactions/types";

import CategoryMenu from "./CategoryMenu";
import styles from "./transactions.module.css";

const COLUMNS: { key: SortKey; label: string; className: string }[] = [
  { key: "date", label: "Data", className: styles.colDate },
  { key: "description", label: "Descrição", className: styles.colDescription },
  { key: "category", label: "Categoria", className: styles.colCategory },
  { key: "type", label: "Tipo", className: styles.colType },
  { key: "amount", label: "Valor", className: styles.colAmount },
];

// Transaction Table Header (Figma 101:251): todas as colunas são ordenáveis;
// a coluna ativa mostra a seta de direção.
function HeaderCell({
  column,
  sort,
  onSort,
  disabled,
}: {
  column: (typeof COLUMNS)[number];
  sort: SortState;
  onSort: (key: SortKey) => void;
  disabled: boolean;
}) {
  const active = sort.key === column.key;
  const icon = !active ? "sort" : sort.direction === "desc" ? "arrow-down" : "arrow-up";
  return (
    <th
      scope="col"
      className={column.className}
      aria-sort={active ? (sort.direction === "asc" ? "ascending" : "descending") : "none"}
    >
      <button
        type="button"
        className={`t-overline ${styles.sortButton} ${active ? styles.sortButtonActive : ""}`}
        onClick={() => onSort(column.key)}
        disabled={disabled}
      >
        {column.label}
        <Icon name={icon} size={12} />
        <span className="sr-only">
          {active
            ? `, ordenado ${sort.direction === "asc" ? "em ordem crescente" : "em ordem decrescente"}`
            : `, ordenar por ${SORT_LABELS[column.key]}`}
        </span>
      </button>
    </th>
  );
}

function Classification({ item }: { item: Transaction }) {
  if (item.classification === "sem-categoria") {
    return (
      <span className={`t-caption ${styles.origin}`}>
        <Icon name="clock" size={12} />
        Aguardando classificação
      </span>
    );
  }
  // Categoria vinda da API: o endpoint não informa se foi o modelo ou o usuário.
  if (item.classification === "da-api") return null;
  if (item.classification === "baixa-confianca") {
    return <Badge tone="warning">Confiança baixa · revise</Badge>;
  }
  if (item.classification === "corrigida") {
    return (
      <span className={`t-caption ${styles.origin} ${styles.originCorrected}`}>
        <Icon name="pencil" size={12} />
        Corrigida por você
      </span>
    );
  }
  return (
    <span className={`t-caption ${styles.origin}`}>
      <Icon name="sparkles" size={12} />
      Sugerida pela IA
    </span>
  );
}

function CategoryCell({
  item,
  open,
  onOpen,
  onClose,
  onSelect,
}: {
  item: Transaction;
  open: boolean;
  onOpen: () => void;
  onClose: (restoreFocus: boolean) => void;
  onSelect: (category: string) => void;
}) {
  const menuId = `categoria-menu-${item.id}`;
  const triggerId = `categoria-${item.id}`;
  const lowConfidence = item.classification === "baixa-confianca";

  // Receitas ainda não têm categorias definidas (C25) e os dados reais ainda não
  // têm API de correção: a categoria é exibida sem a opção de alterar.
  const real = item.classification === "sem-categoria" || item.classification === "da-api";
  if (item.category === INCOME_CATEGORY || real) {
    return (
      <div className={styles.categoryCell}>
        <span
          className={`t-label ${styles.categorySelect} ${styles.categorySelectStatic}`}
          title={
            real
              ? "Correção de categoria ainda não disponível"
              : "Categorias de receita ainda não definidas"
          }
        >
          {item.category}
        </span>
        <Classification item={item} />
      </div>
    );
  }

  return (
    <div className={styles.categoryCell}>
      <button
        id={triggerId}
        type="button"
        className={`t-label ${styles.categorySelect} ${lowConfidence ? styles.categorySelectWarning : ""}`}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={open ? menuId : undefined}
        aria-label={`Categoria de ${item.description}: ${item.category}. Alterar categoria`}
        onClick={() => (open ? onClose(false) : onOpen())}
      >
        {item.category}
        <Icon name="chevron-down" size={14} />
      </button>
      <Classification item={item} />
      {open && (
        <CategoryMenu
          id={menuId}
          item={item}
          onSelect={onSelect}
          onClose={(restoreFocus) => {
            onClose(restoreFocus);
            if (restoreFocus) document.getElementById(triggerId)?.focus();
          }}
        />
      )}
    </div>
  );
}

// Linha de carregamento (Skeleton Row do Figma).
function SkeletonRow() {
  return (
    <tr className={styles.skeletonRow} aria-hidden="true">
      <td className={styles.colDate}>
        <Skeleton width={40} height={10} />
      </td>
      <td className={styles.colDescription}>
        <span className={styles.description}>
          <Skeleton width="min(220px, 80%)" height={10} />
          <Skeleton width={120} height={8} />
        </span>
      </td>
      <td className={styles.colCategory}>
        <Skeleton width={120} height={20} />
      </td>
      <td className={styles.colType}>
        <Skeleton width={64} height={16} />
      </td>
      <td className={styles.colAmount}>
        <Skeleton width={96} height={10} />
      </td>
    </tr>
  );
}

const LOADING_ROWS = 8;

export default function TransactionTable({
  items,
  loading = false,
  sort,
  onSort,
  menuFor,
  onOpenMenu,
  onCloseMenu,
  onCorrect,
}: {
  items: Transaction[];
  // Estado "Carregando": cabeçalho fixo e linhas de esqueleto.
  loading?: boolean;
  sort: SortState;
  onSort: (key: SortKey) => void;
  menuFor: string | null;
  onOpenMenu: (id: string) => void;
  onCloseMenu: () => void;
  onCorrect: (item: Transaction, category: string) => void;
}) {
  return (
    <table className={styles.table} aria-busy={loading}>
      <caption className="sr-only">Lista de transações</caption>
      <thead>
        <tr>
          {COLUMNS.map((column) => (
            <HeaderCell
              key={column.key}
              column={column}
              sort={sort}
              onSort={onSort}
              disabled={loading}
            />
          ))}
        </tr>
      </thead>
      <tbody>
        {loading &&
          Array.from({ length: LOADING_ROWS }, (_, index) => <SkeletonRow key={index} />)}
        {!loading && items.map((item) => {
          const expense = isExpense(item);
          return (
            <tr key={item.id}>
              <td className={`t-small ${styles.colDate} ${styles.date}`}>
                {formatDateShort(item.date)}
              </td>
              <td className={styles.colDescription}>
                <span className={styles.description}>
                  <span className={styles.titleLine}>
                    <span className="t-body-md">{item.description}</span>
                    {item.possibleDuplicate && <Badge tone="warning">Possível duplicada</Badge>}
                  </span>
                  {item.source && (
                    <span className={`t-caption ${styles.source}`}>{item.source}</span>
                  )}
                  {item.personName && (
                    <span className={`t-caption ${styles.source}`}>
                      Pessoa física: {item.personName}
                    </span>
                  )}
                </span>
              </td>
              <td className={styles.colCategory}>
                <CategoryCell
                  item={item}
                  open={menuFor === item.id}
                  onOpen={() => onOpenMenu(item.id)}
                  onClose={onCloseMenu}
                  onSelect={(category) => onCorrect(item, category)}
                />
              </td>
              <td className={styles.colType}>
                <Badge tone={expense ? "neutral" : "success"}>
                  {expense ? "Despesa" : "Receita"}
                </Badge>
              </td>
              <td
                className={`t-num-md ${styles.colAmount} ${expense ? "" : styles.positive}`}
              >
                {formatSignedCurrency(item.amount)}
              </td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}
