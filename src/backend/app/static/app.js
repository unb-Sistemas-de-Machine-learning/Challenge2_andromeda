const $ = (id) => document.getElementById(id);
let preview = null;
let busy = false;
let databaseReady = false;

function status(message, error = false) {
  $("status").textContent = message;
  $("status").className = error ? "error" : "";
}

async function responseData(response) {
  const body = await response.json();
  if (!response.ok) {
    const detail = Array.isArray(body.detail)
      ? body.detail.map((e) => `${e.campo}: ${e.mensagem}`).join("; ")
      : body.detail;
    throw new Error(detail || "Não foi possível concluir a operação.");
  }
  return body;
}

function changed() {
  $("confirmed").checked = false;
  $("count").textContent = `${$("rows").children.length} lançamentos`;
  $("save").disabled =
    busy || !databaseReady || $("rows").children.length === 0;
}

function addRow(item = { data: "", destinatario: "", valor: "" }) {
  const tr = document.createElement("tr");
  for (const [name, type, label] of [
    ["data", "date", "Data"],
    ["destinatario", "text", "Destinatário"],
    ["valor", "text", "Valor"],
  ]) {
    const td = document.createElement("td");
    const input = document.createElement("input");
    input.type = type;
    input.dataset.field = name;
    input.setAttribute("aria-label", label);
    input.required = true;
    input.value = name === "valor" ? item[name].replace(".", ",") : item[name];
    if (name === "destinatario") input.maxLength = 255;
    if (name === "data") {
      input.min = "1900-01-01";
      input.max = "2100-12-31";
    }
    if (name === "valor") {
      input.inputMode = "decimal";
      input.pattern = "[+-]?[0-9]+([,.][0-9]{1,2})?";
      input.title = "Sem separador de milhar. Ex.: 1234,56 ou -20,00";
    }
    input.addEventListener("input", changed);
    td.append(input);
    tr.append(td);
  }
  const td = document.createElement("td");
  const remove = document.createElement("button");
  remove.type = "button";
  remove.textContent = "Remover";
  remove.addEventListener("click", () => {
    tr.remove();
    changed();
  });
  td.append(remove);
  tr.append(td);
  $("rows").append(tr);
  changed();
}

function lock(value) {
  busy = value;
  for (const element of document.querySelectorAll("button, input"))
    element.disabled = value;
  if (!value)
    $("save").disabled = !databaseReady || $("rows").children.length === 0;
}

function showSaved(result, alreadyImported = false) {
  $("saved-summary").textContent = alreadyImported
    ? `Este arquivo já está no MySQL: ${result.transacoes.length} lançamentos na importação #${result.id}. Nenhum registro foi duplicado.`
    : `${result.transacoes.length} lançamentos gravados no MySQL. Importação #${result.id}.`;
  $("saved-link").href = `/api/extratos/${result.id}`;
  $("saved-rows").replaceChildren();
  for (const item of result.transacoes) {
    const tr = document.createElement("tr");
    for (const value of [
      item.data.split("-").reverse().join("/"),
      item.destinatario,
      item.valor.replace(".", ","),
    ]) {
      const td = document.createElement("td");
      td.textContent = value;
      tr.append(td);
    }
    $("saved-rows").append(tr);
  }
  $("success").hidden = false;
  $("review").hidden = true;
  preview = null;
  status(alreadyImported ? "Arquivo já importado." : "Importação concluída.");
  $("success").scrollIntoView({ behavior: "smooth" });
}

$("arquivo").addEventListener("change", () => {
  preview = null;
  $("review").hidden = true;
  $("success").hidden = true;
  status("");
});

$("upload-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (busy) return;
  const form = new FormData();
  form.append("arquivo", $("arquivo").files[0]);
  if ($("ano").value) form.append("ano_referencia", $("ano").value);
  preview = null;
  $("review").hidden = true;
  $("success").hidden = true;
  lock(true);
  status("Analisando o arquivo e importando transações…");
  try {
    const result = await responseData(
      await fetch("/api/extratos/importar", { method: "POST", body: form }),
    );
    if (result.importacao) {
      showSaved(result.importacao, result.status === "ja_importado");
      return;
    }
    preview = result.extracao;
    $("rows").replaceChildren();
    preview.transacoes.forEach(addRow);
    $("warnings").replaceChildren();
    for (const message of preview.avisos) {
      const li = document.createElement("li");
      li.textContent = message;
      $("warnings").append(li);
    }
    $("review").hidden = false;
    status(
      `${preview.paginas} página(s) lida(s). Este layout exige revisão: confira os lançamentos abaixo antes de salvar no MySQL.`,
    );
    $("review").scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (error) {
    status(error.message || "Falha ao enviar o arquivo.", true);
  } finally {
    lock(false);
  }
});

$("add-row").addEventListener("click", () => addRow());
$("save-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!preview || busy || !databaseReady || !$("confirmed").checked) return;
  const transactions = [...$("rows").children].map((tr) =>
    Object.fromEntries(
      [...tr.querySelectorAll("input")].map((input) => [
        input.dataset.field,
        input.dataset.field === "valor"
          ? input.value.trim().replace(",", ".")
          : input.value.trim(),
      ]),
    ),
  );
  lock(true);
  status("Salvando transações…");
  try {
    const result = await responseData(
      await fetch("/api/extratos", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          arquivo_sha256: preview.arquivo_sha256,
          transacoes: transactions,
          revisado: true,
        }),
      }),
    );
    showSaved(result);
  } catch (error) {
    status(
      error.message || "Falha ao salvar. Suas alterações continuam na tela.",
      true,
    );
  } finally {
    lock(false);
  }
});

async function checkDatabase() {
  const notice = $("connection-notice");
  try {
    const result = await responseData(await fetch("/api/status"));
    databaseReady = result.banco_disponivel === true;
    notice.hidden = databaseReady;
    if (!databaseReady) {
      notice.textContent =
        "O MySQL não está disponível. Abra Iniciar Andromeda.cmd para preparar o banco local ou confira a configuração no README. ";
      const retry = document.createElement("button");
      retry.type = "button";
      retry.className = "secondary";
      retry.textContent = "Verificar conexão novamente";
      retry.addEventListener("click", checkDatabase);
      notice.append(retry);
    }
  } catch {
    databaseReady = false;
    notice.hidden = false;
    notice.textContent =
      "O servidor não respondeu. Abra Iniciar Andromeda.cmd na pasta do projeto.";
  }
  $("save").disabled =
    busy || !databaseReady || $("rows").children.length === 0;
}

if (location.protocol === "file:") {
  lock(true);
  const notice = $("connection-notice");
  notice.hidden = false;
  notice.textContent =
    "Este é o arquivo da tela. Para usar o sistema, abra Iniciar Andromeda.cmd na pasta do projeto. Depois, ";
  const link = document.createElement("a");
  link.href = "http://127.0.0.1:8000";
  link.textContent = "acesse a aplicação local";
  notice.append(link);
} else {
  checkDatabase();
}
