"""Optional Chromium regression checks. Run in a separate process from unittest."""

import os
from pathlib import Path
import sys
import tempfile
import types

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def check(page, api, html):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_default_timeout(5000)

    def bridge(method, args):
        if method in {"update_state", "window_focus_changed", "set_compact_window"}:
            return {}
        if method.startswith("_"):
            raise ValueError(method)
        return getattr(api, method)(*args)

    page.expose_function("bridge", bridge)
    page.set_content(html.replace("<head>", """<head><script>
      window.copies = [];
      window.remembered = [];
      window.pywebview = {api: new Proxy({
        copy_text: async text => { copies.push(text); return true; },
        remember_calculation: text => {
          remembered.push(text);
          return bridge('remember_calculation', [text]);
        },
      }, {get: (obj, name) => name === 'then' ? undefined :
        obj[name] || ((...args) => bridge(name, args))})};
    </script>"""))
    page.wait_for_function("!!window.__numcalcSnapshot?.()")
    page.click("#interpolationTab")
    page.evaluate("""() => {
      pywebview.api.interpolate = async data => {
        const result = await bridge('interpolate', [data]);
        await new Promise(resolve => window.release = resolve);
        return result;
      };
    }""")
    for key, value in zip(["X0", "Y0", "X1", "Y1", "X"], ["2", "120", "6", "180", "3.5"]):
        page.fill("#interpolation1d" + key, value)
    page.wait_for_function("!!window.release")
    page.click("#interpolationClearButton")
    page.evaluate("release()")
    expect(page.locator("#interpolationResultValue")).to_have_text("Заполните две точки и x")

    page.click("#calculatorModeTab")
    editor = page.locator("#expressionInput")
    editor.fill("5 m + 2 m")
    editor.press("Enter")
    expect(editor).to_have_value("7 м")
    expect(page.locator(".history-entry")).to_have_count(1)
    page.locator("#historySearch").fill("5")
    page.keyboard.press("Control+c")
    assert page.evaluate("copies") == []
    editor.press("Control+c")
    page.evaluate("window.__numcalcOnToggleHide()")
    assert page.evaluate("copies") == ["7 м"]
    assert page.evaluate("remembered") == []

    page.click("#unitsModeTab")
    category = page.locator("#unitCategory")
    category.select_option("length")
    editor.fill("5")
    page.select_option("#sourceUnitSelect", "m")
    page.select_option("#targetUnitSelect", "cm")
    # Commit in the same event loop turn, before the delayed pair save.
    page.evaluate("""() => {
      const convert = pywebview.api.convert_units;
      pywebview.api.convert_units = async (...args) => {
        const response = await convert(...args);
        if (args[4]) window.converted = response;
        return response;
      };
      unitCategory.value = 'pressure';
      unitCategory.dispatchEvent(new Event('change', {bubbles: true}));
      expressionInput.dispatchEvent(new KeyboardEvent('keydown', {key:'Enter', bubbles:true}));
    }""")
    page.wait_for_function("!!window.converted")
    assert page.evaluate("converted.state.pairs.length") == ["m", "cm"]
    category.select_option("length")
    expect(page.locator("#sourceUnitSelect")).to_have_value("m")
    expect(page.locator("#targetUnitSelect")).to_have_value("cm")
    assert not errors, errors


def main():
    sys.path.insert(0, str(ROOT))
    with tempfile.TemporaryDirectory() as directory, sync_playwright() as playwright:
        os.environ["LOCALAPPDATA"] = directory
        sys.modules["webview"] = types.SimpleNamespace(Window=object, create_window=None, start=None)
        import app_keyboard  # Install the same engine and API extensions as the desktop entry point.
        import app
        import app_renderer

        api = app.AppApi(app.Storage(Path(directory) / "test.json"))
        api.set_ui_settings({"onboarding_seen": True, "compact_mode": False})
        browser = playwright.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        try:
            page = browser.new_page(viewport={"width": 384, "height": 432})
            check(page, api, app_renderer.render_document(ROOT / "renderer"))
        finally:
            browser.close()
    print("Renderer checks passed")


if __name__ == "__main__":
    main()
