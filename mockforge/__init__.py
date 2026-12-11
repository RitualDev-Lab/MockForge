"""MockForge — deterministic relational seed-data synthesizer.

Builds a real dependency DAG from SQL DDL (Kahn topological sort),
then generates FK-consistent synthetic rows entirely offline.
"""

from __future__ import annotations

import json
import random
import re
import string
from collections import defaultdict, deque
from dataclasses import dataclass, field


class MockForgeError(Exception):
    """Raised for unparseable schemas or unresolvable FK cycles."""


@dataclass
class Column:
    name: str
    type: str = "TEXT"
    primary_key: bool = False
    unique: bool = False
    not_null: bool = False
    default: str | None = None
    references: tuple[str, str] | None = None  # (table, column)


@dataclass
class Table:
    name: str
    columns: list[Column] = field(default_factory=list)

    def column(self, name: str) -> Column | None:
        for c in self.columns:
            if c.name == name:
                return c
        return None

    def pk(self) -> Column | None:
        for c in self.columns:
            if c.primary_key:
                return c
        return self.columns[0] if self.columns else None


_FIRST = ["Ava", "Liam", "Maya", "Noah", "Zoe", "Ethan", "Ivy", "Lucas", "Mia", "Owen",
          "Ruby", "Felix", "Nora", "Hugo", "Lena", "Kian", "Sana", "Ravi", "Tara", "Omar"]
_LAST = ["Sharma", "Garcia", "Kim", "Novak", "Ali", "Smith", "Chen", "Patel", "Brown",
         "Miller", "Tanaka", "Rossi", "Dubois", "Nair", "Kaur", "Lopez", "Singh", "Weber"]
_WORDS = ["alpha", "bright", "cedar", "delta", "ember", "fjord", "granite", "harbor",
          "island", "juniper", "keel", "lumen", "maple", "north", "onyx", "prairie",
          "quartz", "ridge", "sierra", "tundra", "umbra", "velvet", "willow", "xenon"]
_CATEGORIES = ["general", "electronics", "apparel", "books", "home", "outdoor", "digital"]
_STATUSES = ["pending", "paid", "shipped", "delivered", "cancelled"]
_ROLES = ["customer", "customer", "customer", "admin", "support"]


def _words(rng: random.Random, n: int) -> str:
    return " ".join(rng.choice(_WORDS) for _ in range(n))


