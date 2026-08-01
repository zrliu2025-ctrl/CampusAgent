from PIL import Image

BASE = "/Users/moon/Workspaces/项目文件/01-echo/程序代码/CampusAgent/.codex-work/ppt-merge"

with Image.open(f"{BASE}/pdf-pages/page-05.png") as image:
    image.crop((420, 120, 1540, 730)).save(f"{BASE}/v5-product-overview.png")

with Image.open(f"{BASE}/pdf-pages/page-07.png") as image:
    image.crop((55, 205, 785, 675)).save(f"{BASE}/v5-private-input.png")
    image.crop((815, 205, 1545, 675)).save(f"{BASE}/v5-agent-result.png")
