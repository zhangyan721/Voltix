"""Voltix 启动入口（无控制台窗口）。"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from voltix.app import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
