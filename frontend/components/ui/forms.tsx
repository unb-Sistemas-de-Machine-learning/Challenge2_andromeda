import type {
  InputHTMLAttributes,
  ReactNode,
  SelectHTMLAttributes,
} from "react";

import Icon from "./Icon";
import styles from "./forms.module.css";

interface TextFieldProps
  extends Omit<InputHTMLAttributes<HTMLInputElement>, "id"> {
  id: string;
  label: string;
  helper?: string;
  // Mensagem de erro; substitui o texto de ajuda e marca o campo como inválido.
  error?: string;
}

// Campo de formulário (Field do Figma): rótulo, entrada e ajuda ou erro.
export function TextField({
  id,
  label,
  helper,
  error,
  className,
  ...inputProps
}: TextFieldProps) {
  const message = error ?? helper;
  const messageId = message ? `${id}-mensagem` : undefined;

  return (
    <div className={[styles.field, className].filter(Boolean).join(" ")}>
      <label htmlFor={id} className={`t-label ${styles.fieldLabel}`}>
        {label}
      </label>
      <input
        id={id}
        className={`${styles.input} ${error ? styles.inputError : ""}`}
        aria-invalid={error ? true : undefined}
        aria-describedby={messageId}
        {...inputProps}
      />
      {message && (
        <p
          id={messageId}
          className={`t-caption ${error ? styles.helperError : styles.helper}`}
        >
          {message}
        </p>
      )}
    </div>
  );
}

interface SelectFieldProps
  extends Omit<SelectHTMLAttributes<HTMLSelectElement>, "id"> {
  id: string;
  label: string;
  options: { value: string; label: string }[];
  helper?: string;
  error?: string;
}

// Campo de seleção (Field tipo "Select" do Figma), com seta e mesmo visual do texto.
export function SelectField({
  id,
  label,
  options,
  helper,
  error,
  className,
  ...selectProps
}: SelectFieldProps) {
  const message = error ?? helper;
  const messageId = message ? `${id}-mensagem` : undefined;

  return (
    <div className={[styles.field, className].filter(Boolean).join(" ")}>
      <label htmlFor={id} className={`t-label ${styles.fieldLabel}`}>
        {label}
      </label>
      <span className={styles.selectWrap}>
        <select
          id={id}
          className={`${styles.input} ${styles.select} ${error ? styles.inputError : ""}`}
          aria-invalid={error ? true : undefined}
          aria-describedby={messageId}
          {...selectProps}
        >
          {options.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
        <Icon name="chevron-down" size={16} className={styles.selectIcon} />
      </span>
      {message && (
        <p
          id={messageId}
          className={`t-caption ${error ? styles.helperError : styles.helper}`}
        >
          {message}
        </p>
      )}
    </div>
  );
}

// Caixa de seleção com rótulo que quebra linha (Checkbox do Figma).
export function Checkbox({
  checked,
  onChange,
  disabled,
  children,
}: {
  checked: boolean;
  onChange: (checked: boolean) => void;
  disabled?: boolean;
  children: ReactNode;
}) {
  return (
    <label className={styles.checkbox}>
      <input
        type="checkbox"
        className={styles.checkboxInput}
        checked={checked}
        disabled={disabled}
        onChange={(event) => onChange(event.target.checked)}
      />
      <span className={styles.checkboxBox} aria-hidden="true">
        <Icon name="check" size={14} />
      </span>
      <span className={`t-small ${styles.checkboxLabel}`}>{children}</span>
    </label>
  );
}

export type FormAlertTone = "error" | "warning" | "success";

const alertIcons = {
  error: "alert-triangle",
  warning: "lock",
  success: "check-circle",
} as const;

// Aviso no topo de formulários (Form Alert do Figma). Error = credenciais
// inválidas, Warning = bloqueio temporário, Success = confirmação.
export function FormAlert({
  tone,
  title,
  description,
}: {
  tone: FormAlertTone;
  title: string;
  description?: string;
}) {
  return (
    <div
      className={`${styles.formAlert} ${styles[`formAlert-${tone}`]}`}
      role={tone === "success" ? "status" : "alert"}
    >
      <Icon name={alertIcons[tone]} size={16} className={styles.formAlertIcon} />
      <div className={`t-small ${styles.formAlertText}`}>
        <p className={`t-small-strong ${styles.formAlertTitle}`}>{title}</p>
        {description && (
          <p className={styles.formAlertDescription}>{description}</p>
        )}
      </div>
    </div>
  );
}
