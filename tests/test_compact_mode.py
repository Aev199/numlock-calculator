import os
import sys
import tempfile
import types
import unittest
from pathlib import Path

fake_webview = types.SimpleNamespace(
    Window=object,
    create_window=lambda *args, **kwargs: object(),
    start=lambda *args, **kwargs: None,
)
sys.modules.setdefault('webview', fake_webview)

import calc_engine
from calc_engine_runtime import CalculatorSession

calc_engine.CalculatorSession = CalculatorSession

import app
import app_renderer
import app_window

app_window.install(app)


class FakeNativeWindow:
    def __init__(self):
        self.MinimumSize = None
        self.InvokeRequired = False
        self._scale = 1.0


class FakeResizableWindow:
    def __init__(self, width=420, height=500):
        self.width = width
        self.height = height
        self.min_size = app_window.FULL_MIN_SIZE
        self.native = FakeNativeWindow()
        self.resize_calls = []

    def resize(self, width, height):
        self.width = width
        self.height = height
        self.resize_calls.append((width, height))


class CompactModeTests(unittest.TestCase):
    def test_compact_setting_defaults_off_and_survives_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            storage = app.Storage(Path(directory) / 'state.json')
            api = app.AppApi(storage)
            self.assertFalse(api.bootstrap()['ui_settings']['compact_mode'])

            updated = api.set_ui_settings({'compact_mode': True})
            self.assertTrue(updated['compact_mode'])
            restored = app.AppApi(storage).bootstrap()
            self.assertTrue(restored['ui_settings']['compact_mode'])

            app.AppApi(storage).set_ui_settings({'compact_mode': False})
            self.assertFalse(
                app.AppApi(storage).bootstrap()['ui_settings']['compact_mode']
            )

    def test_native_window_uses_measured_compact_height_and_restores_canonical_full_height(self):
        saved_window = app._window
        saved_quitting = app._quitting
        try:
            window = FakeResizableWindow(width=420, height=500)
            app._window = window
            app._quitting = False
            api = app.AppApi(app.Storage(None))

            compact = api.set_compact_window(True, 176)
            self.assertTrue(compact['ok'])
            self.assertEqual(compact['height'], 176)
            self.assertEqual(window.min_size, (app_window.COMPACT_MIN_SIZE[0], 176))
            self.assertEqual(window.resize_calls[-1], (420, 176))
            if os.name == 'nt' and window.native.MinimumSize is not None:
                self.assertEqual(window.native.MinimumSize.Width, app_window.COMPACT_MIN_SIZE[0])
                self.assertEqual(window.native.MinimumSize.Height, 176)

            overlay = api.set_compact_window(True, 340)
            self.assertTrue(overlay['ok'])
            self.assertEqual(window.resize_calls[-1], (420, 340))
            self.assertEqual(window.min_size, (app_window.COMPACT_MIN_SIZE[0], 340))

            full = api.set_compact_window(False)
            self.assertTrue(full['ok'])
            self.assertEqual(window.min_size, app_window.FULL_MIN_SIZE)
            self.assertEqual(full['height'], app_window.DEFAULT_WINDOW_HEIGHT)
            self.assertEqual(
                window.resize_calls[-1],
                (420, app_window.DEFAULT_WINDOW_HEIGHT),
            )
            if os.name == 'nt' and window.native.MinimumSize is not None:
                self.assertEqual(window.native.MinimumSize.Width, app_window.FULL_MIN_SIZE[0])
                self.assertEqual(window.native.MinimumSize.Height, app_window.FULL_MIN_SIZE[1])
        finally:
            app._window = saved_window
            app._quitting = saved_quitting

    def test_full_mode_ignores_pathological_runtime_monitor_height(self):
        saved_window = app._window
        saved_quitting = app._quitting
        try:
            # pywebview/WinForms may transiently expose a work-area-sized height
            # during native state changes. It must never become the restored full
            # calculator height.
            window = FakeResizableWindow(width=384, height=1040)
            app._window = window
            app._quitting = False
            api = app.AppApi(app.Storage(None))

            api.set_compact_window(True, 178)
            # Simulate a stale/native runtime height being observed again before
            # the expand request.
            window.height = 1040
            full = api.set_compact_window(False)
            self.assertTrue(full['ok'])
            self.assertEqual(full['height'], app_window.DEFAULT_WINDOW_HEIGHT)
            self.assertEqual(
                window.resize_calls[-1],
                (384, app_window.DEFAULT_WINDOW_HEIGHT),
            )
        finally:
            app._window = saved_window
            app._quitting = saved_quitting

    def test_compact_height_is_bounded(self):
        saved_window = app._window
        saved_quitting = app._quitting
        try:
            window = FakeResizableWindow(width=420, height=500)
            app._window = window
            app._quitting = False
            api = app.AppApi(app.Storage(None))

            too_small = api.set_compact_window(True, 20)
            self.assertEqual(too_small['height'], app_window.COMPACT_MIN_SIZE[1])
            for height in (110, 340, 110):
                result = api.set_compact_window(True, height)
                self.assertEqual(result['height'], height)
                self.assertEqual(window.height, height)
            too_large = api.set_compact_window(True, 9999)
            self.assertEqual(too_large['height'], app_window.COMPACT_MAX_CONTENT_HEIGHT)
        finally:
            app._window = saved_window
            app._quitting = saved_quitting

    def test_calculator_toolbar_is_shared_between_layouts(self):
        html = app_renderer.render_document(Path(app.RENDERER_DIR))
        header = html.split('</header>', 1)[0]
        for control in ('paletteButton', 'memoryButton', 'variablesButton',
                        'compactTools', 'compactHistory', 'compactEnter', 'compactExpand'):
            self.assertIn(f'id="{control}"', header)
            self.assertEqual(html.count(f'id="{control}"'), 1)
        self.assertIn("state.settings.angle_mode === 'DEG'", html)
        self.assertIn("state.settings.number_base === 'DEC'", html)

    def test_renderer_contains_fitted_compact_layout_history_and_shortcuts(self):
        html = app_renderer.render_document(Path(app.RENDERER_DIR))
        self.assertIn('Компактный режим', html)
        self.assertIn('compactHelp.textContent = compactNavigationHelp()', html)
        self.assertIn('data-compact-mode="true"', html)
        self.assertIn("mode !== 'calculator'", html)
        self.assertIn('compactVisibleContentHeight', html)
        self.assertIn('openCompactHistory', html)
        self.assertIn("direction === 'up' || direction === 'down'", html)
        self.assertIn("const enableCompact = direction === 'up'", html)
        self.assertNotIn("event.code === 'KeyM'", html)
        self.assertIn("event.code === 'KeyH'", html)
        self.assertIn("event.key === 'Escape' && compactHistoryOpen()", html)
        self.assertIn('event.stopImmediatePropagation()', html)
        self.assertIn('COMPACT_OVERLAY_HEIGHT = 340', html)
        self.assertIn('compact-history-search', html)
        self.assertIn('set_compact_window', html)
        self.assertIn('.brand-title {', html)
        self.assertIn('text-overflow: clip;', html)
        self.assertIn('padding-right: 1px;', html)


if __name__ == '__main__':
    unittest.main()
