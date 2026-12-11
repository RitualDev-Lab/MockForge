import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mockforge import MockForgeError, RelationalSynthesizer  # noqa: E402

SCHEMA = """
CREATE TABLE users (id INTEGER PRIMARY KEY, name VARCHAR(255) NOT NULL, email VARCHAR(255) UNIQUE NOT NULL);
CREATE TABLE orders (id INTEGER PRIMARY KEY, user_id INTEGER REFERENCES users(id), total_amount DECIMAL(10,2) NOT NULL);
CREATE TABLE order_items (id INTEGER PRIMARY KEY, order_id INTEGER REFERENCES orders(id), quantity INTEGER NOT NULL);
"""


def test_parses_tables_and_fks():
    tables = RelationalSynthesizer().parse_ddl(SCHEMA)
    assert set(tables) == {"users", "orders", "order_items"}
    assert tables["orders"].column("user_id").references == ("users", "id")


def test_topological_order_parents_first():
    order = RelationalSynthesizer().topological_order(RelationalSynthesizer().parse_ddl(SCHEMA))
    assert order.index("users") < order.index("orders") < order.index("order_items")


def test_generated_data_is_fk_consistent():
    synth = RelationalSynthesizer(seed=7)
    tables = synth.parse_ddl(SCHEMA)
    data = synth.generate(tables, count=50)
    assert synth.validate(tables, data) == []
    user_ids = {r["id"] for r in data["users"]}
    assert all(r["user_id"] in user_ids for r in data["orders"])


def test_unique_emails():
    data = RelationalSynthesizer(seed=3).generate(RelationalSynthesizer().parse_ddl(SCHEMA), count=200)
    emails = [r["email"] for r in data["users"]]
    assert len(emails) == len(set(emails))


def test_deterministic_per_seed():
    a = RelationalSynthesizer(seed=99).generate_from_ddl(SCHEMA, count=10)
    b = RelationalSynthesizer(seed=99).generate_from_ddl(SCHEMA, count=10)
    c = RelationalSynthesizer(seed=1).generate_from_ddl(SCHEMA, count=10)
    assert a == b
    assert a != c


def test_sql_output_shape():
    sql = RelationalSynthesizer().generate_from_ddl(SCHEMA, count=5, fmt="sql")
    assert "INSERT INTO users (id, name, email)" in sql
    assert sql.count("INSERT INTO users") == 5


def test_json_and_csv_formats():
    synth = RelationalSynthesizer()
    assert '"users"' in synth.generate_from_ddl(SCHEMA, count=3, fmt="json")
    assert "-- users" in synth.generate_from_ddl(SCHEMA, count=3, fmt="csv")


def test_cycle_is_reported():
    cyclic = """
    CREATE TABLE a (id INTEGER PRIMARY KEY, b_id INTEGER REFERENCES b(id));
    CREATE TABLE b (id INTEGER PRIMARY KEY, a_id INTEGER REFERENCES a(id));
    """
    with pytest.raises(MockForgeError, match="Circular"):
        RelationalSynthesizer().generate_from_ddl(cyclic, count=5)


def test_empty_ddl_rejected():
    with pytest.raises(MockForgeError):
        RelationalSynthesizer().parse_ddl("-- nothing here\n")


def test_bundled_example_schema():
    schema = (Path(__file__).parents[1] / "examples" / "schema.sql").read_text(encoding="utf-8")
    synth = RelationalSynthesizer(seed=42)
    tables = synth.parse_ddl(schema)
    data = synth.generate(tables, count=100)
    assert synth.validate(tables, data) == []
    assert len(data["order_items"]) == 100
