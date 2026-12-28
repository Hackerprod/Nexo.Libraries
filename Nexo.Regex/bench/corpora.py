"""Generadores y oráculos de LangArena 644f217. Ver LICENSE-LangArena."""
import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "bench"
WORK = HERE / ".work"
LABELS = [line.split("\t") for line in (HERE / "patterns.tsv").read_text().splitlines()]
PATTERNS = [row[0] for row in LABELS]
NAMES = [row[1] for row in LABELS]

CONFIG = {
    "test": {
        "log": (10, 1, 2, 117),
        "template": (12, 1, 2, 1554169905),
        "counts": [6, 5, 1, 0, 2, 3, 4, 8, 4, 4, 1, 1, 0],
        "hash": 1554166311,
        "length": 1198,
        "files": {
            "log": "9131ae4bf74cf128ba2e1956ba1e425c6164c632f3078b006cef3113567d3a4e",
            "tpl": "2d931961483e99d1814040864d6d3bb4f09e30ed23a20843ead22288a417fcb0",
            "out": "096baaec8c96c0902aab5eac0c1a83fcd7b233c633c30b90847cb267ece39e7e",
        },
    },
    "run": {
        "log": (52000, 2, 10, 2439432),
        "template": (50000, 10, 50, 3554506535),
        "counts": [33089, 26000, 11885, 204, 12876, 13000, 17334, 39000, 17334,
                   17334, 6933, 3962, 4335],
        "hash": 3302544035,
        "length": 4199375,
        "files": {
            "log": "138b682b88d3e6c68754da38dddbadfa2ec3817530fc13e1762dbc6e188b2e67",
            "tpl": "b8c5d847fca3966e4489b949eebc53e5c72cf7ce349acd2c912d1b0aa6997d61",
            "out": "c018229b55e96cb0923e17a502bf365c02d1e751dd4fc60f08466c000ffa0c89",
        },
    },
}


def log(lines):
    methods = ["GET", "POST", "PUT", "DELETE"]
    paths = ["/index.html", "/api/users", "/admin", "/images/logo.png",
             "/etc/passwd", "/wp-admin/setup.php"]
    statuses = [200, 201, 301, 302, 400, 401, 403, 404, 500, 502, 503]
    agents = ["Mozilla/5.0", "Googlebot/2.1", "curl/7.68.0", "scanner/2.0"]
    users = ["john", "jane", "alex", "sarah", "mike", "anna", "david", "elena"]
    domains = ["example.com", "gmail.com", "yahoo.com", "hotmail.com", "company.org", "mail.ru"]
    out = []
    for i in range(lines):
        domain = domains[i % len(domains)]
        if i % 3 == 0:
            path = f"/login?email={users[i % 8]}{i % 100}@{domain}&password=secret{i % 10000}"
        elif i % 5 == 0:
            path = "/api/data?token=" + "abcdef123456" * (i % 3 + 1)
        elif i % 7 == 0:
            path = f"/user/profile?session_id=sess_{i * 12345:x}"
        else:
            path = paths[i % len(paths)]
        out.append(f'192.168.1.{i % 255 + 1} - - [{i % 31}/Oct/2023:{i % 60}:55:36 +0000] '
                   f'"{methods[i % 4]} {path} HTTP/1.1" {statuses[i % 11]} 2326 '
                   f'"http://{domain}" "{agents[i % 4]}"\n')
    return "".join(out)


def template(rows):
    first = ["John", "Jane", "Bob", "Alice", "Charlie", "Diana", "Sarah", "Mike"]
    last = ["Smith", "Johnson", "Brown", "Taylor", "Wilson", "Davis", "Miller", "Jones"]
    cities = ["New York", "Los Angeles", "Chicago", "Houston", "Phoenix", "San Francisco"]
    parts = ["<html><body><h1>{{TITLE}}</h1><p>",
             "Lorem {ipsum} dolor {sit} amet, consectetur adipiscing elit. Sed do eiusmod tempor "
             "incididunt ut labore {et} dolore magna aliqua. </p><table>"]
    table = {"TITLE": "Template title"}
    for i in range(rows):
        if i % 3 == 0:
            parts.append("<!-- {comment} -->")
        parts.extend(["<tr>", f"<td>{{{{ FIRST_NAME{i} }}}}</td>", f"<td>{{{{LAST_NAME{i}}}}}</td>",
                      f"<td>{{{{  CITY{i}  }}}}</td>", f"<td>{{balance: {i % 100}}}</td></tr>\n"])
        table[f"FIRST_NAME{i}"] = first[i % len(first)]
        table[f"LAST_NAME{i}"] = last[i % len(last)]
        table[f"CITY{i}"] = cities[i % len(cities)]
    parts.append("</table></body></html>")
    return "".join(parts), table


def djb2(data):
    h = 5381
    for b in data:
        h = (33 * h + b) & 0xFFFFFFFF
    return h


def digest(data):
    return hashlib.sha256(data).hexdigest()


def prepare(mode, directory):
    """Verifica de forma independiente la generación antes del cronómetro."""
    directory.mkdir(parents=True, exist_ok=True)
    config = CONFIG[mode]
    records = log(config["log"][0])
    source, table = template(config["template"][0])
    rendered, n = re.subn(PATTERNS[13], lambda m: table.get(m[1].strip(), ""), source)
    assert n == 1 + 3 * config["template"][0]
    assert len(rendered) == config["length"]
    assert djb2(rendered.encode()) == config["hash"]
    for ext, value in [("log", records), ("tpl", source), ("out", rendered)]:
        data = value.encode("ascii")
        assert digest(data) == config["files"][ext]
        (directory / ("original." + ext)).write_bytes(data)
    with (directory / "table.tsv").open("w") as f:
        for key, value in table.items():
            print(key, value, sep="\t", file=f)
