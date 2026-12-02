"""Optional browser QA using installed Edge, without downloading a browser."""
import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright
from src.config import ROOT


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url',default='http://127.0.0.1:8501')
    args=parser.parse_args()
    out=ROOT/'outputs/ui';out.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',headless=True)
        page=browser.new_page(viewport={'width':1600,'height':1050},device_scale_factor=1)
        errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
        page.goto(args.url,wait_until='networkidle')
        page.get_by_role('heading',name='Chọn âm thanh truy vấn').wait_for()
        page.get_by_role('button',name='Tìm 5 âm thanh tương đồng').wait_for()
        page.wait_for_timeout(600)
        page.screenshot(path=str(out/'home.png'),full_page=True)
        page.get_by_text('Mẫu trong CSDL',exact=True).click()
        page.get_by_text('Đoạn âm thanh',exact=True).wait_for()
        page.get_by_role('button',name='Tìm 5 âm thanh tương đồng').click()
        page.get_by_role('heading',name='Kết quả gần nhất',exact=True).wait_for(timeout=60000)
        page.get_by_role('tab',name='B5 · Xếp hạng').wait_for()
        page.get_by_role('button',name='Chuẩn bị gói kết quả đầy đủ (.zip)').wait_for()
        page.wait_for_timeout(600)
        page.get_by_role('heading',name='Kết quả gần nhất',exact=True).scroll_into_view_if_needed()
        page.screenshot(path=str(out/'query.png'),full_page=True)
        page.get_by_role('tab',name='B4 · Khoảng cách').click()
        page.get_by_text('Xem phép tính của ứng viên',exact=True).scroll_into_view_if_needed()
        page.wait_for_timeout(400)
        page.screenshot(path=str(out/'distance.png'),full_page=True)
        page.set_viewport_size({'width':900,'height':1000})
        page.screenshot(path=str(out/'tablet.png'),full_page=True)
        browser.close()
        if errors:raise RuntimeError(errors)
        print('Browser QA passed:',out)


if __name__=='__main__':main()
