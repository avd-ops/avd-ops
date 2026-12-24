"""Pure-stdlib deterministic YAML 1.2 subset parser (Guardrail 6).

Personal project, not for production, as is, not affiliated with the author's
employer or Microsoft.

Supports the deterministic YAML subset used by T6 constraints and T4
design-philosophy profiles without PyYAML:
  - UTF-8 text input
  - YAML 1.2 whitespace-preceded `#` comments outside quotes (preserving `#`
    inside unquoted tokens such as `ref:anchor#fragment` or URLs)
  - Block mappings using `: ` or `:<EOL>` outside quotes/flow brackets
  - Block sequences (`- item`, including nested blocks and `- key: val`)
  - Arbitrarily nested flow lists (`[...]`) and flow mappings (`{...}`)
  - Typed scalars: `null`/`~`, bool (`true`/`false`), int, float,
    single/double-quoted strings, and unquoted strings
  - Rejects tab characters outside quotes and duplicate mapping keys with line numbers
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

_INT_RE = re.compile(r"^[+-]?(?:0|[1-9][0-9]*)$")
_FLOAT_RE = re.compile(
    r"^[+-]?(?:(?:[0-9]+\.[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?|[0-9]+[eE][+-]?[0-9]+)$"
)


class YamlSubsetError(ValueError):
    """Raised when YAML subset parsing fails, always including a 1-based line number."""


def _strip_comment_and_check_tabs(line: str, lineno: int) -> str:
    """Strip YAML 1.2 whitespace-preceded `#` comments and reject unquoted tabs."""
    in_single = False
    in_double = False
    escaped = False
    for idx, ch in enumerate(line):
        if in_double:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_double = False
            continue
        if in_single:
            if ch == "'":
                # Escaped '' inside single quotes is handled when unquoting;
                # toggling twice keeps quote state accurate.
                in_single = False
            continue
        if ch == "\t":
            raise YamlSubsetError(f"Line {lineno}: tab characters are not allowed in YAML indentation or syntax.")
        if ch == "'":
            in_single = True
        elif ch == '"':
            in_double = True
        elif ch == "#" and (idx == 0 or line[idx - 1] == " "):
            return line[:idx].rstrip(" ")
    if in_single or in_double:
        raise YamlSubsetError(f"Line {lineno}: unterminated quoted string.")
    return line.rstrip(" ")


def _preprocess_lines(text: str) -> list[tuple[int, int, str]]:
    """Return list of (lineno, indent, stripped_content) for non-empty lines."""
    text = text.removeprefix("\ufeff")
    raw_lines = text.splitlines()
    result: list[tuple[int, int, str]] = []
    for idx, raw in enumerate(raw_lines, start=1):
        if "\r" in raw:
            raw = raw.rstrip("\r")
        cleaned = _strip_comment_and_check_tabs(raw, idx)
        if not cleaned.strip(" "):
            continue
        stripped = cleaned.lstrip(" ")
        indent = len(cleaned) - len(stripped)
        if indent == 0 and stripped in ("---", "..."):
            continue
        result.append((idx, indent, stripped))
    return result


def _parse_double_quoted(raw: str, lineno: int) -> str:
    if len(raw) < 2 or raw[0] != '"' or raw[-1] != '"':
        raise YamlSubsetError(f"Line {lineno}: invalid double-quoted string.")
    out: list[str] = []
    i = 1
    end = len(raw) - 1
    while i < end:
        ch = raw[i]
        if ch != "\\":
            out.append(ch)
            i += 1
            continue
        i += 1
        if i >= end:
            raise YamlSubsetError(f"Line {lineno}: trailing backslash in double-quoted string.")
        esc = raw[i]
        i += 1
        simple = {
            '"': '"',
            "\\": "\\",
            "/": "/",
            "0": "\0",
            "a": "\a",
            "b": "\b",
            "e": "\x1b",
            "f": "\f",
            "n": "\n",
            "r": "\r",
            "t": "\t",
            "v": "\v",
            " ": " ",
        }
        if esc in simple:
            out.append(simple[esc])
        elif esc == "x" and i + 2 <= end:
            try:
                out.append(chr(int(raw[i : i + 2], 16)))
            except ValueError as exc:
                raise YamlSubsetError(f"Line {lineno}: invalid \\x escape sequence.") from exc
            i += 2
        elif esc == "u" and i + 4 <= end:
            try:
                out.append(chr(int(raw[i : i + 4], 16)))
            except ValueError as exc:
                raise YamlSubsetError(f"Line {lineno}: invalid \\u escape sequence.") from exc
            i += 4
        elif esc == "U" and i + 8 <= end:
            try:
                out.append(chr(int(raw[i : i + 8], 16)))
            except ValueError as exc:
                raise YamlSubsetError(f"Line {lineno}: invalid \\U escape sequence.") from exc
            i += 8
        else:
            raise YamlSubsetError(f"Line {lineno}: unsupported escape sequence \\{esc}.")
    return "".join(out)


def _parse_single_quoted(raw: str, lineno: int) -> str:
    if len(raw) < 2 or raw[0] != "'" or raw[-1] != "'":
        raise YamlSubsetError(f"Line {lineno}: invalid single-quoted string.")
    return raw[1:-1].replace("''", "'")


def _parse_scalar(token: str, lineno: int) -> Any:
    s = token.strip(" ")
    if not s:
        return None
    if s[0] == '"':
        pos = 1
        escaped = False
        while pos < len(s):
            ch = s[pos]
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                if pos != len(s) - 1:
                    raise YamlSubsetError(
                        f"Line {lineno}: unexpected trailing content after double-quoted scalar."
                    )
                return _parse_double_quoted(s, lineno)
            pos += 1
        raise YamlSubsetError(f"Line {lineno}: unterminated double-quoted scalar.")
    if s[0] == "'":
        pos = 1
        while pos < len(s):
            if s[pos] == "'":
                if pos + 1 < len(s) and s[pos + 1] == "'":
                    pos += 2
                    continue
                if pos != len(s) - 1:
                    raise YamlSubsetError(
                        f"Line {lineno}: unexpected trailing content after single-quoted scalar."
                    )
                return _parse_single_quoted(s, lineno)
            pos += 1
        raise YamlSubsetError(f"Line {lineno}: unterminated single-quoted scalar.")
    if s in ("null", "Null", "NULL", "~"):
        return None
    if s in ("true", "True", "TRUE"):
        return True
    if s in ("false", "False", "FALSE"):
        return False
    if _INT_RE.match(s):
        return int(s)
    if _FLOAT_RE.match(s):
        return float(s)
    return s


def _find_mapping_colon(text: str, allow_flow_key_adjacent: bool = False) -> int:
    """Return index of key/value separating `:` outside quotes and flow brackets, or -1."""
    in_single = False
    in_double = False
    escaped = False
    bracket_depth = 0
    brace_depth = 0
    n = len(text)
    for i, ch in enumerate(text):
        if in_double:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_double = False
            continue
        if in_single:
            if ch == "'":
                in_single = False
            continue
        if ch == "'":
            in_single = True
        elif ch == '"':
            in_double = True
        elif ch == "[":
            bracket_depth += 1
        elif ch == "]":
            if bracket_depth > 0:
                bracket_depth -= 1
        elif ch == "{":
            brace_depth += 1
        elif ch == "}":
            if brace_depth > 0:
                brace_depth -= 1
        elif ch == ":" and bracket_depth == 0 and brace_depth == 0:
            nxt = text[i + 1] if i + 1 < n else ""
            if nxt in ("", " "):
                return i
            if allow_flow_key_adjacent and i > 0 and text[i - 1] in ('"', "'", "]", "}"):
                return i
    return -1


def _parse_flow(text: str, lineno: int) -> tuple[Any, int]:
    """Parse a flow list or flow mapping starting at text[0], returning (value, next_index)."""
    n = len(text)

    def skip_ws(pos: int) -> int:
        while pos < n and text[pos] in (" ", "\n"):
            pos += 1
        return pos

    def parse_val(pos: int) -> tuple[Any, int]:
        pos = skip_ws(pos)
        if pos >= n:
            raise YamlSubsetError(f"Line {lineno}: unexpected end of flow expression.")
        ch = text[pos]
        if ch == "[":
            return parse_list(pos)
        if ch == "{":
            return parse_dict(pos)
        if ch in ('"', "'"):
            q = ch
            start = pos
            pos += 1
            esc = False
            while pos < n:
                c = text[pos]
                if q == '"' and esc:
                    esc = False
                    pos += 1
                    continue
                if q == '"' and c == "\\":
                    esc = True
                    pos += 1
                    continue
                if c == q:
                    if q == "'" and pos + 1 < n and text[pos + 1] == "'":
                        pos += 2
                        continue
                    pos += 1
                    return _parse_scalar(text[start:pos], lineno), pos
                pos += 1
            raise YamlSubsetError(f"Line {lineno}: unterminated quoted string in flow collection.")
        start = pos
        while pos < n and text[pos] not in (",", "]", "}"):
            pos += 1
        raw = text[start:pos].strip(" ")
        if not raw:
            raise YamlSubsetError(f"Line {lineno}: empty value in flow collection.")
        return _parse_scalar(raw, lineno), pos

    def parse_list(pos: int) -> tuple[list[Any], int]:
        assert text[pos] == "["
        pos += 1
        items: list[Any] = []
        pos = skip_ws(pos)
        if pos < n and text[pos] == "]":
            return items, pos + 1
        while True:
            val, pos = parse_val(pos)
            items.append(val)
            pos = skip_ws(pos)
            if pos >= n:
                raise YamlSubsetError(f"Line {lineno}: unclosed flow list '['.")
            if text[pos] == ",":
                pos += 1
                pos = skip_ws(pos)
                if pos < n and text[pos] == "]":
                    return items, pos + 1
                continue
            if text[pos] == "]":
                return items, pos + 1
            raise YamlSubsetError(f"Line {lineno}: expected ',' or ']' in flow list, got {text[pos]!r}.")

    def parse_dict(pos: int) -> tuple[dict[Any, Any], int]:
        assert text[pos] == "{"
        pos += 1
        mapping: dict[Any, Any] = {}
        pos = skip_ws(pos)
        if pos < n and text[pos] == "}":
            return mapping, pos + 1
        while True:
            pos = skip_ws(pos)
            if pos >= n:
                raise YamlSubsetError(f"Line {lineno}: unclosed flow mapping '{{'.")
            # Read key up to `:` outside quotes/brackets
            key_start = pos
            in_q: str | None = None
            esc = False
            colon_pos = -1
            while pos < n:
                c = text[pos]
                if in_q == '"':
                    if esc:
                        esc = False
                    elif c == "\\":
                        esc = True
                    elif c == '"':
                        in_q = None
                    pos += 1
                    continue
                if in_q == "'":
                    if c == "'":
                        if pos + 1 < n and text[pos + 1] == "'":
                            pos += 2
                            continue
                        in_q = None
                    pos += 1
                    continue
                if c in ('"', "'"):
                    in_q = c
                    pos += 1
                    continue
                if c == ":":
                    nxt = text[pos + 1] if pos + 1 < n else ""
                    prev = text[pos - 1] if pos > key_start else ""
                    if nxt in (" ", ",", "}", "") or prev in ('"', "'"):
                        colon_pos = pos
                        break
                if c in (",", "}", "[", "{", "]"):
                    break
                pos += 1
            if colon_pos < 0:
                raise YamlSubsetError(f"Line {lineno}: expected ':' in flow mapping entry.")
            raw_key = text[key_start:colon_pos].strip(" ")
            if not raw_key:
                raise YamlSubsetError(f"Line {lineno}: empty key in flow mapping.")
            key = _parse_scalar(raw_key, lineno)
            if key in mapping:
                raise YamlSubsetError(f"Line {lineno}: duplicate mapping key {key!r}.")
            pos = colon_pos + 1
            val, pos = parse_val(pos)
            mapping[key] = val
            pos = skip_ws(pos)
            if pos >= n:
                raise YamlSubsetError(f"Line {lineno}: unclosed flow mapping '{{'.")
            if text[pos] == ",":
                pos += 1
                pos = skip_ws(pos)
                if pos < n and text[pos] == "}":
                    return mapping, pos + 1
                continue
            if text[pos] == "}":
                return mapping, pos + 1
            raise YamlSubsetError(f"Line {lineno}: expected ',' or '}}' in flow mapping, got {text[pos]!r}.")

    pos = skip_ws(0)
    if text[pos] == "[":
        return parse_list(pos)
    if text[pos] == "{":
        return parse_dict(pos)
    raise YamlSubsetError(f"Line {lineno}: expected '[' or '{{' for flow collection.")


def _flow_bracket_balance(text: str) -> int:
    """Return unclosed flow bracket/brace count outside quotes."""
    depth = 0
    in_single = False
    in_double = False
    esc = False
    for ch in text:
        if in_double:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_double = False
            continue
        if in_single:
            if ch == "'":
                in_single = False
            continue
        if ch == "'":
            in_single = True
        elif ch == '"':
            in_double = True
        elif ch in ("[", "{"):
            depth += 1
        elif ch in ("]", "}"):
            depth -= 1
    return depth


def _parse_value_expression(
    lines: list[tuple[int, int, str]], idx: int, inline_text: str, lineno: int
) -> tuple[Any, int]:
    """Parse an inline value (including multi-line flow collections)."""
    stripped = inline_text.strip(" ")
    if stripped.startswith(("[", "{")):
        buf = stripped
        cur = idx
        while _flow_bracket_balance(buf) > 0:
            cur += 1
            if cur >= len(lines):
                raise YamlSubsetError(f"Line {lineno}: unclosed flow collection.")
            buf = buf + " " + lines[cur][2]
        val, end_pos = _parse_flow(buf, lineno)
        trailing = buf[end_pos:].strip(" ")
        if trailing:
            raise YamlSubsetError(
                f"Line {lineno}: unexpected trailing characters after flow collection: {trailing!r}."
            )
        return val, cur + 1
    return _parse_scalar(stripped, lineno), idx + 1


def _is_seq_line(content: str) -> bool:
    return content == "-" or content.startswith("- ")


def _parse_block(lines: list[tuple[int, int, str]], idx: int, expected_indent: int) -> tuple[Any, int]:
    if idx >= len(lines):
        return None, idx
    lineno, indent, content = lines[idx]
    if indent < expected_indent:
        return None, idx
    if _is_seq_line(content):
        return _parse_sequence(lines, idx, indent)
    if _find_mapping_colon(content) >= 0:
        return _parse_mapping(lines, idx, indent)
    if content.startswith(("[", "{")):
        return _parse_value_expression(lines, idx, content, lineno)
    return _parse_scalar(content, lineno), idx + 1


def _parse_sequence(lines: list[tuple[int, int, str]], idx: int, seq_indent: int) -> tuple[list[Any], int]:
    items: list[Any] = []
    n = len(lines)
    while idx < n:
        lineno, indent, content = lines[idx]
        if indent < seq_indent:
            break
        if indent > seq_indent:
            raise YamlSubsetError(
                f"Line {lineno}: unexpected indentation ({indent} spaces, expected {seq_indent})."
            )
        if not _is_seq_line(content):
            break

        after_dash = content[1:].lstrip(" ") if len(content) > 1 else ""
        if not after_dash:
            # Bare `-`: child block follows on next line with greater indent
            if idx + 1 < n and lines[idx + 1][1] > seq_indent:
                child_val, idx = _parse_block(lines, idx + 1, lines[idx + 1][1])
                items.append(child_val)
            else:
                items.append(None)
                idx += 1
            continue

        colon_pos = _find_mapping_colon(after_dash)
        if colon_pos >= 0:
            # Compact mapping inside sequence item: `- key: val`
            item_indent = seq_indent + (len(content) - len(after_dash))
            synthetic_lines = [(lineno, item_indent, after_dash)]
            # Parse first key-value directly using the real lines array by temporarily
            # stepping into a helper that handles first entry + subsequent entries at item_indent.
            first_key_raw = after_dash[:colon_pos].strip(" ")
            if not first_key_raw:
                raise YamlSubsetError(f"Line {lineno}: empty mapping key in sequence item.")
            first_key = _parse_scalar(first_key_raw, lineno)
            first_rest = after_dash[colon_pos + 1 :].strip(" ")
            item_map: dict[Any, Any] = {}
            if first_rest:
                val, idx = _parse_value_expression(lines, idx, first_rest, lineno)
                item_map[first_key] = val
            else:
                idx += 1
                if idx < n and (
                    lines[idx][1] > item_indent
                    or (lines[idx][1] == item_indent and _is_seq_line(lines[idx][2]))
                ):
                    if _is_seq_line(lines[idx][2]):
                        val, idx = _parse_sequence(lines, idx, lines[idx][1])
                    else:
                        val, idx = _parse_block(lines, idx, lines[idx][1])
                    item_map[first_key] = val
                else:
                    item_map[first_key] = None

            if idx < n and lines[idx][1] == item_indent and not _is_seq_line(lines[idx][2]):
                more_map, idx = _parse_mapping(lines, idx, item_indent, initial=item_map)
                items.append(more_map)
            else:
                items.append(item_map)
            del synthetic_lines
            continue

        val, idx = _parse_value_expression(lines, idx, after_dash, lineno)
        items.append(val)

    return items, idx


def _parse_mapping(
    lines: list[tuple[int, int, str]],
    idx: int,
    map_indent: int,
    initial: dict[Any, Any] | None = None,
) -> tuple[dict[Any, Any], int]:
    mapping: dict[Any, Any] = dict(initial) if initial is not None else {}
    n = len(lines)
    while idx < n:
        lineno, indent, content = lines[idx]
        if indent < map_indent:
            break
        if indent > map_indent:
            raise YamlSubsetError(
                f"Line {lineno}: unexpected indentation ({indent} spaces, expected {map_indent})."
            )
        if _is_seq_line(content):
            break
        colon_pos = _find_mapping_colon(content)
        if colon_pos < 0:
            raise YamlSubsetError(f"Line {lineno}: expected mapping entry 'key: value', got {content!r}.")
        raw_key = content[:colon_pos].strip(" ")
        if not raw_key:
            raise YamlSubsetError(f"Line {lineno}: empty mapping key.")
        key = _parse_scalar(raw_key, lineno)
        if key in mapping:
            raise YamlSubsetError(f"Line {lineno}: duplicate mapping key {key!r}.")
        rest = content[colon_pos + 1 :].strip(" ")
        if rest:
            val, idx = _parse_value_expression(lines, idx, rest, lineno)
            mapping[key] = val
        else:
            idx += 1
            if idx < n and (
                lines[idx][1] > map_indent
                or (lines[idx][1] == map_indent and _is_seq_line(lines[idx][2]))
            ):
                if _is_seq_line(lines[idx][2]):
                    val, idx = _parse_sequence(lines, idx, lines[idx][1])
                else:
                    val, idx = _parse_block(lines, idx, lines[idx][1])
                mapping[key] = val
            else:
                mapping[key] = None
    return mapping, idx


def loads(text: str) -> Any:
    """Parse a YAML 1.2 subset string into Python primitives."""
    if not isinstance(text, str):
        raise TypeError("yaml_subset.loads expects a str.")
    lines = _preprocess_lines(text)
    if not lines:
        return {}
    value, next_idx = _parse_block(lines, 0, lines[0][1])
    if next_idx < len(lines):
        lineno, indent, content = lines[next_idx]
        raise YamlSubsetError(
            f"Line {lineno}: unexpected top-level content at indent {indent}: {content!r}."
        )
    return value


def load_file(path: str | Path) -> Any:
    """Read and parse a UTF-8 YAML 1.2 subset file."""
    return loads(Path(path).read_text(encoding="utf-8"))
