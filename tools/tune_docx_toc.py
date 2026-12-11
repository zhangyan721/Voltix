"""压缩 Word 目录样式：目录条目行距与段距收紧，避免 70+ 条目撑出三页。"""

from __future__ import annotations

import re
import shutil
import sys
import zipfile
from pathlib import Path


def patch(docx: Path) -> None:
    tmp = docx.with_suffix(".tmpdocx")
    with zipfile.ZipFile(docx) as src, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as dst:
        for item in src.infolist():
            data = src.read(item.filename)
            if item.filename == "word/styles.xml":
                xml = data.decode("utf-8")
                m = re.search(r'<w:style [^>]*w:styleId="[0-9A-Za-z]+"[^>]*>\s*<w:name w:val="toc 1".*?</w:style>', xml, re.S)
                if not m:
                    raise SystemExit("找不到 toc 1 样式")
                block = m.group(0)
                fixed = re.sub(
                    r'<w:spacing w:before="\d+" w:after="\d+" w:line="\d+"/>',
                    '<w:spacing w:before="55" w:after="0" w:line="222"/>',
                    block,
                )
                fixed = fixed.replace('<w:sz w:val="24"/>', '<w:sz w:val="21"/>')
                fixed = fixed.replace('<w:szCs w:val="24"/>', '<w:szCs w:val="21"/>')
                xml = xml.replace(block, fixed)
                data = xml.encode("utf-8")
            dst.writestr(item, data)
    shutil.move(str(tmp), str(docx))


if __name__ == "__main__":
    patch(Path(sys.argv[1]))
    print("toc style tuned")
