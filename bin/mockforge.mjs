#!/usr/bin/env node
/**
 * MockForge CLI — deterministic relational seed-data synthesizer.
 * Usage: mockforge generate <schema.sql> [--count N] [--format sql|json|csv] [--out file] [--seed N]
 *
 * Mirrors the Python `mockforge` package (same DDL parser, Kahn topological
 * sort, and seeded generator semantics) so the npm and pip builds agree.
 */
import { readFileSync, writeFileSync } from "node:fs";

export class MockForgeError extends Error {}

const FIRST = ["Ava", "Liam", "Maya", "Noah", "Zoe", "Ethan", "Ivy", "Lucas", "Mia", "Owen", "Ruby", "Felix", "Nora", "Hugo", "Lena", "Kian", "Sana", "Ravi", "Tara", "Omar"];
const LAST = ["Sharma", "Garcia", "Kim", "Novak", "Ali", "Smith", "Chen", "Patel", "Brown", "Miller", "Tanaka", "Rossi", "Dubois", "Nair", "Kaur", "Lopez", "Singh", "Weber"];
const WORDS = ["alpha", "bright", "cedar", "delta", "ember", "fjord", "granite", "harbor", "island", "juniper", "keel", "lumen", "maple", "north", "onyx", "prairie", "quartz", "ridge", "sierra", "tundra", "umbra", "velvet", "willow", "xenon"];
const CATEGORIES = ["general", "electronics", "apparel", "books", "home", "outdoor", "digital"];
const STATUSES = ["pending", "paid", "shipped", "delivered", "cancelled"];
const ROLES = ["customer", "customer", "customer", "admin", "support"];

