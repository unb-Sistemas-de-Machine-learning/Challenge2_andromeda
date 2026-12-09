"use client";

import { useEffect, useRef, useState } from "react";
import ProfileQuestionnaire from "@/components/ProfileQuestionnaire";
import { useSession } from "@/components/auth/SessionProvider";
import Button from "@/components/ui/Button";
import type { ProfileAssessment } from "@/lib/api";
import styles from "./QuestionnaireModal.module.css";

export default function QuestionnaireModal({
  first,
  onClose,
  onSaved,
}: {
  first: boolean;
  onClose: () => void;
  onSaved: (assessment: ProfileAssessment) => void;
}) {
  const { user } = useSession();
  const dialog = useRef<HTMLDialogElement>(null);
  const confirmation = useRef<HTMLDivElement>(null);
  const [dirty, setDirty] = useState(false);
  const [busy, setBusy] = useState(false);
  const [confirmClose, setConfirmClose] = useState(false);

  useEffect(() => {
    const element = dialog.current!;
    const previous = document.activeElement as HTMLElement | null;
    const overflow = document.body.style.overflow;
    element.showModal();
    document.body.style.overflow = "hidden";
    return () => {
      element.close();
      document.body.style.overflow = overflow;
      previous?.focus();
    };
  }, []);

  useEffect(() => {
    if (confirmClose) confirmation.current?.focus();
  }, [confirmClose]);

  function requestClose() {
    if (busy) return;
    if (dirty) setConfirmClose(true);
    else onClose();
  }

  return (
    <dialog
      ref={dialog}
      className={styles.dialog}
      aria-labelledby="questionnaire-modal-title"
      aria-describedby="questionnaire-modal-description"
      onCancel={(event) => {
        event.preventDefault();
        requestClose();
      }}
      onClick={(event) => {
        if (event.target !== event.currentTarget) return;
        const rect = event.currentTarget.getBoundingClientRect();
        if (
          event.clientX < rect.left ||
          event.clientX > rect.right ||
          event.clientY < rect.top ||
          event.clientY > rect.bottom
        )
          requestClose();
      }}
    >
      <header className={styles.header}>
        <div>
          <h2 id="questionnaire-modal-title">
            {first ? "Fazer primeiro questionário" : "Refazer questionário"}
          </h2>
          <p id="questionnaire-modal-description">
            Responda sobre seus hábitos. Ao salvar, seu perfil e histórico serão
            atualizados aqui.
          </p>
        </div>
        <Button
          icon="x"
          variant="ghost"
          disabled={busy}
          onClick={requestClose}
          aria-label="Fechar questionário"
        >
          Fechar
        </Button>
      </header>
      {confirmClose && (
        <div
          ref={confirmation}
          tabIndex={-1}
          role="alert"
          className={styles.confirmation}
        >
          <p>
            <strong>Descartar as respostas não salvas?</strong> Seu perfil atual
            será mantido.
          </p>
          <div>
            <Button variant="primary" onClick={() => setConfirmClose(false)}>
              Continuar respondendo
            </Button>
            <Button onClick={onClose}>Descartar e fechar</Button>
          </div>
        </div>
      )}
      <div className={styles.body} inert={confirmClose || undefined}>
        <ProfileQuestionnaire
          userId={user.user_id}
          embedded
          onSaved={onSaved}
          onDirtyChange={setDirty}
          onBusyChange={setBusy}
        />
      </div>
    </dialog>
  );
}
