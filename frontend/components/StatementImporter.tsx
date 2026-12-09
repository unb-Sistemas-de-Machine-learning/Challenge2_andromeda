"use client";

import { FormEvent, useEffect, useRef, useState } from "react";

import { useSession } from "@/components/auth/SessionProvider";
import Badge, { type BadgeTone } from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import Card, { CardHeader } from "@/components/ui/Card";
import Icon from "@/components/ui/Icon";
import StatePanel from "@/components/ui/StatePanel";
import ui from "@/components/ui/ui.module.css";
import { isUnauthorizedError } from "@/lib/auth";
import {
  getImportTransactions,
  ImportResponse,
  listImports,
  retryImport,
  SilverTransaction,
  uploadStatement,
} from "@/lib/api";

import styles from "./StatementImporter.module.css";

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

// Rótulo curto e tom do indicador de cada estado.
const statusBadge: Record<
  string,
  { label: string; tone: BadgeTone; active?: boolean }
> = {
  received: { label: "Recebido", tone: "info", active: true },
  processing: { label: "Processando", tone: "info", active: true },
  validated: { label: "Validado", tone: "info", active: true },
  silver_ready: { label: "Pronto", tone: "brand" },
  classified: { label: "Categorizado", tone: "brand" },
  done: { label: "Concluído", tone: "success" },
  rejected: { label: "Rejeitado", tone: "warning" },
  failed: { label: "Falha", tone: "danger" },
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

function formatSize(bytes: number) {
  return `${(bytes / 1024 / 1024).toFixed(2).replace(".", ",")} MiB`;
}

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
  const [sending, setSending] = useState(false);
  const [rowsLoading, setRowsLoading] = useState(false);
  const [rowsOpen, setRowsOpen] = useState(true);
  // Estado da lista, separado das mensagens das ações do usuário.
  const [loaded, setLoaded] = useState(false);
  const [listError, setListError] = useState("");
  const { expire } = useSession();
  const transactionsRef = useRef<HTMLDivElement>(null);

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

  // Leva o usuário à tabela quando ele pede os lançamentos.
  useEffect(() => {
    if (rowsLoading) {
      transactionsRef.current?.scrollIntoView({
        behavior: "smooth",
        block: "start",
      });
    }
  }, [rowsLoading]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!file || busy) return;

    setBusy(true);
    setSending(true);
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
      setSending(false);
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
    setRowsLoading(true);
    setRowsOpen(true);
    setError("");
    setSelected("");
    setRows([]);

    try {
      setRows(await getImportTransactions(id));
      setSelected(id);
    } catch (e) {
      handleError(e, "Falha na consulta.");
    } finally {
      setRowsLoading(false);
      setBusy(false);
    }
  }

  const showTransactions = rowsLoading || Boolean(selected);

  return (
    <div className={styles.root}>
      {/* Formulário */}
      <Card labelledBy="import-form-title">
        <CardHeader
          id="import-form-title"
          title="Nova importação"
          subtitle="Os lançamentos serão preparados para categorização."
        />

        <form onSubmit={submit} className={styles.form}>
          <div className={`${styles.field} ${styles.account}`}>
            <label htmlFor="account-key" className={`t-label ${styles.label}`}>
              Identificação da conta ou cartão
            </label>
            <input
              id="account-key"
              className={`t-body ${styles.input}`}
              value={account}
              onChange={(e) => setAccount(e.target.value)}
              maxLength={80}
              required
              placeholder="Ex.: nubank-conta-principal"
            />
            <p className={`t-caption ${styles.hint}`}>
              Use sempre a mesma identificação para esta conta. Para outro
              cartão ou conta, use outra.
            </p>
          </div>

          <div className={styles.field}>
            <label htmlFor="reference-year" className={`t-label ${styles.label}`}>
              Ano de referência{" "}
              <span className={styles.optional}>(opcional)</span>
            </label>
            <input
              id="reference-year"
              className={`t-body ${styles.input}`}
              type="number"
              min="1900"
              max="2100"
              value={year}
              onChange={(e) => setYear(e.target.value)}
              placeholder="Ex.: 2026"
            />
            <p className={`t-caption ${styles.hint}`}>
              Para datas sem ano. Também vale ao tentar novamente um arquivo
              rejeitado.
            </p>
          </div>

          <div className={`${styles.field} ${styles.fileField}`}>
            <span className={`t-label ${styles.label}`}>
              Extrato em PDF, OFX ou CSV
            </span>
            <label
              htmlFor="statement-file"
              className={`${styles.dropzone} ${file ? styles.dropzoneSelected : ""}`}
            >
              <span className={`${ui.iconTile} ${ui["iconTile-surface"]}`} style={{ width: 40, height: 40 }}>
                <Icon name={file ? "file-text" : "upload"} size={20} />
              </span>
              <span className={styles.dropzoneText}>
                <span className={`t-body-md ${styles.fileName}`}>
                  {file ? file.name : "Nenhum arquivo escolhido"}
                </span>
                <span className={`t-caption ${styles.hint}`}>
                  {file ? formatSize(file.size) : "PDF, OFX ou CSV"}
                </span>
              </span>
              <span className={`t-small-strong ${styles.dropzoneAction}`}>
                {file ? "Trocar arquivo" : "Escolher arquivo"}
              </span>
              <input
                id="statement-file"
                className="sr-only"
                type="file"
                accept=".pdf,.ofx,.csv"
                required
                onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              />
            </label>
            <p className={`t-caption ${styles.hint}`}>
              Até 10 MiB. PDF precisa ter texto selecionável e um layout
              suportado.
            </p>
          </div>

          <div className={styles.formFooter}>
            <Button
              type="submit"
              variant="primary"
              icon="upload"
              className={styles.submit}
              disabled={busy}
            >
              {sending ? "Enviando…" : "Enviar extrato"}
            </Button>
          </div>
        </form>

        {message && (
          <div className={`${styles.banner} ${styles["banner-success"]}`} role="status">
            <Icon name="check-circle" size={20} />
            <p className={`t-small ${styles.bannerText}`}>{message}</p>
          </div>
        )}

        {error && (
          <div className={`${styles.banner} ${styles["banner-danger"]}`} role="alert">
            <Icon name="alert-triangle" size={20} />
            <p className={`t-small ${styles.bannerText}`}>{error}</p>
          </div>
        )}
      </Card>

      {/* Suas importações */}
      <Card labelledBy="imports-title">
        <CardHeader
          id="imports-title"
          title="Suas importações"
          subtitle="Atualizado automaticamente a cada poucos segundos."
          aside={
            loaded ? <Badge tone="neutral">{imports.length}</Badge> : undefined
          }
        />

        {listError && loaded && (
          <div className={`${styles.banner} ${styles["banner-warning"]}`} role="alert">
            <Icon name="alert-triangle" size={20} />
            <p className={`t-small ${styles.bannerText}`}>{listError}</p>
          </div>
        )}

        {!loaded && !listError && (
          <div className={styles.skeletonStack} role="status" aria-label="Carregando importações">
            {[0, 1, 2].map((n) => (
              <div key={n} className={styles.skeletonRow}>
                <span className={ui.skeleton} style={{ width: "40%", height: 16 }} />
                <span className={ui.skeleton} style={{ width: "65%", height: 12 }} />
                <span className={ui.skeleton} style={{ width: "100%", height: 36 }} />
              </div>
            ))}
          </div>
        )}

        {!loaded && listError && (
          <StatePanel
            icon="alert-triangle"
            tone="danger"
            title="Não foi possível carregar as importações"
            role="alert"
          >
            {listError}
          </StatePanel>
        )}

        {loaded && !imports.length && (
          <StatePanel icon="upload" title="Nenhum arquivo recebido">
            Envie seu primeiro extrato no formulário acima para começar.
          </StatePanel>
        )}

        {loaded && imports.length > 0 && (
          <ul className={styles.list}>
            {imports.map((item) => {
              const badge = statusBadge[item.status] ?? {
                label: item.status,
                tone: "neutral" as BadgeTone,
              };
              const canInspect = ["silver_ready", "classified", "done"].includes(item.status);
              const canRetry = ["received", "failed", "rejected"].includes(item.status);

              return (
                <li
                  key={item.import_id}
                  className={`${styles.item} ${selected === item.import_id ? styles.itemSelected : ""}`}
                >
                  <div className={styles.itemTop}>
                    <span className={`${ui.iconTile} ${ui["iconTile-brand"]}`} style={{ width: 40, height: 40 }}>
                      <Icon name="file-text" size={20} />
                    </span>
                    <div className={styles.itemTitle}>
                      <h3 className="t-h3">{item.account_key}</h3>
                      <p className={`t-caption ${styles.itemHint}`}>
                        {labels[item.status] ?? item.status}
                      </p>
                    </div>
                    <div className={styles.badges}>
                      <Badge tone="neutral">{item.source.toUpperCase()}</Badge>
                      <Badge tone={badge.tone}>
                        {badge.active && <span className={styles.dot} aria-hidden="true" />}
                        {badge.label}
                      </Badge>
                    </div>
                  </div>

                  {item.rows_total !== null && (
                    <dl className={styles.stats}>
                      <div className={styles.stat}>
                        <dt className="t-caption">Lidos</dt>
                        <dd className="t-num-md">{item.rows_total}</dd>
                      </div>
                      <div className={styles.stat}>
                        <dt className="t-caption">Novos</dt>
                        <dd className="t-num-md">{item.rows_inserted ?? "—"}</dd>
                      </div>
                      <div className={styles.stat}>
                        <dt className="t-caption">Já conhecidos</dt>
                        <dd className="t-num-md">{item.rows_duplicate ?? "—"}</dd>
                      </div>
                    </dl>
                  )}

                  {item.error_code && (
                    <div className={`${styles.banner} ${styles["banner-danger"]}`}>
                      <Icon name="alert-triangle" size={20} />
                      <p className={`t-small ${styles.bannerText}`}>
                        {errors[item.error_code] ?? "Arquivo não processado."}
                      </p>
                    </div>
                  )}

                  {(canInspect || canRetry) && (
                    <div className={styles.itemActions}>
                      {canInspect && (
                        <Button
                          size="sm"
                          variant="secondary"
                          icon="transactions"
                          disabled={busy}
                          onClick={() => inspect(item.import_id)}
                        >
                          Ver lançamentos
                        </Button>
                      )}
                      {canRetry && (
                        <Button
                          size="sm"
                          variant="secondary"
                          icon="repeat"
                          disabled={busy}
                          onClick={() => retry(item)}
                        >
                          Tentar novamente
                        </Button>
                      )}
                    </div>
                  )}
                </li>
              );
            })}
          </ul>
        )}
      </Card>

      {/* Lançamentos preparados */}
      {showTransactions && (
        <div ref={transactionsRef}>
          <Card labelledBy="transactions-title">
            <CardHeader
              id="transactions-title"
              title="Lançamentos preparados"
              subtitle={
                rowsLoading
                  ? "Carregando lançamentos…"
                  : `${rows.length} ${rows.length === 1 ? "lançamento" : "lançamentos"}`
              }
              aside={
                <Button
                  size="sm"
                  variant="ghost"
                  icon="chevron-down"
                  className={`${styles.toggle} ${rowsOpen ? styles.toggleOpen : ""}`}
                  aria-expanded={rowsOpen}
                  aria-controls="transactions-body"
                  onClick={() => setRowsOpen((open) => !open)}
                >
                  {rowsOpen ? "Ocultar" : "Mostrar"}
                </Button>
              }
            />

            {rowsOpen && (
              <div id="transactions-body" className={styles.collapsible}>

            <div className={ui.disclaimer}>
              <Icon name="info" size={16} />
              <p className="t-small">
                Ganhos e despesas seguem o sinal do valor. Despesas para pessoas
                físicas ficam sem categoria e são agrupadas pelo destinatário.
              </p>
            </div>

            {rowsLoading && (
              <div className={styles.skeletonStack} role="status" aria-label="Carregando lançamentos">
                {[0, 1, 2, 3, 4].map((n) => (
                  <span key={n} className={ui.skeleton} style={{ width: "100%", height: 36 }} />
                ))}
              </div>
            )}

            {!rowsLoading && selected && rows.length === 0 && (
              <StatePanel icon="file-text" title="Nenhum lançamento nesta importação">
                O arquivo foi processado, mas não há lançamentos para exibir.
              </StatePanel>
            )}

            {!rowsLoading && rows.length > 0 && (
              <div className={styles.tableWrap}>
                <table className={`t-body ${styles.table}`}>
                  <thead>
                    <tr>
                      <th scope="col" className="t-overline">Data</th>
                      <th scope="col" className="t-overline">Método</th>
                      <th scope="col" className="t-overline">Descrição</th>
                      <th scope="col" className={`t-overline ${styles.num}`}>Valor (R$)</th>
                      <th scope="col" className="t-overline">Categoria</th>
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((row) => (
                      <tr key={row.transaction_id}>
                        <td className={styles.nowrap}>
                          {row.data.split("-").reverse().join("/")}
                        </td>
                        <td className={styles.nowrap}>
                          {row.method ?? <span className={styles.empty}>—</span>}
                        </td>
                        <td className={styles.description}>
                          {row.description}
                          {row.person_name && <small> · Pessoa: {row.person_name}</small>}
                        </td>
                        <td
                          className={`t-num-md ${styles.num} ${row.valor.trim().startsWith("-") ? styles.negative : ""}`}
                        >
                          {row.valor.replace(".", ",")}
                        </td>
                        <td>
                          {row.categoria ?? (
                            row.classified && row.person_counterparty_id
                              ? <Badge tone="info">Pessoa física · sem categoria</Badge>
                              : <Badge tone="warning">Aguardando classificação</Badge>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
              </div>
            )}
          </Card>
        </div>
      )}
    </div>
  );
}
