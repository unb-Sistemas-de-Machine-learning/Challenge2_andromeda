"use client";

import type { FormEvent } from "react";

import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import Icon from "@/components/ui/Icon";
import { Checkbox, FormAlert, TextField } from "@/components/ui/forms";
import {
  PASSWORD_MAX_LENGTH,
  PASSWORD_MIN_LENGTH,
  type AuthAlert,
  type RegisterErrors,
  type RegisterValues,
} from "@/lib/auth";

import styles from "./AuthForm.module.css";

interface RegisterFormProps {
  values: RegisterValues;
  onChange: (patch: Partial<RegisterValues>) => void;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void;
  onSwitchToLogin: () => void;
  errors?: RegisterErrors;
  alert?: AuthAlert | null;
  loading?: boolean;
  // O campo Nome está no protótipo, mas a API ainda não o recebe.
  showName?: boolean;
}

// Formulário de cadastro (Figma 92:334 desktop e 93:395 mobile).
export default function RegisterForm({
  values,
  onChange,
  onSubmit,
  onSwitchToLogin,
  errors = {},
  alert,
  loading = false,
  showName = true,
}: RegisterFormProps) {
  return (
    <form className={styles.form} onSubmit={onSubmit} noValidate>
      <div className={styles.heading}>
        <div className={styles.step}>
          <Badge tone="brand">Etapa 1 de 2</Badge>
          <span className={`t-caption ${styles.stepNext}`}>
            Em seguida: perfil financeiro
          </span>
        </div>
        <h1 className={`t-h1 ${styles.title}`}>Criar sua conta</h1>
        <p className={styles.subtitle}>
          <span className={styles.desktopOnly}>Leva menos de um minuto. </span>
          Depois, você informa sua renda e seus objetivos.
        </p>
      </div>

      {alert && <FormAlert {...alert} />}

      <div className={styles.fields}>
        {showName && (
          <TextField
            id="register-name"
            label="Nome *"
            value={values.name}
            onChange={(event) => onChange({ name: event.target.value })}
            error={errors.name}
            placeholder="Como você quer ser chamado"
            autoComplete="name"
            required
          />
        )}
        <TextField
          id="register-email"
          label="E-mail *"
          type="email"
          value={values.email}
          onChange={(event) => onChange({ email: event.target.value })}
          error={errors.email}
          placeholder="seu@email.com"
          autoComplete="email"
          required
        />
        <TextField
          id="register-password"
          label="Senha *"
          type="password"
          value={values.password}
          onChange={(event) => onChange({ password: event.target.value })}
          error={errors.password}
          helper={`Mínimo de ${PASSWORD_MIN_LENGTH} caracteres.`}
          placeholder="Crie uma senha"
          autoComplete="new-password"
          minLength={PASSWORD_MIN_LENGTH}
          maxLength={PASSWORD_MAX_LENGTH}
          required
        />
        <TextField
          id="register-confirm-password"
          label="Confirmar senha *"
          type="password"
          value={values.confirmPassword}
          onChange={(event) =>
            onChange({ confirmPassword: event.target.value })
          }
          error={errors.confirmPassword}
          placeholder="Repita a senha"
          autoComplete="new-password"
          maxLength={PASSWORD_MAX_LENGTH}
          required
        />
        <Checkbox
          checked={values.consentTraining}
          onChange={(consentTraining) => onChange({ consentTraining })}
        >
          Autorizo o uso dos meus dados para treinar e melhorar os modelos do
          Analisador (opcional).
        </Checkbox>
      </div>

      <Button type="submit" variant="primary" fullWidth disabled={loading}>
        {loading ? "Criando conta..." : "Criar conta"}
      </Button>

      <p className={`t-small ${styles.switch}`}>
        Já tem uma conta?
        <button type="button" className={styles.link} onClick={onSwitchToLogin}>
          Entrar
        </button>
      </p>

      <hr className={styles.divider} />

      <p className={`t-caption ${styles.securityNote}`}>
        <Icon name="shield-check" size={16} />
        Sua senha é armazenada de forma segura, nunca em texto puro. Seus dados
        financeiros são usados apenas para gerar as suas análises.
      </p>
    </form>
  );
}
