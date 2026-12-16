import types
import unittest
from unittest.mock import Mock, patch

from crawler import BrowserClient, Halt, proxy_options
import test_browser


class OptionTests(unittest.TestCase):
    def test_proxy_credentials_are_separate(self):
        proxy = proxy_options('http://alice:p%40ss@proxy.example:8000')
        self.assertEqual(proxy, {'server': 'http://proxy.example:8000', 'username': 'alice', 'password': 'p@ss'})

    def test_invalid_proxy_never_echoes_secret(self):
        for value in ('https://alice:secret@proxy.example:bad', 'ftp://alice:secret@proxy.example:80',
                      'socks5://alice:secret@proxy.example:1080', 'http://proxy.example:80/?secret=1'):
            with self.assertRaises(Halt) as caught: proxy_options(value)
            self.assertNotIn('secret', str(caught.exception))
            self.assertNotIn('alice', str(caught.exception))

    def test_ipv6_proxy(self):
        self.assertEqual(proxy_options('socks5://[::1]:1080'), {'server': 'socks5://[::1]:1080'})

    def test_headless_stops_without_input(self):
        client = test_browser.BrowserTests().client(403, 'challenge-platform')
        client.headless = True
        with patch('builtins.input') as prompt:
            with self.assertRaisesRegex(Halt, 'headless'): client.request('https://trangvangvietnam.com/')
        prompt.assert_not_called()

    def test_jitter_adds_to_minimum_delay(self):
        client = test_browser.BrowserTests().client()
        client.jitter = 2
        client.delay = 5
        client.last = 98
        with patch('crawler.time.monotonic', return_value=100), patch('crawler.time.sleep') as sleep, patch('crawler.random.uniform', return_value=2):
            client.request('https://trangvangvietnam.com/')
        sleep.assert_called_once_with(5)

    def test_stealth_and_proxy_launch_options(self):
        runtime = Mock()
        context = runtime.chromium.launch_persistent_context.return_value
        context.pages = []
        plugin = Mock()
        factory = Mock(return_value=plugin)
        api = types.ModuleType('playwright.sync_api')
        api.sync_playwright = Mock()
        api.sync_playwright.return_value.start.return_value = runtime
        stealth = types.ModuleType('playwright_stealth')
        stealth.Stealth = factory
        with patch.dict('sys.modules', {'playwright.sync_api': api, 'playwright_stealth': stealth}):
            client = BrowserClient(stealth=True, proxy={'server': 'http://proxy.example:8000'}, headless=True)
        options = runtime.chromium.launch_persistent_context.call_args.kwargs
        self.assertEqual(options['proxy']['server'], 'http://proxy.example:8000')
        self.assertTrue(options['headless'])
        self.assertNotIn('user_agent', options)
        plugin.apply_stealth_sync.assert_called_once_with(context)
        client.close()

    def test_playwright_launch_drops_automation_flags(self):
        runtime = Mock()
        runtime.chromium.launch_persistent_context.return_value.pages = []
        api = types.ModuleType('playwright.sync_api')
        api.sync_playwright = Mock()
        api.sync_playwright.return_value.start.return_value = runtime
        with patch.dict('sys.modules', {'playwright.sync_api': api}):
            client = BrowserClient()
        options = runtime.chromium.launch_persistent_context.call_args.kwargs
        self.assertIn('--no-sandbox', options['ignore_default_args'])
        self.assertIn('--enable-automation', options['ignore_default_args'])
        self.assertTrue(options['chromium_sandbox'])
        client.close()

    def test_real_chrome_args_are_plain(self):
        from crawler import chrome_args
        args = chrome_args('data/p', port=9333)
        self.assertIn('--remote-debugging-port=9333', args)
        for flag in ('--no-sandbox', '--enable-automation', '--headless=new'):
            self.assertNotIn(flag, args)
        with self.assertRaises(Halt):
            chrome_args('data/p', proxy={'server': 'http://p:1', 'username': 'u', 'password': 'x'})

    def test_real_chrome_connects_over_cdp_without_stealth(self):
        runtime = Mock()
        browser = runtime.chromium.connect_over_cdp.return_value
        browser.contexts = [Mock(pages=[])]
        api = types.ModuleType('playwright.sync_api')
        api.sync_playwright = Mock()
        api.sync_playwright.return_value.start.return_value = runtime
        process = Mock()
        with patch.dict('sys.modules', {'playwright.sync_api': api}), \
             patch('crawler.launch_real_chrome', return_value=(process, 9444)) as launch:
            client = BrowserClient(stealth=True, real_chrome=True)
        launch.assert_called_once()
        runtime.chromium.connect_over_cdp.assert_called_once()
        self.assertIn('9444', runtime.chromium.connect_over_cdp.call_args.args[0])
        runtime.chromium.launch_persistent_context.assert_not_called()
        client.close()
        process.wait.assert_called()

    def test_vietnamese_challenge_title_is_blocked(self):
        client = test_browser.BrowserTests().client()
        page = '<html><head><title>Chờ một chút...</title></head><body><h1>trangvangvietnam.com</h1></body></html>'
        self.assertTrue(client._blocked(page))

    def test_challenge_clears_without_enter(self):
        client = test_browser.BrowserTests().client(403)
        pages = iter(['<title>Chờ một chút...</title>challenge-platform'] + ['<h1>Công ty A</h1><a href="tel:1">1</a>'] * 10)
        client.page.content.side_effect = lambda: next(pages)
        client.page.evaluate.return_value = '<h1>Công ty A</h1><a href="tel:1">1</a>'
        def tick(_):
            client.status = 200
        client.page.wait_for_timeout.side_effect = tick
        clock = iter(range(0, 1000, 3))
        with patch('builtins.input', side_effect=lambda *_: threading.Event().wait()), \
             patch('crawler.time.monotonic', side_effect=lambda: next(clock)), patch('crawler.time.sleep'):
            self.assertIn('Công ty A', client.request(BASE))


import threading
from crawler import BASE

if __name__ == '__main__': unittest.main()
