#!/usr/bin/env python3
import argparse
import csv
import os
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Dict, Iterable, List, Tuple


FINAL_LINE = "budget [*] risparmi"
IN_KEYWORDS = {"in", "entrata", "entrate"}
OUT_KEYWORDS = {"out", "uscita", "uscite"}


def _normalize_in_out(value: str) -> str:
    normalized = value.strip().lower()
    if normalized in IN_KEYWORDS:
        return "in"
    if normalized in OUT_KEYWORDS:
        return "out"
    raise ValueError(f"Valore in/out non valido: {value!r}")


def _parse_number(value: str) -> Decimal:
    trimmed = value.strip()
    if not trimmed:
        raise ValueError("Valore numerico mancante")
    try:
        return Decimal(trimmed)
    except InvalidOperation as exc:
        raise ValueError(f"Valore numerico non valido: {value!r}") from exc


def _format_number(value: Decimal) -> str:
    normalized = format(value, "f")
    if "." in normalized:
        normalized = normalized.rstrip("0").rstrip(".")
    return normalized or "0"


def _split_category(categoria: str) -> List[str]:
    parts = [part.strip() for part in categoria.split(".")]
    if any(not part for part in parts):
        raise ValueError(f"Categoria gerarchica non valida: {categoria!r}")
    return parts


def _load_rows(csv_path: str) -> List[Tuple[List[str], str, Decimal]]:
    with open(csv_path, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        required = {"categoria", "in_out", "valore"}
        if reader.fieldnames is None:
            raise ValueError("CSV senza intestazione")
        missing = required - set(reader.fieldnames)
        if missing:
            raise ValueError(f"Colonne mancanti: {', '.join(sorted(missing))}")

        rows: List[Tuple[List[str], str, Decimal]] = []
        for index, row in enumerate(reader, start=2):
            categoria = (row.get("categoria") or "").strip()
            if not categoria:
                raise ValueError(f"Categoria mancante alla riga {index}")
            direction = _normalize_in_out(row.get("in_out") or "")
            valore = _parse_number(row.get("valore") or "")
            rows.append((_split_category(categoria), direction, valore))
        return rows


@dataclass
class _Node:
    name: str
    direct: Decimal = Decimal("0")
    children: Dict[str, "_Node"] = field(default_factory=dict)
    total: Decimal = Decimal("0")


def _add_path(root: _Node, parts: Iterable[str], value: Decimal) -> None:
    node = root
    for part in parts:
        if part not in node.children:
            node.children[part] = _Node(part)
        node = node.children[part]
    node.direct += value


def _compute_totals(node: _Node) -> Decimal:
    total = node.direct
    for child in node.children.values():
        total += _compute_totals(child)
    node.total = total
    return total


def _edges_out(root: _Node) -> List[str]:
    lines: List[str] = []
    for child in root.children.values():
        lines.append(f"budget [{_format_number(child.total)}] {child.name}")
        lines.extend(_edges_out_children(child))
    return lines


def _edges_out_children(node: _Node) -> List[str]:
    lines: List[str] = []
    for child in node.children.values():
        lines.append(f"{node.name} [{_format_number(child.total)}] {child.name}")
        lines.extend(_edges_out_children(child))
    return lines


def _edges_in(root: _Node) -> List[str]:
    lines: List[str] = []
    for child in root.children.values():
        lines.extend(_edges_in_children(child))
        lines.append(f"{child.name} [{_format_number(child.total)}] budget")
        lines.append("")
    return lines


def _edges_in_children(parent: _Node) -> List[str]:
    lines: List[str] = []
    for child in parent.children.values():
        lines.append(f"{child.name} [{_format_number(child.total)}] {parent.name}")
        lines.extend(_edges_in_children(child))
    return lines


def _build_lines(rows: List[Tuple[List[str], str, Decimal]]) -> List[str]:
    in_root = _Node("budget")
    out_root = _Node("budget")

    for parts, direction, valore in rows:
        if direction == "in":
            _add_path(in_root, parts, valore)
        else:
            _add_path(out_root, parts, valore)

    _compute_totals(in_root)
    _compute_totals(out_root)

    lines = []
    in_lines = _edges_in(in_root)
    out_lines = _edges_out(out_root)
    if out_lines and in_lines and in_lines[-1] != "":
        in_lines.append("")
    lines.extend(in_lines)
    lines.extend(out_lines)
    lines.append(FINAL_LINE)
    return lines


def _default_output_path(input_path: str) -> str:
    base, _ = os.path.splitext(input_path)
    return f"{base}.txt"


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Converte CSV (categoria,in_out,valore) in formato SankeyMATIC."
    )
    parser.add_argument("csv_path", help="Percorso al CSV di input")
    parser.add_argument(
        "-o",
        "--output",
        help="Percorso del file TXT di output (default: stesso nome del CSV)",
    )
    args = parser.parse_args()

    rows = _load_rows(args.csv_path)
    lines = _build_lines(rows)
    output_path = args.output or _default_output_path(args.csv_path)

    with open(output_path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write("\n".join(lines))
        handle.write("\n")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
