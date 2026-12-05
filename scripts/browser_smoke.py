"""Optional offline browser smoke; install playwright and Chromium to run."""
from pathlib import Path
import os

from playwright.sync_api import sync_playwright

from yt_to_wp.render import render


def main():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH'), headless=True)
        try:
            page = browser.new_page()
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.route('**/*', lambda route: route.abort())
            page.set_content(render(Path(__file__).resolve().parents[1] / 'examples/offline-job', standalone=True))
            assert page.locator('.card-count').inner_text() == '1 of 15'
            page.locator('[data-card="next"]').click()
            assert page.locator('.card-count').inner_text() == '2 of 15'
            page.locator('[data-card="flip"]').click()
            assert page.locator('.card-back').is_visible()
            page.locator('[data-card="shuffle"]').click()
            assert page.locator('.card-count').inner_text() == '1 of 15'
            page.locator('.live-vocab').first.click()
            assert page.locator('.tooltip').first.is_visible()
            for exercise in page.locator('.exercise').all():
                exercise.locator('[data-action="show"]').click()
                exercise.locator('[data-action="check"]').click()
                actual, total = exercise.locator('.feedback').inner_text().split(' of ')
                assert actual == total.split()[0]
                exercise.locator('[data-action="reset"]').click()
                assert exercise.locator('.feedback').inner_text() == ''
            assert not errors, errors
            print('PASS: offline Chromium flashcards, flip, shuffle, vocabulary tooltip, four assessment groups check/show/reset; no page errors.')
        finally:
            browser.close()


if __name__ == '__main__':
    main()
