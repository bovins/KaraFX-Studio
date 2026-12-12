"""Run against an already started local Studio server."""
from playwright.sync_api import sync_playwright
from pathlib import Path
import sys
with sync_playwright() as p:
    b=p.chromium.launch(channel='msedge')
    pg=b.new_page(viewport={'width':1440,'height':900})
    errors=[]
    pg.on('pageerror',lambda ex:errors.append(str(ex)))
    pg.goto(sys.argv[1])
    pg.wait_for_selector('.line',timeout=8000)
    pg.wait_for_timeout(650)
    pg.screenshot(path='output/studio.png')
    pg.locator('#cards button').nth(1).click()
    pg.click('#play')
    pg.wait_for_timeout(340)
    pg.click('#play')
    pg.click('#proof')
    pg.wait_for_selector('#verified:visible',timeout=15000)
    pg.click('#closeProof')
    pg.click('#export')
    pg.wait_for_selector('#save:enabled',timeout=10000)
    print(pg.locator('#log').inner_text().encode('unicode_escape'))
    with pg.expect_download() as info:
        pg.click('#save')
    info.value.save_as('output/download.ass')
    assert Path('output/download.ass').read_text(encoding='utf8')==Path('examples/stardust.ass').read_text(encoding='utf8')
    pg.set_input_files('#assfile','examples/summer.ass')
    pg.wait_for_function("document.querySelector('#filename').textContent==='summer.ass'")
    pg.select_option('#scope','one')
    pg.click('#export')
    pg.select_option('#format','clipboard')
    pg.wait_for_selector('#save:enabled')
    pg.wait_for_function("document.querySelector('#log').textContent.includes('72 ')")
    assert not errors,errors
    print('PASS UI load, preview playback, compile, download, reimport and selection')
    b.close()
