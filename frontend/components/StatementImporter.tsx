
"use client";

import { FormEvent, useEffect, useState } from "react";

import { useSession } from "@/components/auth/SessionProvider";
import { isUnauthorizedError } from "@/lib/auth";
import {
  getImportTransactions,
  ImportResponse,
  listImports,
  retryImport,
  SilverTransaction,
  uploadStatement,
} from "@/lib/api";

const labels: Record<string, string> = {
  received: "Recebido, aguardando processamento",
  processing: "Em processamento",
  validated: "Validado",
  silver_ready: "Pronto para categorização",
  classified: "Categorizado",
  done: "Concluído",
  rejected: "Arquivo rejeitado",
  failed: "Falha no processamento",
};

const errors: Record<string, string> = {
  INVALID_OR_UNSUPPORTED_FILE:
    "Confira o formato, as datas e os valores do arquivo.",
  PDF_REQUIRES_REVIEW:
    "Este layout PDF ainda exige revisão e não pode ser processado automaticamente. Use CSV ou OFX.",
  INVALID_SILVER_FIELDS:
    "Há campos incompatíveis com o formato de transações aceito.",
  CHECKSUM_MISMATCH:
    "O arquivo armazenado não corresponde ao conteúdo recebido. Contate o responsável pelo sistema.",
  SOURCE_ID_CONFLICT:
    "Um identificador do banco aparece com dados diferentes. Confira o extrato.",
  PIPELINE_ERROR:
    "O processamento foi interrompido. Você pode tentar novamente.",
};

