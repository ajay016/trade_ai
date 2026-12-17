"""Render the existing TradeHum wordmark as the public link preview, offline."""
from pathlib import Path

from playwright.sync_api import sync_playwright


PUBLIC = Path(__file__).resolve().parents[1] / 'portal/static/portal/public'


def render():
    logo = (PUBLIC / 'tradehum-logo.svg').read_text(encoding='utf-8')
    # Illustrative candles frame the wordmark, keeping the centre clear for cropped previews.
    levels = [462, 408, 427, 372, 315, 340, 283, 295, 266, 278, 234, 214, 249,
              193, 199, 173, 215, 236, 267, 246, 296, 252, 187, 214, 144, 97]
    bars = []
    for i, (start, end) in enumerate(zip(levels, levels[1:])):
        x = 24 + i * 48
        top, bottom = sorted((start, end))
        color = '#ff692f' if end > start else '#d0f237'
        bars.append(f'<g fill="{color}"><rect x="{x-1}" y="{top-15}" width="2" height="{bottom-top+38}"/>'
                    f'<rect x="{x-10}" y="{top}" width="20" height="{bottom-top}" rx="2"/></g>')
    html = """<!doctype html><style>
      body { margin:0; background:linear-gradient(119deg,#111316,#20252a 58%,#121416); }
      main { height:100vh; display:grid; place-items:center; isolation:isolate; }
      main::before, main::after, .chart { content:''; position:absolute; inset:0; z-index:-1; }
      main::before { background:linear-gradient(#ffffff0c 1px,transparent 1px),
        linear-gradient(90deg,#ffffff0c 1px,transparent 1px); background-size:48px 48px; }
      .chart { opacity:.44; }
      main::after { background:radial-gradient(ellipse 54% 54% at 50% 50%,#121417 47%,transparent),
        radial-gradient(ellipse at left bottom,#ff692f1a,transparent 49%); }
      .logo { width:640px; display:flex; }
    </style><main><svg class="chart" viewBox="0 0 1200 630">""" + ''.join(bars) + (
        '</svg><div class="logo">' + logo + '</div></main>')
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={'width':1200, 'height':630})
        page.set_content(html)
        page.screenshot(path=str(PUBLIC / 'tradehum-share.jpg'), type='jpeg', quality=94)
        browser.close()


if __name__ == '__main__':
    render()
