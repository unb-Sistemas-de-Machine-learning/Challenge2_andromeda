"use client";

import { useEffect, useRef, type KeyboardEvent } from "react";

import Icon from "@/components/ui/Icon";
import { EXPENSE_CATEGORIES } from "@/lib/transactions";
import type { Transaction } from "@/mocks/transactions/types";

import styles from "./transactions.module.css";

// Category Menu (Figma 101:523): corrige a categoria de uma transação
// (US03.03/US05.01). Categorias provisórias (C6).
export default function CategoryMenu({
  item,
  id,
  onSelect,
  onClose,
}: {
  item: Transaction;
  id: string;
  onSelect: (category: string) => void;
  // Fecha o menu; `restoreFocus` devolve o foco ao botão da categoria.
  onClose: (restoreFocus: boolean) => void;
}) {
  const menuRef = useRef<HTMLDivElement>(null);
  const closeRef = useRef(onClose);

  useEffect(() => {
    closeRef.current = onClose;
  }, [onClose]);

  // Ao abrir: foco na categoria atual e fechamento ao clicar fora.
  useEffect(() => {
    const menu = menuRef.current;
    const selected =
      menu?.querySelector<HTMLButtonElement>('[aria-checked="true"]') ??
      menu?.querySelector<HTMLButtonElement>('[role="menuitemradio"]');
    selected?.focus({ preventScroll: true });

    function handlePointer(event: PointerEvent) {
      const wrapper = menu?.parentElement;
      if (wrapper && !wrapper.contains(event.target as Node)) closeRef.current(false);
    }
    document.addEventListener("pointerdown", handlePointer);
    return () => document.removeEventListener("pointerdown", handlePointer);
  }, []);

  function handleKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    const options = Array.from(
      menuRef.current?.querySelectorAll<HTMLButtonElement>('[role="menuitemradio"]') ?? [],
    );
    const index = options.indexOf(document.activeElement as HTMLButtonElement);
    if (event.key === "Escape" || event.key === "Tab") {
      if (event.key === "Escape") event.preventDefault();
      onClose(event.key === "Escape");
    } else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      const delta = event.key === "ArrowDown" ? 1 : -1;
      options[(index + delta + options.length) % options.length]?.focus();
    } else if (event.key === "Home" || event.key === "End") {
      event.preventDefault();
      options[event.key === "Home" ? 0 : options.length - 1]?.focus();
    }
  }

  const confidence = item.classification === "baixa-confianca" ? " (confiança baixa)" : "";

  return (
    <div
      ref={menuRef}
      id={id}
      role="menu"
      aria-label={`Alterar categoria de ${item.description}`}
      className={styles.menu}
      onKeyDown={handleKeyDown}
    >
      <div className={styles.menuHeader}>
        <p className={`t-overline ${styles.menuOverline}`}>Alterar categoria</p>
        {item.aiCategory && (
          <p className={`t-caption ${styles.menuSuggestion}`}>
            Sugestão da IA: {item.aiCategory}
            {confidence}
          </p>
        )}
      </div>
      {EXPENSE_CATEGORIES.map((category) => {
        const selected = category === item.category;
        return (
          <button
            key={category}
            type="button"
            role="menuitemradio"
            aria-checked={selected}
            className={`t-small ${styles.menuItem} ${selected ? styles.menuItemSelected : ""}`}
            onClick={() => onSelect(category)}
          >
            <span>{category}</span>
            {selected && <Icon name="check" size={16} />}
          </button>
        );
      })}
      <div className={styles.menuDivider} role="separator" />
      <p className={`t-caption ${styles.menuFootnote}`}>
        <Icon name="info" size={14} />
        A correção vale para as próximas classificações e não altera transações anteriores.
      </p>
    </div>
  );
}