export default function StatementImporter() {
  const [imports, setImports] = useState<ImportResponse[]>([]);
  const [file, setFile] = useState<File | null>(null);
  const [account, setAccount] = useState("");
  const [year, setYear] = useState("");
  const [rows, setRows] = useState<SilverTransaction[]>([]);
  const [selected, setSelected] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  // Estado da lista, separado das mensagens das ações do usuário.
  const [loaded, setLoaded] = useState(false);
  const [listError, setListError] = useState("");
  const { expire } = useSession();

  // Sessão expirada (401) volta para o login; os demais erros ficam na tela.
  function handleError(e: unknown, fallback: string) {
    if (isUnauthorizedError(e)) {
      void expire();
      return;
    }
    setError(e instanceof Error ? e.message : fallback);
  }

    useEffect(() => {
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout>;

    async function refresh() {
      try {
        const data = await listImports();

        if (!cancelled) {
          setImports(data);
          setLoaded(true);
          setListError("");
        }
      } catch (e) {
        if (cancelled) return;

        if (isUnauthorizedError(e)) {
          void expire();
          return;
        }

        setListError(
          "Não foi possível atualizar as importações. Tentando de novo em instantes.",
        );
      }

      if (!cancelled) {
        timer = setTimeout(refresh, 5000);
      }
    }

    refresh();

    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [expire]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!file || busy) return;

    setBusy(true);
    setError("");
    setMessage("");

    try {
      const received = await uploadStatement(file, account, year);

      setMessage(
        (received.status === "received"
          ? "Arquivo recebido. Acompanhe o processamento abaixo."
          : "Este arquivo já foi recebido. Consulte o resultado abaixo.") +
          // dispatch "pending": a API guardou o arquivo, mas o Airflow não aceitou
          // o disparo; a DAG raw_to_silver busca pendentes quando voltar.
          (received.dispatch === "pending"
            ? " O processamento ainda não começou porque o serviço de processamento não respondeu; ele será retomado automaticamente quando o serviço estiver disponível."
            : ""),
      );

      setImports(await listImports());
    } catch (e) {
      handleError(e, "Falha no envio.");
    } finally {
      setBusy(false);
    }
  }

  async function retry(item: ImportResponse) {
    setBusy(true);
    setError("");

    try {
      await retryImport(
        item.import_id,
        item.status === "received" ? undefined : year,
      );

      setMessage("Reprocessamento solicitado.");
      setImports(await listImports());
    } catch (e) {
      handleError(e, "Falha ao solicitar reprocessamento.");
    } finally {
      setBusy(false);
    }
  }

  async function inspect(id: string) {
    setBusy(true);
    setError("");
    setSelected("");
    setRows([]);

    try {
      setRows(await getImportTransactions(id));
      setSelected(id);
    } catch (e) {
      handleError(e, "Falha na consulta.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="statement-importer">
      <h2>Importar extrato</h2>

      <p>
        Envie PDF, OFX ou CSV. Os lançamentos serão preparados para
        categorização.
      </p>

      <form onSubmit={submit} className="auth-form">
        <div className="form-group">
          <label htmlFor="account-key">
            Identificação da conta ou cartão
          </label>

          <input
            id="account-key"
            value={account}
            onChange={(e) => setAccount(e.target.value)}
            maxLength={80}
            required
            placeholder="Ex.: nubank-conta-principal"
          />

          <small>
            Use sempre a mesma identificação para esta conta. Para outro cartão
            ou conta, use outra.
          </small>
        </div>

        <div className="form-group">
          <label htmlFor="statement-file">
            Extrato em PDF, OFX ou CSV
          </label>

          <input
            id="statement-file"
            type="file"
            accept=".pdf,.ofx,.csv"
            required
            onChange={(e) => setFile(e.target.files?.[0] ?? null)}
          />

          <small>
            Até 10 MiB. PDF precisa ter texto selecionável e um layout
            suportado.
          </small>
        </div>

        <div className="form-group">
          <label htmlFor="reference-year">
            Ano para datas sem ano (opcional)
          </label>

          <input
            id="reference-year"
            type="number"
            min="1900"
            max="2100"
            value={year}
            onChange={(e) => setYear(e.target.value)}
          />

          <small>
            Também será usado ao tentar novamente um arquivo rejeitado.
          </small>
        </div>

        <button className="primary-button" disabled={busy}>
          {busy ? "Aguarde..." : "Enviar extrato"}
        </button>
      </form>

      {message && (
        <p className="message success-message" role="status">
          {message}
        </p>
      )}

      {error && (
        <p className="message error-message" role="alert">
          {error}
        </p>
      )}

      <h3>Suas importações</h3>
      {listError && (
        <p className="message error-message" role="alert">
          {listError}
        </p>
      )}
      {!loaded && !listError && <p role="status">Carregando importações…</p>}
      {loaded && !imports.length && <p>Nenhum arquivo recebido.</p>}
      <ul className="import-list">
        {imports.map((item) => (
          <li key={item.import_id}>
            <strong>
              {item.account_key} — {item.source.toUpperCase()}
            </strong>

            <p>{labels[item.status] ?? item.status}</p>

            {item.rows_total !== null && (
              <p>
                {item.rows_total} lançamentos lidos; {item.rows_inserted} novos;{" "}
                {item.rows_duplicate} já conhecidos.
              </p>
            )}

            {item.error_code && (
              <p className="message error-message">
                {errors[item.error_code] ?? "Arquivo não processado."}
              </p>
            )}

            {["silver_ready", "classified", "done"].includes(item.status) && (
              <button
                type="button"
                className="secondary-button"
                disabled={busy}
                onClick={() => inspect(item.import_id)}
              >
                Ver lançamentos
              </button>
            )}

            {["received", "failed", "rejected"].includes(item.status) && (
              <button
                type="button"
                className="secondary-button"
                disabled={busy}
                onClick={() => retry(item)}
              >
                Tentar novamente
              </button>
            )}
          </li>
        ))}
      </ul>

      {selected && (
        <div className="transaction-table">
          <h3>Lançamentos preparados</h3>
          <p>
            As categorias ainda não são atribuídas nesta etapa.
            Quando houver um modelo classificador configurado,
            elas serão exibidas aqui.
          </p>
          <table>
            <thead>
              <tr>
                <th>Data</th>
                <th>Método</th>
                <th>Descrição</th>
                <th>Valor (R$)</th>
                <th>Categoria</th>
              </tr>
            </thead>

            <tbody>
              {rows.map((row) => (
                <tr key={row.transaction_id}>
                  <td>{row.data.split("-").reverse().join("/")}</td>
                  <td>{row.method ?? "—"}</td>
                  <td>{row.description}</td>
                  <td>{row.valor.replace(".", ",")}</td>
                  <td>{row.categoria ?? "Aguardando classificação"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
