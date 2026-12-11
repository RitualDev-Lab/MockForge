import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { parseDdl, topologicalOrder, generate, validate, generateFromDdl, MockForgeError } from "../bin/mockforge.mjs";

const root = dirname(dirname(fileURLToPath(import.meta.url)));
const SCHEMA = `
CREATE TABLE users (id INTEGER PRIMARY KEY, name VARCHAR(255) NOT NULL, email VARCHAR(255) UNIQUE NOT NULL);
CREATE TABLE orders (id INTEGER PRIMARY KEY, user_id INTEGER REFERENCES users(id), total_amount DECIMAL(10,2) NOT NULL);
CREATE TABLE order_items (id INTEGER PRIMARY KEY, order_id INTEGER REFERENCES orders(id), quantity INTEGER NOT NULL);
`;

test("parses tables and FKs", () => {
  const tables = parseDdl(SCHEMA);
  assert.deepEqual([...tables.keys()].sort(), ["order_items", "orders", "users"]);
  assert.deepEqual(tables.get("orders").columns.find((c) => c.name === "user_id").references, { table: "users", column: "id" });
});

test("topological order puts parents first", () => {
  const order = topologicalOrder(parseDdl(SCHEMA));
  assert.ok(order.indexOf("users") < order.indexOf("orders"));
  assert.ok(order.indexOf("orders") < order.indexOf("order_items"));
});

test("generated data is FK-consistent", () => {
  const tables = parseDdl(SCHEMA);
  const { data } = generate(tables, { count: 50, seed: 7 });
  assert.deepEqual(validate(tables, data), []);
});

test("unique emails across 200 rows", () => {
  const { data } = generate(parseDdl(SCHEMA), { count: 200, seed: 3 });
  const emails = data.users.map((r) => r.email);
  assert.equal(new Set(emails).size, emails.length);
});

test("deterministic per seed", () => {
  const a = generateFromDdl(SCHEMA, { count: 10, seed: 99 });
  const b = generateFromDdl(SCHEMA, { count: 10, seed: 99 });
  const c = generateFromDdl(SCHEMA, { count: 10, seed: 1 });
  assert.equal(a, b);
  assert.notEqual(a, c);
});

test("sql/json/csv formats", () => {
  assert.match(generateFromDdl(SCHEMA, { count: 5, format: "sql" }), /INSERT INTO users \(id, name, email\)/);
  assert.match(generateFromDdl(SCHEMA, { count: 3, format: "json" }), /"users"/);
  assert.match(generateFromDdl(SCHEMA, { count: 3, format: "csv" }), /-- users/);
});

test("cycles are reported, empty DDL rejected", () => {
  const cyclic = `CREATE TABLE a (id INTEGER PRIMARY KEY, b_id INTEGER REFERENCES b(id));
CREATE TABLE b (id INTEGER PRIMARY KEY, a_id INTEGER REFERENCES a(id));`;
  assert.throws(() => generateFromDdl(cyclic, { count: 5 }), /Circular/);
  assert.throws(() => parseDdl("-- nothing\n"), MockForgeError);
});

test("bundled example schema generates cleanly (100 rows/table)", () => {
  const schema = readFileSync(join(root, "examples", "schema.sql"), "utf8");
  const tables = parseDdl(schema);
  const { data } = generate(tables, { count: 100, seed: 42 });
  assert.deepEqual(validate(tables, data), []);
  assert.equal(data.order_items.length, 100);
});
