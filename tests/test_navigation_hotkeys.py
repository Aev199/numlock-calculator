"""Regression coverage for window-local navigation profiles."""
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

sys.modules.setdefault('webview', types.SimpleNamespace(
    Window=object, create_window=lambda *a, **kw: object(),
    start=lambda *a, **kw: None,
))
import app
from hotkey_config import navigation_help_text


class NavigationHotkeyTests(unittest.TestCase):
    def test_default_persistence_validation_and_conflicts(self):
        with tempfile.TemporaryDirectory() as directory:
            storage = app.Storage(Path(directory) / 'state.json')
            api = app.AppApi(storage)
            self.assertEqual(api.bootstrap()['ui_settings']['navigation_profile'], 'alt_arrows')
            self.assertEqual(api.set_ui_settings({'navigation_profile': 'ctrl_shift_wasd'})['navigation_profile'], 'ctrl_shift_wasd')
            self.assertEqual(app.AppApi(storage).bootstrap()['ui_settings']['navigation_profile'], 'ctrl_shift_wasd')
            self.assertEqual(api.set_ui_settings({'navigation_profile': []})['navigation_profile'], 'ctrl_shift_wasd')
            with patch.object(app, 'configure_global_hotkey', create=True) as configure:
                self.assertFalse(api.set_global_hotkey('ctrl+shift+w')['ok'])
                configure.assert_not_called()
            # Existing global shortcut stays registered; conflicting profile is rejected.
            api.set_ui_settings({'navigation_profile': 'off'})
            with patch.object(app, 'configure_global_hotkey', return_value={'ok': True}, create=True):
                self.assertTrue(api.set_global_hotkey('ctrl+shift+w')['ok'])
            self.assertEqual(api.set_ui_settings({'navigation_profile': 'ctrl_shift_wasd'})['navigation_profile'], 'off')
            self.assertEqual(api.get_global_hotkey()['hotkey'], 'ctrl+shift+w')

    def test_native_help_follows_profile(self):
        text = "Alt+← / Alt+→ — режимы\nAlt+↑ — компактный режим\nAlt+↓ — полный режим"
        self.assertEqual(navigation_help_text(text, 'alt_arrows'), text)
        self.assertIn('Ctrl+Shift+W — компактный режим', navigation_help_text(text, 'ctrl_shift_wasd'))
        self.assertNotIn('Alt+', navigation_help_text(text, 'off'))

    @unittest.skipUnless(shutil.which('node'), 'Node.js is required for JS behavior checks')
    def test_renderer_matcher_including_russian_layout_and_no_interception(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / 'renderer/app-shell-v2.ux.js').read_text(encoding='utf-8')
        source = source[source.index('  const NAVIGATION_LABELS'):source.index('  // Window-local shortcuts')]
        program = "const state = { ui: {} }; const assert = require('node:assert/strict');\n" + source + """
        function check(profile, event, expected) {
            state.ui.navigation_profile = profile;
            assert.equal(navigationDirection(event), expected);
        }
        check('alt_arrows', {altKey:true, key:'ArrowLeft'}, 'left');
        check('alt_arrows', {altKey:true, key:'ArrowUp'}, 'up');
        check('ctrl_shift_arrows', {ctrlKey:true, shiftKey:true, key:'ArrowDown'}, 'down');
        check('ctrl_shift_wasd', {ctrlKey:true, shiftKey:true, code:'KeyA', key:'Ф'}, 'left');
        check('ctrl_shift_wasd', {ctrlKey:true, shiftKey:true, code:'KeyD', key:'В'}, 'right');
        check('ctrl_shift_wasd', {ctrlKey:true, shiftKey:true, code:'KeyW', key:'Ц'}, 'up');
        check('ctrl_shift_wasd', {ctrlKey:true, shiftKey:true, code:'KeyS', key:'Ы'}, 'down');
        check('ctrl_shift_wasd', {ctrlKey:true, shiftKey:true, key:'ArrowLeft'}, '');
        check('ctrl_shift_wasd', {altKey:true, key:'ArrowLeft'}, '');
        check('ctrl_shift_wasd', {shiftKey:true, code:'KeyA'}, '');
        check('ctrl_shift_wasd', {ctrlKey:true, shiftKey:true, code:'KeyA', isComposing:true}, '');
        check('ctrl_shift_wasd', {ctrlKey:true, shiftKey:true, code:'KeyA', target:{closest:()=>true}}, '');
        check('off', {altKey:true, key:'ArrowUp'}, '');
        check('unknown', {altKey:true, key:'ArrowRight'}, 'right');
        """
        result = subprocess.run(['node', '-e', program], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
