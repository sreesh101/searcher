import argparse
import json
import re
import time
import unicodedata
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "sabdakosh.json"


def normalize_text(value: str) -> str:
    if not value:
        return ""
    value = unicodedata.normalize("NFKC", value)
    return value.casefold()


def clamp(value: int, low: int, high: int) -> int:
    return max(low, min(value, high))


ETYMOLOGY_TOKEN_RE = re.compile(r"([^\s\[\]\(\),;<>]+?\.)")


def extract_etymology_tags(etymology: str):
    if not etymology:
        return []
    tags = []
    for token in ETYMOLOGY_TOKEN_RE.findall(etymology):
        cleaned = token.strip().lstrip("/|\\")
        if cleaned:
            tags.append(cleaned)
    return tags


class DictionaryIndex:
    def __init__(self, source_path: Path):
        self.source_path = source_path
        self.entries = []
        self.grammar_counts = {}
        self.etymology_counts = {}
        self.load()

    def load(self):
        started = time.perf_counter()
        with self.source_path.open("r", encoding="utf-8") as f:
            raw_entries = json.load(f)

        self.entries = []
        self.grammar_counts = {}
        self.etymology_counts = {}

        for i, entry in enumerate(raw_entries):
            word = str(entry.get("word", ""))
            definitions = entry.get("definitions", []) or []

            senses_count = 0
            has_etymology = False
            grammars = []
            etymology_tags = []
            parts = [word]

            for definition in definitions:
                grammar = str(definition.get("grammar", "") or "").strip()
                if grammar:
                    grammars.append(grammar)
                    self.grammar_counts[grammar] = self.grammar_counts.get(grammar, 0) + 1
                    parts.append(grammar)

                etymology = str(definition.get("etymology", "") or "").strip()
                if etymology:
                    has_etymology = True
                    parts.append(etymology)
                    for tag in extract_etymology_tags(etymology):
                        etymology_tags.append(tag)
                        self.etymology_counts[tag] = self.etymology_counts.get(tag, 0) + 1

                senses = definition.get("senses", []) or []
                senses_count += len(senses)
                parts.extend(str(s) for s in senses if s)

            dedup_grammars = sorted(set(grammars))
            dedup_etymology_tags = sorted(set(etymology_tags), key=normalize_text)
            search_blob = " ".join(parts)

            self.entries.append(
                {
                    "id": i,
                    "word": word,
                    "word_norm": normalize_text(word),
                    "definitions": definitions,
                    "grammars": dedup_grammars,
                    "grammars_norm": [normalize_text(g) for g in dedup_grammars],
                    "etymology_tags": dedup_etymology_tags,
                    "etymology_tags_norm": [normalize_text(t) for t in dedup_etymology_tags],
                    "has_etymology": has_etymology,
                    "senses_count": senses_count,
                    "search_norm": normalize_text(search_blob),
                }
            )

        elapsed_ms = int((time.perf_counter() - started) * 1000)
        print(f"Loaded {len(self.entries)} entries from {self.source_path.name} in {elapsed_ms} ms")

    def search(
        self,
        q: str,
        exclude_q: str,
        field: str,
        grammar: str,
        etymology: str,
        has_etymology: str,
        min_senses: int,
        sort: str,
        order: str,
        page: int,
        page_size: int,
    ):
        started = time.perf_counter()

        q_norm = normalize_text(q)
        exclude_norm = normalize_text(exclude_q)
        grammar_norm = normalize_text(grammar)
        etymology_norm = normalize_text(etymology)

        matches = []
        for entry in self.entries:
            if min_senses and entry["senses_count"] < min_senses:
                continue

            if has_etymology == "yes" and not entry["has_etymology"]:
                continue
            if has_etymology == "no" and entry["has_etymology"]:
                continue

            if grammar_norm and grammar_norm not in entry["grammars_norm"]:
                continue

            if etymology_norm and etymology_norm not in entry["etymology_tags_norm"]:
                continue

            if exclude_norm and exclude_norm in entry["search_norm"]:
                continue

            if q_norm:
                if field == "word":
                    if q_norm not in entry["word_norm"]:
                        continue
                elif field == "definition":
                    definition_only = " ".join(
                        [
                            " ".join(str(s) for s in (d.get("senses", []) or []))
                            + " "
                            + str(d.get("etymology", "") or "")
                            for d in entry["definitions"]
                        ]
                    )
                    if q_norm not in normalize_text(definition_only):
                        continue
                else:
                    if q_norm not in entry["search_norm"]:
                        continue

            matches.append(entry)

        reverse = order == "desc"
        if sort == "senses":
            matches.sort(key=lambda e: (e["senses_count"], e["word_norm"]), reverse=reverse)
        else:
            matches.sort(key=lambda e: e["word_norm"], reverse=reverse)

        total = len(matches)
        start_idx = (page - 1) * page_size
        end_idx = start_idx + page_size
        paged = matches[start_idx:end_idx]

        items = []
        for entry in paged:
            items.append(
                {
                    "id": entry["id"],
                    "word": entry["word"],
                    "grammars": entry["grammars"],
                    "etymology_tags": entry["etymology_tags"],
                    "has_etymology": entry["has_etymology"],
                    "senses_count": entry["senses_count"],
                    "definitions": entry["definitions"],
                }
            )

        def first_letter(value: str) -> str:
            if not value:
                return ""
            value = value.strip()
            return value[0].upper() if value else ""

        page_count = max(1, (total + page_size - 1) // page_size)
        page_index = []
        seen_letters = set()
        for i in range(page_count):
            idx = i * page_size
            if idx >= total:
                break
            letter = first_letter(matches[idx]["word"])
            if letter in seen_letters:
                continue
            seen_letters.add(letter)
            page_num = i + 1
            page_index.append({"page": page_num, "letter": letter})

        took_ms = int((time.perf_counter() - started) * 1000)
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "took_ms": took_ms,
            "items": items,
            "page_index": page_index,
        }


