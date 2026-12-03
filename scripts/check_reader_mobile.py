"""With Chrome installed: uv run --with playwright python scripts/check_reader_mobile.py."""

import json
import re
from mimetypes import guess_type
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from familiar.desk.build import shell


def check_clan_signs():
    origin = 'http://reader.test'
    sign = 'ferrolho-mark.svg'
    profile = {'schema_version': 1, 'data': 'graph.json', 'family': {
        'id': 'demo-english', 'title': 'Familiar demo', 'source_language': 'en',
        'languages': ['en'], 'fictional': True}}
    graph = {'root': 'p-amaro', 'people': {'p-amaro': {'id': 'p-amaro', 'name': 'Amaro Ferrolho', 'living': False}},
             'feeds': [{'id': 'ferrolho', 'title': 'Ferrolho', 'line': 'Ferrolho', 'sign_at': 'p-amaro',
                        'poster': {'asset': '/' + sign, 'sign': {'asset': '/' + sign}},
                        'chapters': [{'id': 'first', 'year': '1896', 'title': 'The first house', 'text': 'A story.'}]}]}
    files = shell() | {'reader-profile.json': json.dumps(profile).encode(), 'graph.json': json.dumps(graph).encode(),
                       sign: b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><circle cx="16" cy="16" r="9"/></svg>'}

    def serve(route):
        url = urlsplit(route.request.url)
        name = url.path.lstrip('/') or 'index.html'
        if url.hostname != 'reader.test' or name not in files:
            route.abort()
            return
        content_type = 'text/javascript' if name.endswith('.js') else guess_type(name)[0]
        route.fulfill(body=files[name], content_type=content_type)

    with sync_playwright() as driver:
        browser = driver.chromium.launch(channel='chrome')
        page = browser.new_page(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
        page.route('**/*', serve)
        page.goto(origin)
        tree = page.locator('.tree-main')
        card_sign = tree.locator('.tile-seal').get_by_role('button', name='Ferrolho')
        expect(card_sign).to_be_visible()
        assert page.evaluate('innerWidth') == 390
        expect(tree.locator(':scope > :not(.tree-canvas)')).to_have_count(0)
        expect(tree.locator('.clan-sign')).to_have_count(1)
        card_sign.tap()
        expect(page).to_have_url(re.compile(r'#feed=ferrolho&step=1$'))
        page.locator('.feed-x').tap()
        expect(tree).to_be_visible()
        page.locator('.tabs-bottom').get_by_role('button', name='Stories').tap()
        title = page.locator('.feed-cover strong').filter(has_text='Ferrolho')
        expect(title.locator('img')).to_have_attribute('src', '/' + sign)
        expect(title.locator('img')).to_be_visible()
        browser.close()


if __name__ == '__main__':
    check_clan_signs()
