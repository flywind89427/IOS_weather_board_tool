#!/usr/bin/env python3
"""確認 readme.md 裡嵌入的小工具程式碼與 widget/weather-widget.js 一致。

readme 需要內嵌完整程式碼，因為實際操作是在手機上從 readme 複製貼進 Scriptable。
但同一份內容存在兩個地方就會漂移，所以用這支腳本釘住，由 CI 執行。
"""

import pathlib
import re
import sys

README = pathlib.Path("readme.md")
WIDGET = pathlib.Path("widget/weather-widget.js")
BLOCK = re.compile(
    r"<!-- BEGIN widget/weather-widget\.js -->\s*```javascript\n(.*?)```\s*"
    r"<!-- END widget/weather-widget\.js -->",
    re.DOTALL,
)


def main():
    match = BLOCK.search(README.read_text(encoding="utf-8"))
    if not match:
        print(
            "readme.md 找不到 widget 程式碼區塊。"
            "區塊必須夾在 <!-- BEGIN widget/weather-widget.js --> 與 END 註解之間。",
            file=sys.stderr,
        )
        sys.exit(1)

    embedded = match.group(1).rstrip("\n")
    actual = WIDGET.read_text(encoding="utf-8").rstrip("\n")

    if embedded == actual:
        print(f"readme 的程式碼與 {WIDGET} 一致（{len(actual.splitlines())} 行）")
        return

    embedded_lines = embedded.splitlines()
    actual_lines = actual.splitlines()
    print(
        f"readme.md 嵌入的程式碼與 {WIDGET} 不一致："
        f"readme {len(embedded_lines)} 行、檔案 {len(actual_lines)} 行。",
        file=sys.stderr,
    )
    for index, (left, right) in enumerate(zip(embedded_lines, actual_lines), 1):
        if left != right:
            print(f"  第一處差異在第 {index} 行：", file=sys.stderr)
            print(f"    readme: {left}", file=sys.stderr)
            print(f"    檔案  : {right}", file=sys.stderr)
            break
    print("兩邊都要更新。", file=sys.stderr)
    sys.exit(1)


if __name__ == "__main__":
    main()
