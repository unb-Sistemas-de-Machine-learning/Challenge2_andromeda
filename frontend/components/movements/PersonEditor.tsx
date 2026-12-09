"use client";

import { useState, type FormEvent } from "react";
import Button from "@/components/ui/Button";
import { useSession } from "@/components/auth/SessionProvider";
import {
  assignTransactionPerson,
  unlinkTransactionPerson,
  type PersonTransaction,
} from "@/lib/api";
import { isUnauthorizedError } from "@/lib/auth";
import styles from "./movements.module.css";

export default function PersonEditor({
  row,
  names,
  onSave,
}: {
  row: PersonTransaction;
  names: string[];
  onSave: (
    id: string,
    person: { pessoa_id: string | null; pessoa_nome: string | null },
  ) => void;
}) {
  const { expire } = useSession();
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState(row.pessoa_nome ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const fieldId = `person-${row.transaction_id}`;

  async function save(remove = false) {
    setBusy(true);
    setError("");
    try {
      const person = remove
        ? (await unlinkTransactionPerson(row.transaction_id),
          { pessoa_id: null, pessoa_nome: null })
        : await assignTransactionPerson(row.transaction_id, name.trim());
      onSave(row.transaction_id, person);
      setEditing(false);
    } catch (cause) {
      if (isUnauthorizedError(cause)) {
        void expire();
        return;
      }
      setError(
        "Não foi possível salvar. Sua identificação anterior foi mantida. Tente novamente.",
      );
    } finally {
      setBusy(false);
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    void save();
  }

  if (!editing)
    return (
      <div className={styles.personCell}>
        <span>{row.pessoa_nome ?? "Não identificada"}</span>
        <Button
          size="sm"
          variant="ghost"
          onClick={() => {
            setName(row.pessoa_nome ?? "");
            setError("");
            setEditing(true);
          }}
          aria-label={`${row.pessoa_id ? "Alterar" : "Identificar"} pessoa: ${row.description}`}
        >
          {row.pessoa_id ? "Alterar pessoa" : "Identificar pessoa"}
        </Button>
      </div>
    );

  return (
    <form className={styles.editor} onSubmit={submit} aria-busy={busy}>
      <label htmlFor={fieldId}>Nome da pessoa física</label>
      <input
        id={fieldId}
        value={name}
        onChange={(event) => setName(event.target.value)}
        required
        maxLength={160}
        autoFocus
        disabled={busy}
        list={`${fieldId}-names`}
        aria-describedby={`${fieldId}-help`}
      />
      <datalist id={`${fieldId}-names`}>
        {names.map((value) => (
          <option key={value} value={value} />
        ))}
      </datalist>
      <small id={`${fieldId}-help`}>
        Use o mesmo nome para reunir os lançamentos. Para homônimos, acrescente
        uma identificação, como “João (irmão)”.
      </small>
      <div className={styles.actions}>
        <Button
          type="submit"
          size="sm"
          variant="primary"
          disabled={busy || !name.trim()}
        >
          {busy ? "Salvando…" : "Salvar"}
        </Button>
        <Button size="sm" disabled={busy} onClick={() => setEditing(false)}>
          Cancelar
        </Button>
        {row.pessoa_id && (
          <Button size="sm" disabled={busy} onClick={() => void save(true)}>
            Desvincular
          </Button>
        )}
      </div>
      {error && (
        <p className={styles.error} role="alert">
          {error}
        </p>
      )}
    </form>
  );
}
