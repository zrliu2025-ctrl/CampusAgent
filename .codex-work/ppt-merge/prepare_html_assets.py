from pathlib import Path
from PIL import Image

root = Path("/Users/moon/Workspaces/项目文件/01-echo/程序代码/CampusAgent")
src = root / ".codex-work/ppt-merge/pdf-pages"
out = root / "output/campusagent-assets"
out.mkdir(parents=True, exist_ok=True)

with Image.open(src / "page-01.png") as image:
    image.crop((700, 0, 1600, 900)).save(out / "campus-hero.jpg", quality=92)

with Image.open(src / "page-03.png") as image:
    image.crop((430, 105, 1600, 655)).save(out / "student-day.jpg", quality=92)

with Image.open(src / "page-08.png") as image:
    image.crop((0, 0, 1600, 515)).save(out / "student-care.jpg", quality=92)

with Image.open(src / "page-05.png") as image:
    image.crop((380, 110, 1570, 760)).save(out / "product-system.jpg", quality=92)
