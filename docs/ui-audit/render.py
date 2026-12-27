"""Render the three offline design studies and build visual indexes from actual PNGs."""
import sys
from html import escape
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "llm-os/tests/smoke"))

def sheet(page, folder, images, target, width, thumb):
    tiles = ''.join(f'<figure><img src="{p.as_uri()}"><figcaption>{escape(p.stem)}</figcaption></figure>' for p in images)
    page.set_viewport_size({"width":width,"height":240})
    page.set_content(f"""<!doctype html><style>*{{box-sizing:border-box}}body{{margin:0;background:#e7edf0;color:#172b38;padding:16px;font:15px Segoe UI,Arial,sans-serif}}main{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}}figure{{margin:0;background:white;padding:8px;border:1px solid #c7d2d9}}img{{width:100%;height:{thumb}px;object-fit:contain;background:#f1f4f5}}figcaption{{padding:5px}}</style><main>{tiles}</main>""")
    page.evaluate("Promise.all([...document.images].map(i=>i.decode()))")
    page.screenshot(path=folder/target,full_page=True)

if __name__=="__main__":
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel="chrome",args=["--disable-background-networking","--host-resolver-rules=MAP * ~NOTFOUND"])
        page=browser.new_page(viewport={"width":1536,"height":864})
        page.route("http*/**",lambda route:route.abort())
        concepts=HERE/"concepts"
        for name in "abc":
            page.goto((concepts/(name+".html")).as_uri())
            page.screenshot(path=concepts/(name+".png"))
        sheet(page,concepts,[concepts/(n+".png") for n in "abc"],"comparison.png",1536,264)
        before=HERE/"before"
        images=sorted(before.glob("[0-9]*.png"))+sorted(before.glob("layout-*.png"))
        sheet(page,before,images,"contact-sheet.png",1320,226)
        browser.close()
