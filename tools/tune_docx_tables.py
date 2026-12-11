"""给 docx 里所有表格行加「禁止跨页断行」，并让表头在跨页时重复。

转换器生成的表格默认允许一行被拆到两页，长单元格（比如协议表里
「取值方式」那种多行文字）会在换页处断成两截，很难看。这里直接改
document.xml：每个 <w:tr> 补 <w:cantSplit/>，首行补 <w:tblHeader/>。

用法：python tools/tune_docx_tables.py <docx 路径>
"""

from __future__ import annotations

import re
import shutil
import sys
import zipfile
from pathlib import Path

CANT_SPLIT = "<w:cantSplit/>"
TBL_HEADER = "<w:tblHeader/>"


def _para_keep(par: str) -> str:
    """给段落加 keepNext，让它和下一段（下一行）留在同一页。"""
    m = re.search(r"<w:pPr>(.*?)</w:pPr>", par, re.S)
    if m:
        if "keepNext" in m.group(1):
            return par
        return par[: m.start()] + f"<w:pPr><w:keepNext/>{m.group(1)}</w:pPr>" + par[m.end() :]
    head = re.match(r"<w:p\b[^>]*>", par)
    if not head:
        return par
    return par[: head.end()] + "<w:pPr><w:keepNext/></w:pPr>" + par[head.end() :]


def _row_keep(row: str) -> str:
    """表头行内部所有段落加 keepNext，避免表头孤零零留在页脚。"""
    return re.sub(r"<w:p\b.*?</w:p>", lambda m: _para_keep(m.group(0)), row, flags=re.S)


def _ensure_trpr(row: str, extra: str) -> str:
    """确保 <w:tr> 里有 <w:trPr>，并把 extra 放进去。"""
    m = re.search(r"<w:trPr>(.*?)</w:trPr>", row, re.S)
    if m:
        inner = m.group(1)
        if extra.strip() and extra in inner:
            return row
        merged = f"<w:trPr>{inner}{extra}</w:trPr>"
        return row[: m.start()] + merged + row[m.end() :]
    # 没有 trPr：插到 <w:tr ...> 之后
    head = re.match(r"<w:tr\b[^>]*>", row)
    if not head:
        return row
    return row[: head.end()] + f"<w:trPr>{extra}</w:trPr>" + row[head.end() :]


def process(path: Path) -> tuple[int, int]:
    tmp = path.with_suffix(".tbltmp")
    rows = 0
    headers = 0
    with zipfile.ZipFile(path) as src, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as dst:
        for item in src.infolist():
            data = src.read(item.filename)
            if item.filename == "word/document.xml":
                xml = data.decode("utf-8")

                def fix_table(match: re.Match) -> str:
                    nonlocal rows, headers
                    table = match.group(0)
                    parts = re.split(r"(<w:tr\b.*?</w:tr>)", table, flags=re.S)
                    out = []
                    first = True
                    for part in parts:
                        if part.startswith("<w:tr"):
                            part = _ensure_trpr(part, CANT_SPLIT)
                            if first:
                                part = _ensure_trpr(part, TBL_HEADER)
                                part = _row_keep(part)
                                headers += 1
                                first = False
                            rows += 1
                        out.append(part)
                    return "".join(out)

                xml = re.sub(r"<w:tbl>.*?</w:tbl>", fix_table, xml, flags=re.S)
                data = xml.encode("utf-8")
            dst.writestr(item, data)
    shutil.move(str(tmp), str(path))
    return rows, headers


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: tune_docx_tables.py <docx>")
        return 2
    path = Path(sys.argv[1])
    if not path.exists():
        print(f"missing: {path}")
        return 2
    rows, headers = process(path)
    print(f"table rows fixed: {rows} (headers: {headers})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
