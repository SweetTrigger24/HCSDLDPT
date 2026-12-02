"""Exercise actual browser uploads, players, ZIP download and external queries."""
import argparse
import csv
import io
import json
import re
from pathlib import Path
import subprocess
import tempfile
import zipfile

import imageio_ffmpeg
from playwright.sync_api import sync_playwright,expect

from src.config import ROOT


def wait_idle(page):
    page.locator('[data-testid="stApp"][data-test-script-state="notRunning"]').wait_for(timeout=60000)


def wait_result(page):
    page.get_by_role('button',name='Chuẩn bị gói kết quả đầy đủ (.zip)').wait_for(timeout=60000)
    expect(page.locator('[data-testid="stException"]')).to_have_count(0)
    expect(page.locator('audio')).to_have_count(6)
    page.wait_for_function("Array.from(document.querySelectorAll('audio')).every(a => a.readyState >= 1 && a.duration > 0)",timeout=30000)
    wait_idle(page)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url',default='http://127.0.0.1:8501')
    parser.add_argument('--source',type=Path,default=ROOT/'data/audio/violin/violin_001.wav')
    args=parser.parse_args()
    out=ROOT/'outputs/review_ui';out.mkdir(exist_ok=True,parents=True)
    result={'uploads':{},'browser_errors':[]}
    with tempfile.TemporaryDirectory(prefix='cbar_browser_review_') as tmp,sync_playwright() as p:
        source=args.source.resolve()
        inputs=[source]
        for ext,codec in [('flac','flac'),('ogg','libvorbis'),('mp3','libmp3lame')]:
            target=Path(tmp)/('query.'+ext)
            subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-nostdin','-v','error','-i',str(source),
                '-c:a',codec,str(target)],check=True,capture_output=True,timeout=30)
            inputs.append(target)
        browser=p.chromium.launch(executable_path=r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',headless=True)
        page=browser.new_page(viewport={'width':1600,'height':1050})
        page.on('pageerror',lambda e:result['browser_errors'].append(str(e)))
        page.goto(args.url,wait_until='networkidle')
        page.get_by_role('heading',name='Chọn âm thanh truy vấn').wait_for()
        for path in inputs:
            mime={'.wav':'audio/wav','.flac':'audio/flac','.ogg':'audio/ogg','.mp3':'audio/mpeg'}[path.suffix]
            page.locator('input[type="file"]').set_input_files({'name':path.name,'mimeType':mime,'buffer':path.read_bytes()})
            # The selected filename is rendered after Streamlit has accepted the upload.
            try:
                page.get_by_text(path.name,exact=True).wait_for()
            except Exception:
                page.screenshot(path=str(out/'failure.png'))
                (out/'failure_body.txt').write_text(page.locator('body').inner_text(),encoding='utf-8')
                (out/'failure_progress.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
                raise
            wait_idle(page)
            page.get_by_role('button',name='Tìm 5 âm thanh tương đồng').click()
            page.get_by_text('Truy vấn: '+path.name,exact=False).wait_for(timeout=60000)
            wait_result(page)
            result['uploads'][path.suffix]={'passed':True,'audio_players':page.locator('audio').count(),
                'durations':page.locator('audio').evaluate_all('(xs)=>xs.map(x=>x.duration)')}
            if path.suffix=='.wav':
                page.get_by_role('tab',name='B5 · Xếp hạng',exact=True).click()
                with page.expect_download() as event:
                    page.get_by_role('button',name='Tải Top 10 CSV',exact=True).click()
                ranking_csv=out/'ranking_visible.csv';event.value.save_as(str(ranking_csv))
                ranking=list(csv.DictReader(io.StringIO(ranking_csv.read_text(encoding='utf-8-sig'))))
                assert ranking and not {'comment','source_key','group_type'} & set(ranking[0])
                assert not any(row['filename'].startswith('v2/') for row in ranking)
                assert not any(row['clip_id'].startswith('v2_') for row in ranking)
                assert all(row['filename']==row['instrument']+'/'+row['clip_id']+'.wav' for row in ranking)
                assert not page.get_by_text(re.compile(r'^D = [0-9.]+ · ')).count()
                page.screenshot(path=str(out/'ranking.png'),full_page=True)
                result['ranking_display']={'passed':True,'columns':list(ranking[0]),'paths_in_instrument_folders':True}
            print('Browser upload passed:',path.suffix,flush=True)
        page.get_by_role('button',name='Chuẩn bị gói kết quả đầy đủ (.zip)').click()
        download=page.get_by_role('button',name='Tải gói kết quả ZIP')
        download.wait_for(timeout=60000)
        with page.expect_download() as event:download.click()
        archive=out/'browser_query.zip';event.value.save_as(str(archive))
        with zipfile.ZipFile(archive) as z:
            assert z.testzip() is None
            payload=json.loads(z.read('12_trace.json'))
            assert len(payload['top5'])==5
            result['index_version']=payload['index_state']['version']
            result['corpus_files']=len(payload['distances'])
            result['source_audio']=str(source.relative_to(ROOT)) if source.is_relative_to(ROOT) else source.name
            result['zip_download']={'passed':True,'files':len(z.namelist()),'query':payload['query_name']}
        ood=ROOT/'data/eval_external/ood_banjo.wav'
        page.locator('input[type="file"]').set_input_files({'name':ood.name,'mimeType':'audio/wav','buffer':ood.read_bytes()})
        page.get_by_text(ood.name,exact=True).wait_for()
        wait_idle(page)
        page.get_by_role('button',name='Tìm 5 âm thanh tương đồng').click()
        wait_result(page)
        result['ood_upload']={'passed':True}
        first_slider=page.get_by_role('slider').first
        first_slider.focus();first_slider.press('ArrowRight')
        expect(page.get_by_text('Điều chỉnh bốn trọng số để tổng bằng 1,00.',exact=True)).to_be_visible(timeout=30000)
        first_slider=page.get_by_role('slider').first
        first_slider.focus();first_slider.press('ArrowLeft')
        wait_result(page)
        result['invalid_weights_recovered']={'passed':True}
        page.get_by_role('heading',name='Kết quả gần nhất',exact=True).scroll_into_view_if_needed()
        page.screenshot(path=str(out/'ood_after_upload.png'))
        browser.close()
    result['passed']=not result['browser_errors']
    (out/'browser_review.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2))
    if not result['passed']:raise SystemExit(1)


if __name__=='__main__':main()
