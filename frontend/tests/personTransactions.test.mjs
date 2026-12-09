import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import ts from "typescript";

// Use the existing TypeScript dependency; no runtime test framework is needed.
const source = readFileSync(
  new URL("../lib/personTransactions.ts", import.meta.url),
  "utf8",
);
const compiled = ts.transpileModule(source, {
  compilerOptions: {
    module: ts.ModuleKind.ESNext,
    target: ts.ScriptTarget.ES2020,
  },
}).outputText;
const { cents, money, filterMovements, groupPeople, movementTotals } =
  await import(
    `data:text/javascript;base64,${Buffer.from(compiled).toString("base64")}`
  );

function row(id, amount, person = null, name = null, date = "2026-12-08") {
  return {
    transaction_id: id,
    valor: amount,
    pessoa_id: person,
    pessoa_nome: name,
    data: date,
    description: "PIX",
    method: "PIX",
    account_key: "principal",
  };
}
const rows = [
  row("1", "-5000.00", "joao", "João"),
  row("2", "-30.00", "maria", "Maria"),
  row("3", "800.00", "joao", "João"),
  row("4", "0.00"),
  row("5", "1000.00"),
];

test("groups by persisted person ID and keeps sent, received and balance separate", () => {
  const groups = groupPeople(rows);
  assert.equal(groups.length, 2);
  const joao = groups.find((group) => group.id === "joao");
  assert.equal(joao.expense, 500000n);
  assert.equal(joao.income, 80000n);
  assert.equal(joao.balance, -420000n);
  assert.equal(joao.rows.length, 2);
  assert.equal(
    groupPeople([row("a", "10", "a", "João"), row("b", "20", "b", "João")])
      .length,
    2,
  );
});

test("income includes unknown counterparties and unclassified entries, excluding zero and expenses", () => {
  const filtered = filterMovements(rows, {
    query: "",
    start: "",
    end: "",
    direction: "income",
  });
  assert.deepEqual(
    filtered.map((r) => r.transaction_id),
    ["3", "5"],
  );
  assert.equal(movementTotals(filtered).income, 180000n);
});

test("date boundaries are inclusive and person search ignores accents", () => {
  const filtered = filterMovements(rows, {
    query: "joao",
    start: "2026-12-08",
    end: "2026-12-08",
    direction: "expense",
  });
  assert.deepEqual(
    filtered.map((r) => r.transaction_id),
    ["1"],
  );
  assert.equal(
    filterMovements(rows, {
      query: "",
      start: "2026-12-09",
      end: "",
      direction: "all",
    }).length,
    0,
  );
});

test("money uses exact cents including large totals, negatives and fractional inputs", () => {
  assert.equal(cents("-0.10"), -10n);
  assert.equal(cents("1.2"), 120n);
  assert.equal(
    movementTotals([row("a", "0.10"), row("b", "0.20")]).income,
    30n,
  );
  assert.equal(money(9007199254740993n), "R$ 90.071.992.547.409,93");
  assert.equal(money(-30n), "− R$ 0,30");
  assert.throws(() => cents("NaN"));
  assert.throws(() => cents("1.234"));
});

test("unlinked rows never become a person merely because their description is a name", () => {
  assert.deepEqual(
    groupPeople([{ ...row("1", "20"), description: "João Silva" }]),
    [],
  );
});