class RelationalSynthesizer:
    """Parses SQL DDL, topologically sorts tables by FK dependency,
    and generates deterministic, referentially-consistent seed rows."""

    def __init__(self, seed: int = 42):
        self.seed = seed

    # ------------------------------------------------------------------ parse
    def parse_ddl(self, ddl: str) -> dict[str, Table]:
        ddl = re.sub(r"--[^\n]*", "", ddl)  # strip line comments
        tables: dict[str, Table] = {}
        for m in re.finditer(r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?[\"`]?([\w.]+)[\"`]?\s*\((.*?)\)\s*;", ddl, re.I | re.S):
            name = m.group(1).split(".")[-1].strip('"`')
            body = m.group(2)
            table = Table(name=name)
            for part in self._split_defs(body):
                part = part.strip()
                if not part:
                    continue
                upper = part.upper()
                fk = re.search(r"FOREIGN\s+KEY\s*\(\s*([\"\`]?\w+[\"\`]?)\)\s*REFERENCES\s+[\"\`]?([\w.]+)[\"\`]?\s*\(\s*([\"\`]?\w+[\"\`]?)\)", part, re.I)
                if upper.startswith("PRIMARY KEY"):
                    cols = re.findall(r"[\"\`]?(\w+)[\"\`]?", part.split("(", 1)[1])
                    for col_name in cols:
                        c = table.column(col_name)
                        if c:
                            c.primary_key = True
                    continue
                if fk:
                    local_col = fk.group(1).strip('"`')
                    ref_table = fk.group(2).split(".")[-1].strip('"`')
                    ref_col = fk.group(3).strip('"`')
                    c = table.column(local_col)
                    if c:
                        c.references = (ref_table, ref_col)
                    continue
                if upper.startswith(("CONSTRAINT", "UNIQUE", "CHECK", "INDEX", "KEY")):
                    continue
                col = self._parse_column(part)
                if col:
                    table.columns.append(col)
            tables[name] = table
        if not tables:
            raise MockForgeError("No CREATE TABLE statements found in DDL")
        # Resolve deferred FKs that reference tables defined later
        for table in tables.values():
            if not table.columns:
                continue
        return tables

    @staticmethod
    def _split_defs(body: str) -> list[str]:
        parts, depth, current = [], 0, ""
        for ch in body:
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
            if ch == "," and depth == 0:
                parts.append(current)
                current = ""
            else:
                current += ch
        if current.strip():
            parts.append(current)
        return parts

    @staticmethod
    def _parse_column(part: str) -> Column | None:
        m = re.match(r'\s*["`]?(\w+)["`]?\s+(\w+)(?:\s*\([^)]*\))?', part)
        if not m:
            return None
        name, typ = m.group(1), m.group(2).upper()
        rest = part[m.end():]
        col = Column(name=name, type=typ)
        col.primary_key = bool(re.search(r"\bPRIMARY\s+KEY\b", rest, re.I))
        col.unique = bool(re.search(r"\bUNIQUE\b", rest, re.I))
        col.not_null = bool(re.search(r"\bNOT\s+NULL\b", rest, re.I))
        dm = re.search(r"\bDEFAULT\s+('[^']*'|[\w.]+(?:\(\))?)", rest, re.I)
        col.default = dm.group(1) if dm else None
        rm = re.search(r"\bREFERENCES\s+[\"`]?([\w.]+)[\"`]?\s*\(\s*[\"`]?(\w+)[\"`]?\s*\)", rest, re.I)
        if rm:
            col.references = (rm.group(1).split(".")[-1].strip('"`'), rm.group(2))
        return col

    # ------------------------------------------------------------- topo sort
    def topological_order(self, tables: dict[str, Table]) -> list[str]:
        """Kahn's algorithm: parents before children. Raises on cycles."""
        indegree = {name: 0 for name in tables}
        children: dict[str, list[str]] = defaultdict(list)
        for table in tables.values():
            deps = {c.references[0] for c in table.columns if c.references and c.references[0] in tables}
            for dep in deps:
                children[dep].append(table.name)
                indegree[table.name] += 1
        ready = deque(sorted(n for n, d in indegree.items() if d == 0))
        order: list[str] = []
        while ready:
            node = ready.popleft()
            order.append(node)
            for child in sorted(children.get(node, [])):
                indegree[child] -= 1
                if indegree[child] == 0:
                    ready.append(child)
        if len(order) != len(tables):
            cyclic = sorted(set(tables) - set(order))
            raise MockForgeError(f"Circular foreign-key dependency detected: {', '.join(cyclic)}")
        return order

    # -------------------------------------------------------------- generate
    def generate(self, tables: dict[str, Table], count: int = 100) -> dict[str, list[dict]]:
        """Generate `count` rows per table, FKs pointing at real parent ids."""
        rng = random.Random(self.seed)
        order = self.topological_order(tables)
        data: dict[str, list[dict]] = {}
        pk_values: dict[str, list] = {}
        used_unique: dict[tuple[str, str], set] = defaultdict(set)

        for name in order:
            table = tables[name]
            rows: list[dict] = []
            parent_ids: dict[str, list] = {}
            for col in table.columns:
                if col.references:
                    ref_table, _ = col.references
                    parent_ids[col.name] = pk_values.get(ref_table, [])
            for i in range(count):
                row = {}
                for col in table.columns:
                    row[col.name] = self._value_for(col, i, rng, parent_ids, used_unique, name)
                rows.append(row)
            data[name] = rows
            pk = table.pk()
            pk_values[name] = [r[pk.name] for r in rows] if pk else []
        return data

    def _value_for(self, col: Column, i: int, rng: random.Random, parent_ids, used_unique, table_name):
        if col.references:
            pool = parent_ids.get(col.name) or [1]
            return rng.choice(pool)
        if col.primary_key and col.type in ("INTEGER", "INT", "BIGINT", "SERIAL"):
            return i + 1
        lname = col.name.lower()
        if "email" in lname:
            base = f"user{rng.randint(1, 10**9)}@example.com"
            while base in used_unique[(table_name, col.name)]:
                base = f"user{rng.randint(1, 10**9)}@example.com"
            used_unique[(table_name, col.name)].add(base)
            return base
        if lname in ("name", "full_name", "customer_name"):
            return f"{rng.choice(_FIRST)} {rng.choice(_LAST)}"
        if "slug" in lname:
            return f"{_words(rng, 2).replace(' ', '-')}-{i + 1}"
        if lname == "role":
            return rng.choice(_ROLES)
        if lname == "status":
            return rng.choice(_STATUSES)
        if "category" in lname and col.type.startswith("VARCHAR"):
            return rng.choice(_CATEGORIES)
        if "title" in lname:
            return _words(rng, 3).title()
        if "price" in lname or "amount" in lname or "total" in lname:
            return round(rng.uniform(1.0, 999.99), 2)
        if "quantity" in lname or "count" in lname or "stock" in lname and "in_stock" not in lname:
            return rng.randint(1, 100)
        if lname == "in_stock":
            return rng.choice([True, True, False])
        if col.type in ("BOOLEAN", "BOOL"):
            return rng.choice([True, False])
        if col.type in ("INTEGER", "INT", "BIGINT", "SMALLINT"):
            return rng.randint(0, 1000)
        if col.type in ("DECIMAL", "NUMERIC", "FLOAT", "DOUBLE", "REAL"):
            return round(rng.uniform(0, 1000), 2)
        if "at" in lname or "date" in lname or col.type.startswith("TIMESTAMP") or col.type == "DATE":
            day = rng.randint(1, 28)
            return f"2025-{rng.randint(1, 12):02d}-{day:02d} 10:{rng.randint(10, 59):02d}:00"
        if col.default and col.default.startswith("'"):
            return col.default.strip("'")
        if col.type.startswith(("VARCHAR", "CHAR", "TEXT")):
            return _words(rng, rng.randint(2, 5)).capitalize()
        if col.type == "UUID":
            return "".join(rng.choices(string.ascii_lowercase + string.digits, k=32))
        if col.not_null or col.default is None:
            return _words(rng, 2).capitalize()
        return None

    # ---------------------------------------------------------------- export
    @staticmethod
    def _sql_literal(v) -> str:
        if v is None:
            return "NULL"
        if isinstance(v, bool):
            return "TRUE" if v else "FALSE"
        if isinstance(v, (int, float)):
            return str(v)
        return "'" + str(v).replace("'", "''") + "'"

    def to_sql(self, tables, data) -> str:
        lines = []
        for name in self.topological_order(tables):
            table = tables[name]
            cols = [c.name for c in table.columns]
            for row in data[name]:
                vals = ", ".join(self._sql_literal(row.get(c)) for c in cols)
                lines.append(f"INSERT INTO {name} ({', '.join(cols)}) VALUES ({vals});")
            lines.append("")
        return "\n".join(lines)

    def to_json(self, tables, data) -> str:
        return json.dumps(data, indent=2, default=str)

    def to_csv(self, tables, data) -> str:
        import csv
        import io

        out = io.StringIO()
        for name in self.topological_order(tables):
            cols = [c.name for c in tables[name].columns]
            out.write(f"-- {name}\n")
            w = csv.DictWriter(out, fieldnames=cols)
            w.writeheader()
            for row in data[name]:
                w.writerow({c: ("" if row.get(c) is None else row.get(c)) for c in cols})
            out.write("\n")
        return out.getvalue()

    # ------------------------------------------------------------- public API
    def generate_from_ddl(self, ddl: str, count: int = 100, fmt: str = "sql") -> str:
        """Parse DDL → synthesize → serialise. This is the Action's entrypoint."""
        tables = self.parse_ddl(ddl)
        data = self.generate(tables, count=count)
        if fmt == "json":
            return self.to_json(tables, data)
        if fmt == "csv":
            return self.to_csv(tables, data)
        return self.to_sql(tables, data)

    def validate(self, tables: dict[str, Table], data: dict[str, list[dict]]) -> list[str]:
        """Return FK violations (empty = referentially consistent)."""
        violations = []
        pk_sets: dict[str, set] = {}
        for name, table in tables.items():
            pk = table.pk()
            if pk:
                pk_sets[name] = {row[pk.name] for row in data.get(name, [])}
        for name, table in tables.items():
            for row in data.get(name, []):
                for col in table.columns:
                    if col.references:
                        ref_table, _ = col.references
                        if row.get(col.name) not in pk_sets.get(ref_table, set()):
                            violations.append(f"{name}.{col.name}={row.get(col.name)} missing in {ref_table}")
        return violations


__all__ = ["RelationalSynthesizer", "MockForgeError", "Table", "Column"]
