# SPDX-FileCopyrightText: 2026 PSA_OVNCR
# SPDX-License-Identifier: Apache-2.0
"""Tesseract giả cho test (``DXOS_OCR_COMMAND="<python> core/tests/helpers/fake_tesseract.py"``).

Đọc hết stdin (ảnh PNG), kiểm ảnh bắt đầu bằng chữ ký PNG, rồi in một TSV cố định gồm một dòng chữ có số CCCD
hư cấu. Biến môi trường không đi vào tiến trình con (worker chỉ truyền PATH), nên hành vi điều khiển bằng tham
số dòng lệnh đặt trước ``stdin``: ``--fail`` thoát mã 3, ``--sleep N`` ngủ N giây, ``--empty`` in TSV không có
từ nào.
"""

import sys
import time

HEADER = "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext"
WORDS = [("CCCD:", 200, 400, 150, 40), ("079203012345", 370, 400, 360, 40), ("(hu", 750, 400, 60, 40),
         ("cau)", 820, 400, 80, 40)]


def main(argv: list[str]) -> int:
    data = sys.stdin.buffer.read()
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        print("not a png", file=sys.stderr)
        return 2
    if "--fail" in argv:
        return 3
    if "--sleep" in argv:
        time.sleep(float(argv[argv.index("--sleep") + 1]))
    lines = [HEADER, "1\t1\t0\t0\t0\t0\t0\t0\t1700\t2200\t-1\t"]
    if "--empty" not in argv:
        for i, (text, left, top, width, height) in enumerate(WORDS, start=1):
            lines.append(f"5\t1\t1\t1\t1\t{i}\t{left}\t{top}\t{width}\t{height}\t95.0\t{text}")
    sys.stdout.write("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