class DictionaryHandler(SimpleHTTPRequestHandler):
    index = None

    def _send_json(self, payload, status=200):
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        parsed = urlparse(self.path)

        if parsed.path == "/api/stats":
            stats = {
                "entries": len(self.index.entries),
                "grammars": len(self.index.grammar_counts),
                "etymologies": len(self.index.etymology_counts),
                "data_file": self.index.source_path.name,
            }
            self._send_json(stats)
            return

        if parsed.path == "/api/grammars":
            grammars = [
                {"value": key, "count": count}
                for key, count in sorted(self.index.grammar_counts.items(), key=lambda x: normalize_text(x[0]))
            ]
            self._send_json({"items": grammars})
            return

        if parsed.path == "/api/etymologies":
            etymologies = [
                {"value": key, "count": count}
                for key, count in sorted(self.index.etymology_counts.items(), key=lambda x: normalize_text(x[0]))
            ]
            self._send_json({"items": etymologies})
            return

        if parsed.path == "/api/search":
            params = parse_qs(parsed.query)

            q = params.get("q", [""])[0]
            exclude_q = params.get("exclude_q", [""])[0]
            field = params.get("field", ["all"])[0]
            if field not in {"all", "word", "definition"}:
                field = "all"

            grammar = params.get("grammar", [""])[0]
            etymology = params.get("etymology", [""])[0]

            has_etymology = params.get("has_etymology", ["any"])[0]
            if has_etymology not in {"any", "yes", "no"}:
                has_etymology = "any"

            sort = params.get("sort", ["word"])[0]
            if sort not in {"word", "senses"}:
                sort = "word"

            order = params.get("order", ["asc"])[0]
            if order not in {"asc", "desc"}:
                order = "asc"

            try:
                min_senses = max(0, int(params.get("min_senses", ["0"])[0]))
            except ValueError:
                min_senses = 0

            try:
                page = max(1, int(params.get("page", ["1"])[0]))
            except ValueError:
                page = 1

            try:
                page_size = clamp(int(params.get("page_size", ["20"])[0]), 5, 100)
            except ValueError:
                page_size = 20

            result = self.index.search(
                q=q,
                exclude_q=exclude_q,
                field=field,
                grammar=grammar,
                etymology=etymology,
                has_etymology=has_etymology,
                min_senses=min_senses,
                sort=sort,
                order=order,
                page=page,
                page_size=page_size,
            )
            self._send_json(result)
            return

        if parsed.path == "/":
            self.path = "/index.html"

        return super().do_GET()


def main():
    parser = argparse.ArgumentParser(description="Local dictionary search app")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    if not DATA_PATH.exists():
        raise SystemExit(f"Missing data file: {DATA_PATH}")

    index = DictionaryIndex(DATA_PATH)
    DictionaryHandler.index = index

    server = ThreadingHTTPServer((args.host, args.port), DictionaryHandler)
    print(f"Serving on http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