// Mulberry32 — small deterministic PRNG (same seed → same data, every run).
export function mulberry32(seed) {
  let a = seed >>> 0;
  return function () {
    a |= 0; a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function splitDefs(body) {
  const parts = [];
  let depth = 0, cur = "";
  for (const ch of body) {
    if (ch === "(") depth++;
    else if (ch === ")") depth--;
    if (ch === "," && depth === 0) { parts.push(cur); cur = ""; }
    else cur += ch;
  }
  if (cur.trim()) parts.push(cur);
  return parts;
}

export function parseDdl(ddl) {
  const clean = ddl.replace(/--[^\n]*/g, "");
  const tables = new Map();
  const re = /CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?["`]?([\w.]+)["`]?\s*\((.*?)\)\s*;/gis;
  let m;
  while ((m = re.exec(clean)) !== null) {
    const name = m[1].split(".").pop().replace(/["`]/g, "");
    const table = { name, columns: [] };
    for (let part of splitDefs(m[2])) {
      part = part.trim();
      if (!part) continue;
      const upper = part.toUpperCase();
      const fk = part.match(/FOREIGN\s+KEY\s*\(\s*["`]?(\w+)["`]?\s*\)\s*REFERENCES\s+["`]?([\w.]+)["`]?\s*\(\s*["`]?(\w+)["`]?\s*\)/i);
      if (upper.startsWith("PRIMARY KEY")) {
        const cols = part.slice(part.indexOf("(") + 1).match(/[A-Za-z_][\w]*/g) || [];
        for (const c of table.columns) if (cols.includes(c.name)) c.primaryKey = true;
        continue;
      }
      if (fk) {
        const c = table.columns.find((x) => x.name === fk[1]);
        if (c) c.references = { table: fk[2].split(".").pop().replace(/["`]/g, ""), column: fk[3] };
        continue;
      }
      if (/^(CONSTRAINT|UNIQUE|CHECK|INDEX|KEY)\b/i.test(part)) continue;
      const cm = part.match(/^\s*["`]?(\w+)["`]?\s+(\w+)(?:\s*\([^)]*\))?/);
      if (!cm) continue;
      const rest = part.slice(cm[0].length);
      const col = {
        name: cm[1],
        type: cm[2].toUpperCase(),
        primaryKey: /\bPRIMARY\s+KEY\b/i.test(rest),
        unique: /\bUNIQUE\b/i.test(rest),
        notNull: /\bNOT\s+NULL\b/i.test(rest),
        references: null,
      };
      const dm = rest.match(/\bDEFAULT\s+('[^']*'|[\w.]+(?:\(\))?)/i);
      col.default = dm ? dm[1] : null;
      const rm = rest.match(/\bREFERENCES\s+["`]?([\w.]+)["`]?\s*\(\s*["`]?(\w+)["`]?\s*\)/i);
      if (rm) col.references = { table: rm[1].split(".").pop().replace(/["`]/g, ""), column: rm[2] };
      table.columns.push(col);
    }
    tables.set(name, table);
  }
  if (tables.size === 0) throw new MockForgeError("No CREATE TABLE statements found in DDL");
  return tables;
}

export function topologicalOrder(tables) {
  const indegree = new Map([...tables.keys()].map((n) => [n, 0]));
  const children = new Map([...tables.keys()].map((n) => [n, []]));
  for (const table of tables.values()) {
    const deps = new Set(table.columns.filter((c) => c.references && tables.has(c.references.table)).map((c) => c.references.table));
    for (const dep of deps) {
      children.get(dep).push(table.name);
      indegree.set(table.name, indegree.get(table.name) + 1);
    }
  }
  const ready = [...indegree.entries()].filter(([, d]) => d === 0).map(([n]) => n).sort();
  const order = [];
  while (ready.length) {
    const node = ready.shift();
    order.push(node);
    for (const child of [...children.get(node)].sort()) {
      indegree.set(child, indegree.get(child) - 1);
      if (indegree.get(child) === 0) ready.push(child);
    }
  }
  if (order.length !== tables.size) {
    const cyclic = [...tables.keys()].filter((n) => !order.includes(n)).sort();
    throw new MockForgeError(`Circular foreign-key dependency detected: ${cyclic.join(", ")}`);
  }
  return order;
}

function valueFor(col, i, rand, parentIds, usedUnique, tableName) {
  const pick = (arr) => arr[Math.floor(rand() * arr.length)];
  const int = (min, max) => Math.floor(rand() * (max - min + 1)) + min;
  const words = (n) => Array.from({ length: n }, () => pick(WORDS)).join(" ");
  if (col.references) {
    const pool = parentIds.get(col.name);
    return pool && pool.length ? pick(pool) : 1;
  }
  if (col.primaryKey && ["INTEGER", "INT", "BIGINT", "SERIAL"].includes(col.type)) return i + 1;
  const lname = col.name.toLowerCase();
  if (lname.includes("email")) {
    let email;
    do { email = `user${int(1, 1e9)}@example.com`; } while (usedUnique.get(`${tableName}.${col.name}`)?.has(email));
    if (!usedUnique.has(`${tableName}.${col.name}`)) usedUnique.set(`${tableName}.${col.name}`, new Set());
    usedUnique.get(`${tableName}.${col.name}`).add(email);
    return email;
  }
  if (["name", "full_name", "customer_name"].includes(lname)) return `${pick(FIRST)} ${pick(LAST)}`;
  if (lname.includes("slug")) return `${words(2).replace(/ /g, "-")}-${i + 1}`;
  if (lname === "role") return pick(ROLES);
  if (lname === "status") return pick(STATUSES);
  if (lname.includes("category") && col.type.startsWith("VARCHAR")) return pick(CATEGORIES);
  if (lname.includes("title")) return words(3).replace(/\b\w/g, (c) => c.toUpperCase());
  if (["price", "amount", "total"].some((k) => lname.includes(k))) return Math.round(rand() * 99800 + 100) / 100;
  if (lname === "in_stock") return rand() < 0.7;
  if (["quantity", "count"].includes(lname) || lname.includes("stock")) return int(1, 100);
  if (["BOOLEAN", "BOOL"].includes(col.type)) return rand() < 0.5;
  if (["INTEGER", "INT", "BIGINT", "SMALLINT"].includes(col.type)) return int(0, 1000);
  if (["DECIMAL", "NUMERIC", "FLOAT", "DOUBLE", "REAL"].includes(col.type)) return Math.round(rand() * 100000) / 100;
  if (lname.includes("at") || lname.includes("date") || col.type.startsWith("TIMESTAMP") || col.type === "DATE") {
    return `2025-${String(int(1, 12)).padStart(2, "0")}-${String(int(1, 28)).padStart(2, "0")} 10:${String(int(10, 59)).padStart(2, "0")}:00`;
  }
  if (col.default && col.default.startsWith("'")) return col.default.replace(/^'|'$/g, "");
  if (/^(VARCHAR|CHAR|TEXT)/.test(col.type)) return words(int(2, 5)).replace(/^./, (c) => c.toUpperCase());
  if (col.type === "UUID") return Array.from({ length: 32 }, () => "abcdefghijklmnopqrstuvwxyz0123456789"[Math.floor(rand() * 36)]).join("");
  return words(2).replace(/^./, (c) => c.toUpperCase());
}

export function generate(tables, { count = 100, seed = 42 } = {}) {
  const rand = mulberry32(seed);
  const order = topologicalOrder(tables);
  const data = {};
  const pkValues = new Map();
  const usedUnique = new Map();
  for (const name of order) {
    const table = tables.get(name);
    const parentIds = new Map();
    for (const col of table.columns) if (col.references) parentIds.set(col.name, pkValues.get(col.references.table) || []);
    const rows = [];
    for (let i = 0; i < count; i++) {
      const row = {};
      for (const col of table.columns) row[col.name] = valueFor(col, i, rand, parentIds, usedUnique, name);
      rows.push(row);
    }
    data[name] = rows;
    const pk = table.columns.find((c) => c.primaryKey) || table.columns[0];
    if (pk) pkValues.set(name, rows.map((r) => r[pk.name]));
  }
  return { data, order };
}

export function validate(tables, data) {
  const violations = [];
  const pkSets = new Map();
  for (const [name, table] of tables) {
    const pk = table.columns.find((c) => c.primaryKey) || table.columns[0];
    if (pk) pkSets.set(name, new Set((data[name] || []).map((r) => r[pk.name])));
  }
  for (const [name, table] of tables) {
    for (const row of data[name] || []) {
      for (const col of table.columns) {
        if (col.references && !pkSets.get(col.references.table)?.has(row[col.name])) {
          violations.push(`${name}.${col.name}=${row[col.name]} missing in ${col.references.table}`);
        }
      }
    }
  }
  return violations;
}

function sqlLiteral(v) {
  if (v === null || v === undefined) return "NULL";
  if (typeof v === "boolean") return v ? "TRUE" : "FALSE";
  if (typeof v === "number") return String(v);
  return `'${String(v).replace(/'/g, "''")}'`;
}

export function generateFromDdl(ddl, { count = 100, seed = 42, format = "sql" } = {}) {
  const tables = parseDdl(ddl);
  const { data, order } = generate(tables, { count, seed });
  if (format === "json") return JSON.stringify(data, null, 2);
  if (format === "csv") {
    let out = "";
    for (const name of order) {
      const cols = tables.get(name).columns.map((c) => c.name);
      out += `-- ${name}\n${cols.join(",")}\n`;
      for (const row of data[name]) out += cols.map((c) => (row[c] === null || row[c] === undefined ? "" : String(row[c]).replace(/,/g, " "))).join(",") + "\n";
      out += "\n";
    }
    return out;
  }
  const lines = [];
  for (const name of order) {
    const cols = tables.get(name).columns.map((c) => c.name);
    for (const row of data[name]) lines.push(`INSERT INTO ${name} (${cols.join(", ")}) VALUES (${cols.map((c) => sqlLiteral(row[c])).join(", ")});`);
    lines.push("");
  }
  return lines.join("\n");
}

function main(argv = process.argv.slice(2)) {
  const [cmd, schema, ...rest] = argv;
  if (cmd !== "generate" || !schema) {
    console.error("Usage: mockforge generate <schema.sql> [--count N] [--format sql|json|csv] [--out file] [--seed N]");
    return 1;
  }
  const opts = { count: 100, format: "sql", seed: 42, out: null };
  for (let i = 0; i < rest.length; i++) {
    if (rest[i] === "--count") opts.count = Number(rest[++i]);
    else if (rest[i] === "--format") opts.format = rest[++i];
    else if (rest[i] === "--out") opts.out = rest[++i];
    else if (rest[i] === "--seed") opts.seed = Number(rest[++i]);
  }
  let output;
  try {
    output = generateFromDdl(readFileSync(schema, "utf8"), opts);
  } catch (err) {
    console.error(`error: ${err.message}`);
    return 1;
  }
  if (opts.out) {
    writeFileSync(opts.out, output);
    console.log(`wrote ${opts.out}`);
  } else {
    console.log(output);
  }
  return 0;
}

const isMain = import.meta.url === `file://${process.argv[1].replace(/\\/g, "/")}`;
if (isMain) process.exit(main());
