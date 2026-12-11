"""把定稿 Markdown 手册转成 docx 流水线要求的单文件 HTML。"""

from __future__ import annotations

import html
import re
import sys
from pathlib import Path

# 路径按脚本位置推导，换机器 / 换目录都不用改
ROOT = Path(__file__).resolve().parents[1]
_BASE = ROOT / "output" / "20261203-voltix-manual"

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else _BASE / "stage1" / "organized_draft.md"
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else _BASE / "stage2" / "formatted-Voltix说明文档.html"


def inline(text: str) -> str:
    t = html.escape(text.strip())
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    return t


def is_table_row(line: str) -> bool:
    s = line.strip()
    return s.startswith("|") and s.endswith("|") and s.count("|") >= 3


def split_row(line: str) -> list[str]:
    s = line.strip().strip("|")
    return [c.strip() for c in s.split("|")]


def main() -> int:
    lines = SRC.read_text(encoding="utf-8").splitlines()

    blocks: list[tuple[str, object]] = []  # (kind, payload)
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        s = line.strip()

        if not s:
            i += 1
            continue

        if s.startswith("```"):
            i += 1
            buf = []
            while i < n and not lines[i].strip().startswith("```"):
                buf.append(lines[i].rstrip())
                i += 1
            i += 1
            blocks.append(("code", buf))
            continue

        if s in ("---", "***", "___"):
            i += 1
            continue

        if s.startswith("# "):
            blocks.append(("title", s[2:].strip()))
            i += 1
            continue

        if s.startswith("### "):
            blocks.append(("h2", s[4:].strip()))
            i += 1
            continue

        if s.startswith("## "):
            blocks.append(("h1", s[3:].strip()))
            i += 1
            continue

        if s.startswith("> "):
            buf = []
            while i < n and lines[i].strip().startswith(">"):
                buf.append(lines[i].strip()[1:].strip())
                i += 1
            blocks.append(("quote", " ".join(buf)))
            continue

        if is_table_row(s) and i + 1 < n and re.match(r"^\|[\s:|-]+\|$", lines[i + 1].strip()):
            header = split_row(s)
            i += 2
            rows = []
            while i < n and is_table_row(lines[i]):
                rows.append(split_row(lines[i]))
                i += 1
            blocks.append(("table", (header, rows)))
            continue

        if re.match(r"^[-*] ", s):
            items = []
            while i < n and re.match(r"^[-*] ", lines[i].strip()):
                items.append(lines[i].strip()[2:].strip())
                i += 1
            blocks.append(("ul", items))
            continue

        if re.match(r"^\d+\. ", s):
            items = []
            while i < n and re.match(r"^\d+\. ", lines[i].strip()):
                items.append(re.sub(r"^\d+\.\s*", "", lines[i].strip()))
                i += 1
            blocks.append(("ol", items))
            continue

        # 段落：直到空行或新块起始
        buf = [s]
        i += 1
        while i < n:
            nxt = lines[i].strip()
            if not nxt or nxt.startswith(("#", ">", "```", "|")) or re.match(r"^[-*] |^\d+\. ", nxt) or nxt in ("---",):
                break
            buf.append(nxt)
            i += 1
        blocks.append(("p", " ".join(buf)))

    title = "Voltix 外设电量管家 使用与运维说明"
    for kind, payload in blocks:
        if kind == "title":
            title = str(payload)
            break

    body: list[str] = []
    toc_entries: list[tuple[int, str, str]] = []
    ch_index = -1
    sub_index = 0
    for kind, payload in blocks:
        if kind == "title":
            continue
        if kind == "h1":
            ch_index += 1
            sub_index = 0
            hid = f"section-{ch_index + 1}"
            toc_entries.append((1, hid, str(payload)))
            body.append(f'<h1 id="{hid}" class="doc-h1">{inline(str(payload))}</h1>')
        elif kind == "h2":
            sub_index += 1
            hid = f"section-{ch_index + 1}-{sub_index}"
            toc_entries.append((2, hid, str(payload)))
            body.append(f'<h2 id="{hid}" class="doc-h2">{inline(str(payload))}</h2>')
        elif kind == "p":
            text = str(payload)
            if re.match(r"^（\d+）", text) or text.startswith("提示：") or text.startswith("注意："):
                body.append(f'<p class="doc-note">&nbsp;&nbsp;{inline(text)}</p>')
            else:
                body.append(f'<p class="doc-p">{inline(text)}</p>')
        elif kind == "quote":
            body.append(f'<p class="doc-callout">&nbsp;&nbsp;{inline(str(payload))}</p>')
        elif kind == "ul":
            items = "".join(f"<li>{inline(x)}</li>" for x in payload)  # type: ignore[union-attr]
            body.append(f'<ul class="doc-ul">{items}</ul>')
        elif kind == "ol":
            items = "".join(f"<li>{inline(x)}</li>" for x in payload)  # type: ignore[union-attr]
            body.append(f'<ol class="doc-ol">{items}</ol>')
        elif kind == "table":
            header, rows = payload  # type: ignore[misc]
            width = len(header)
            thead = "".join(f"<th>{inline(c)}</th>" for c in header)
            trs = []
            for row in rows:
                row = row[:width] + [""] * (width - len(row))
                tds = "".join(f"<td>{inline(c)}</td>" for c in row)
                trs.append(f"<tr>{tds}</tr>")
            body.append(
                '<table class="doc-table">'
                f"<thead><tr>{thead}</tr></thead><tbody>{''.join(trs)}</tbody>"
                "</table>"
            )
        elif kind == "code":
            code_lines = "".join(f"<p class=\"code-line\">{html.escape(l) or '&nbsp;'}</p>" for l in payload)  # type: ignore[union-attr]
            body.append(f'<table class="code-box"><tbody><tr><td>{code_lines}</td></tr></tbody></table>')

    toc_items = []
    for level, hid, label in toc_entries:
        cls = "toc-lv1" if level == 1 else "toc-lv2"
        toc_items.append(f'<li class="{cls}"><a href="#{hid}">{inline(label)}</a></li>')
    toc = "".join(toc_items)

    css = """
@page {
  size: A4;
  margin: var(--margin-page);
  @bottom-center { content: counter(page); font-family: var(--ff-body); font-size: var(--fs-page-num); color: var(--color-muted); }
}
@page cover {
  margin: var(--margin-page);
  @bottom-center { content: none; }
}
section[role="cover"] { page: cover; }

:root {
  --ff-body: "SimSun", "宋体", serif;
  --ff-heading: "Microsoft YaHei", "微软雅黑", sans-serif;
  --ff-mono: "Consolas", "Courier New", monospace;

  --fs-cover-kicker: 11pt;
  --fs-cover-title: 34pt;
  --fs-cover-sub: 14pt;
  --fs-h1: 20pt;
  --fs-h2: 14pt;
  --fs-body: 12pt;
  --fs-table: 10.5pt;
  --fs-code: 9.5pt;
  --fs-code-inline: 10.5pt;
  --fs-toc: 9.5pt;
  --fs-note: 11pt;
  --fs-page-num: 9pt;

  --lh-body: 1.75;
  --lh-heading: 1.35;
  --lh-toc: 1.28;

  --fw-bold: 700;
  --fw-normal: 400;

  --color-primary: #1F4FD8;
  --color-text: #1F2430;
  --color-heading: #141A28;
  --color-muted: #5B6475;
  --color-border: #C9D2E0;
  --color-thead: #EDF2FB;
  --color-callout-bg: #EEF4FB;
  --color-code-bg: #F5F7FA;
  --color-zebra: #FAFBFD;

  --spacing-paragraph: 0.55em;
  --spacing-section: 1.5em;
  --spacing-block: 0.9em;
  --spacing-cover: 5.2cm;

  --border-hair: 0.75pt;
  --border-accent: 3pt;
  --cell-pad: 5pt 7pt;
  --margin-page: 2.4cm;
  --page-content-width: 16.2cm;
}

body {
  max-width: var(--page-content-width);
  margin-left: auto;
  margin-right: auto;
  font-family: var(--ff-body);
  font-size: var(--fs-body);
  line-height: var(--lh-body);
  color: var(--color-text);
}

p { margin: 0; }

.doc-p {
  font-family: var(--ff-body);
  font-size: var(--fs-body);
  line-height: var(--lh-body);
  color: var(--color-text);
  text-align: justify;
  text-indent: 2em;
  margin-top: var(--spacing-paragraph);
  margin-bottom: var(--spacing-paragraph);
}

.doc-h1 {
  font-family: var(--ff-heading);
  font-size: var(--fs-h1);
  line-height: var(--lh-heading);
  font-weight: var(--fw-bold);
  color: var(--color-heading);
  text-align: left;
  margin-top: var(--spacing-section);
  margin-bottom: var(--spacing-block);
}

.doc-h2 {
  font-family: var(--ff-heading);
  font-size: var(--fs-h2);
  line-height: var(--lh-heading);
  font-weight: var(--fw-bold);
  color: var(--color-primary);
  text-align: left;
  margin-top: var(--spacing-block);
  margin-bottom: var(--spacing-paragraph);
}

.doc-ul, .doc-ol {
  margin-top: var(--spacing-paragraph);
  margin-bottom: var(--spacing-paragraph);
  padding-left: var(--spacing-section);
}

.doc-ul li, .doc-ol li {
  font-family: var(--ff-body);
  font-size: var(--fs-body);
  line-height: var(--lh-body);
  color: var(--color-text);
  text-align: justify;
  text-indent: 0;
  margin-bottom: var(--spacing-paragraph);
}

.doc-table {
  width: 100%;
  border-collapse: collapse;
  margin-top: var(--spacing-block);
  margin-bottom: var(--spacing-block);
}

.doc-table th {
  font-family: var(--ff-heading);
  font-size: var(--fs-table);
  font-weight: var(--fw-bold);
  color: var(--color-heading);
  background: var(--color-thead);
  border: var(--border-hair) solid var(--color-border);
  padding: var(--cell-pad);
  text-align: left;
}

.doc-table td {
  font-family: var(--ff-body);
  font-size: var(--fs-table);
  color: var(--color-text);
  border: var(--border-hair) solid var(--color-border);
  padding: var(--cell-pad);
  text-align: left;
  text-indent: 0;
}

.doc-callout {
  font-family: var(--ff-body);
  font-size: var(--fs-note);
  line-height: var(--lh-body);
  color: var(--color-text);
  background: var(--color-callout-bg);
  border-left: var(--border-accent) solid var(--color-primary);
  padding: var(--cell-pad);
  margin-top: var(--spacing-block);
  margin-bottom: var(--spacing-block);
  text-indent: 0;
}

.doc-note {
  font-family: var(--ff-body);
  font-size: var(--fs-note);
  line-height: var(--lh-body);
  color: var(--color-muted);
  text-indent: 2em;
  margin-top: var(--spacing-paragraph);
  margin-bottom: var(--spacing-paragraph);
}

code {
  font-family: var(--ff-mono);
  font-size: var(--fs-code-inline);
  line-height: var(--lh-body);
  color: var(--color-primary);
}

.code-box {
  width: 100%;
  border-collapse: collapse;
  margin-top: var(--spacing-block);
  margin-bottom: var(--spacing-block);
}

.code-box td {
  background: var(--color-code-bg);
  border: var(--border-hair) solid var(--color-border);
  padding: var(--cell-pad);
}

.code-line {
  font-family: var(--ff-mono);
  font-size: var(--fs-code);
  line-height: var(--lh-heading);
  color: var(--color-text);
  text-indent: 0;
  text-align: left;
}

.cover-kicker {
  font-family: var(--ff-heading);
  font-size: var(--fs-cover-kicker);
  color: var(--color-primary);
  text-align: center;
  text-indent: 0;
  margin-top: var(--spacing-cover);
}

.cover-title {
  font-family: var(--ff-heading);
  font-size: var(--fs-cover-title);
  font-weight: var(--fw-bold);
  color: var(--color-heading);
  text-align: center;
  text-indent: 0;
  margin-top: var(--spacing-block);
}

.cover-sub {
  font-family: var(--ff-heading);
  font-size: var(--fs-cover-sub);
  color: var(--color-muted);
  text-align: center;
  text-indent: 0;
  margin-top: var(--spacing-block);
}

.cover-meta {
  font-family: var(--ff-body);
  font-size: var(--fs-note);
  color: var(--color-muted);
  text-align: center;
  text-indent: 0;
  margin-top: var(--spacing-paragraph);
}

.toc-title {
  font-family: var(--ff-heading);
  font-size: var(--fs-h1);
  font-weight: var(--fw-bold);
  color: var(--color-heading);
  text-align: left;
  text-indent: 0;
  margin-top: var(--spacing-block);
  margin-bottom: var(--spacing-block);
}

.toc-list, .toc-list ol, .toc-list ul { list-style: none; }

.toc-list {
  margin-top: var(--spacing-block);
  padding-left: 0;
}

.toc-list > li.toc-lv1 {
  font-family: var(--ff-heading);
  font-size: var(--fs-toc);
  line-height: var(--lh-toc);
  color: var(--color-heading);
  text-indent: 0;
  margin-top: var(--spacing-paragraph);
  margin-bottom: 0;
}

.toc-list > li.toc-lv2 {
  font-family: var(--ff-body);
  font-size: var(--fs-toc);
  line-height: var(--lh-toc);
  color: var(--color-muted);
  text-indent: 0;
  padding-left: var(--spacing-section);
  margin-top: 0;
  margin-bottom: 0;
}

.toc-list a { color: var(--color-heading); }
"""

    try:
        import re as _re
        from pathlib import Path as _Path

        _init = _Path(__file__).resolve().parents[1] / "voltix" / "__init__.py"
        version = _re.search(r'__version__\s*=\s*"([^"]+)"', _init.read_text(encoding="utf-8")).group(1)
    except Exception:
        version = "1.0.0"

    doc = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="docx-page-size" content="A4">
<title>{html.escape(title)}</title>
<style>{css}</style>
</head>
<body>
<section role="cover">
  <p class="cover-kicker">使用与运维说明</p>
  <p class="cover-title">Voltix 外设电量管家</p>
  <p class="cover-sub">Windows 11 系统托盘 · 多源外设电量监控</p>
  <p class="cover-meta">适用版本 v{version}</p>
  <p class="cover-meta">适用系统 Windows 10 / 11（64 位）</p>
  <p class="cover-meta">文档日期 2026 年 12 月</p>
  <p class="cover-meta">安装包 Voltix-Setup-{version}.exe</p>
</section>
<section role="cover">
<nav class="doc-toc" aria-label="文档目录">
  <p class="toc-title">目录</p>
  <ol class="toc-list">{toc}</ol>
</nav>
</section>
<section role="body" data-page-restart="1">
{chr(10).join(body)}
</section>
</body>
</html>
"""
    OUT.write_text(doc, encoding="utf-8")
    print("written", OUT, len(doc), "chars", "toc", len(toc_entries))
    return 0


if __name__ == "__main__":
    sys.exit(main())
