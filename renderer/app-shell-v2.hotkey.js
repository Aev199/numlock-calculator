  const settingsButton = byId('settingsButton');
  dom.settingsButton = settingsButton;

  const HOTKEY_DISPLAY = {
    ctrl: 'Ctrl',
    alt: 'Alt',
    shift: 'Shift',
    meta: 'Win',
    Control: 'Ctrl',
    Alt: 'Alt',
    Shift: 'Shift',
    Meta: 'Win',
    ' ': 'Space',
    NumLock: 'NumLock',
    'num lock': 'NumLock',
    Escape: 'Esc',
    Enter: 'Enter',
    Tab: 'Tab',
    Backspace: 'Backspace',
    Delete: 'Delete',
    Insert: 'Insert',
    Home: 'Home',
    End: 'End',
    PageUp: 'PageUp',
    PageDown: 'PageDown',
    ArrowLeft: '←',
    ArrowRight: '→',
    ArrowUp: '↑',
    ArrowDown: '↓',
    CapsLock: 'CapsLock',
    ScrollLock: 'ScrollLock',
    PrintScreen: 'PrintScreen',
  };

  const KEYPAD_NAVIGATION_ALIASES = new Set([
    'Insert', 'Delete', 'Home', 'End', 'PageUp', 'PageDown',
    'ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown',
  ]);

  function isKeypadNavigationAlias(event) {
    return Number(event.location) === 3 && KEYPAD_NAVIGATION_ALIASES.has(String(event.key || ''));
  }

  function browserHotkeyKey(event) {
    const key = String(event.key || '');
    if (['Control', 'Alt', 'Shift', 'Meta'].includes(key)) return '';
    if (key === ' ') return 'space';
    if (key === 'NumLock') return 'num lock';
    if (key === 'PageUp') return 'page up';
    if (key === 'PageDown') return 'page down';
    if (key === 'ArrowLeft') return 'left';
    if (key === 'ArrowRight') return 'right';
    if (key === 'ArrowUp') return 'up';
    if (key === 'ArrowDown') return 'down';
    if (key === 'Escape') return 'escape';
    if (key === 'Enter') return 'enter';
    if (key === 'Tab') return 'tab';
    if (key === 'CapsLock') return 'caps lock';
    if (key === 'ScrollLock') return 'scroll lock';
    if (key === 'PrintScreen') return 'print screen';
    if (/^F(?:[1-9]|1[0-9]|2[0-4])$/i.test(key)) return key.toLowerCase();
    if (key.length === 1) return key.toLowerCase();
    return key.toLowerCase().replace(/\s+/g, ' ');
  }

  function hotkeyFromEvent(event) {
    const key = browserHotkeyKey(event);
    if (!key) return null;
    const modifiers = [];
    if (event.ctrlKey) modifiers.push('ctrl');
    if (event.altKey) modifiers.push('alt');
    if (event.shiftKey) modifiers.push('shift');
    if (event.metaKey) modifiers.push('windows');
    return [...modifiers, key].join('+');
  }

  function hotkeyDisplay(value) {
    return String(value || '')
      .split('+')
      .map(part => HOTKEY_DISPLAY[part] || HOTKEY_DISPLAY[part.toLowerCase()] || (
        /^f\d+$/i.test(part) ? part.toUpperCase() : part.length === 1 ? part.toUpperCase() : part
      ))
      .join(' + ');
  }

  function setupSettingsTabs(content) {
    const nav = document.createElement('div');
    nav.className = 'settings-tabs';
    nav.setAttribute('role', 'tablist');
    nav.setAttribute('aria-label', 'Разделы настроек');
    const pages = Array.from(content.children);
    function activate(index) {
      pages.forEach((page, i) => {
        const active = index === i;
        page.classList.toggle('hidden', !active);
        nav.children[i].setAttribute('aria-selected', String(active));
        nav.children[i].tabIndex = active ? 0 : -1;
      });
      content.scrollTop = 0;
      nav.children[index].focus();
    }
    pages.forEach((page, i) => {
      const tab = document.createElement('button');
      tab.type = 'button';
      tab.textContent = page.dataset.label;
      tab.id = page.id + 'Tab';
      tab.setAttribute('role', 'tab');
      tab.setAttribute('aria-controls', page.id);
      page.setAttribute('role', 'tabpanel');
      page.setAttribute('aria-labelledby', tab.id);
      tab.addEventListener('click', () => activate(i));
      tab.addEventListener('keydown', event => {
        if (event.altKey || event.ctrlKey || event.metaKey) return;
        const next = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: pages.length - 1 }[event.key];
        if (next === undefined) return;
        event.preventDefault();
        activate((next + pages.length) % pages.length);
      });
      nav.appendChild(tab);
    });
    content.before(nav);
    activate(0);
  }

  function renderSettingsDrawer() {
    dom.drawerTitle.textContent = 'Настройки';
    dom.drawerSubtitle.textContent = '';
    dom.drawerContent.replaceChildren();

    const content = document.createElement('div');
    content.className = 'settings-content';
    content.innerHTML = `
      <div id="settingsGeneral" data-label="Общие">
        <section class="settings-section">
          <span class="settings-label">Ввод и окно</span>
          <label class="settings-checkbox">
            <input id="selectResultOnEnter" type="checkbox">
            <span>Выделять результат в строке ввода</span>
          </label>
          <p class="settings-help">Новое выражение сразу заменит результат.</p>
          <div class="hotkey-status" id="behaviorStatus" role="status"></div>
          <label class="settings-checkbox">
            <input id="focusCalculatorOnRestore" type="checkbox">
            <span>При открытии окна переходить в калькулятор</span>
          </label>
        </section>
      </div>
      <div id="settingsNumbers" data-label="Числа">
        <section class="settings-section">
          <span class="settings-label">Формат результатов</span>
          <div class="format-settings-grid">
            <label class="format-setting">
              <span>Вид записи</span>
              <select id="numberFormatSelect" class="settings-select">
                <option value="auto">Автоматический</option>
                <option value="engineering">Инженерный (e кратно 3)</option>
              </select>
            </label>
            <label class="format-setting">
              <span>Знаков после запятой</span>
              <input id="precisionInput" class="settings-number" type="number" min="0" max="15" step="1">
            </label>
            <label class="format-setting">
              <span>Разделитель</span>
              <select id="decimalSeparatorSelect" class="settings-select">
                <option value=".">Точка (1.23)</option>
                <option value=",">Запятая (1,23)</option>
              </select>
            </label>
          </div>
          <div class="hotkey-status" id="formatStatus" role="status"></div>
        </section>
      </div>
      <div id="settingsKeys" data-label="Клавиши">
        <section class="settings-section">
          <label class="settings-label" for="navigationProfileSelect">Горячие клавиши навигации</label>
          <select id="navigationProfileSelect" class="settings-select" aria-describedby="navigationProfileHelp">
            <option value="alt_arrows">Alt + стрелки (по умолчанию)</option>
            <option value="ctrl_shift_wasd">Ctrl+Shift + WASD</option>
            <option value="ctrl_shift_arrows">Ctrl+Shift + стрелки</option>
            <option value="off">Отключены</option>
          </select>
          <p class="settings-help" id="navigationProfileHelp"></p>
          <div class="hotkey-status" id="navigationProfileStatus" role="status"></div>
        </section>
        <div class="settings-divider" aria-hidden="true"></div>
        <section class="settings-section">
          <label class="settings-label" for="globalHotkeyCapture">Глобальная клавиша</label>
          <div class="hotkey-capture-row">
            <input class="hotkey-capture" id="globalHotkeyCapture" type="text" readonly
              aria-describedby="globalHotkeyHelp globalHotkeyStatus">
            <button class="hotkey-save" id="globalHotkeySave" type="button">Сохранить</button>
          </div>
          <p class="settings-help" id="globalHotkeyHelp">
            Нажмите поле, затем нужную комбинацию.
          </p>
          <div class="hotkey-status" id="globalHotkeyStatus" role="status"></div>
        </section>
      </div>
      <div id="settingsUpdates" data-label="Обновления">
      </div>
    `;
    dom.drawerContent.appendChild(content);
    setupSettingsTabs(content);

    const capture = content.querySelector('#globalHotkeyCapture');
    const save = content.querySelector('#globalHotkeySave');
    const status = content.querySelector('#globalHotkeyStatus');
    const formatSelect = content.querySelector('#numberFormatSelect');
    const precisionInput = content.querySelector('#precisionInput');
    const separatorSelect = content.querySelector('#decimalSeparatorSelect');
    const formatStatus = content.querySelector('#formatStatus');
    const selectResultOnEnter = content.querySelector('#selectResultOnEnter');
    const focusCalculatorOnRestore = content.querySelector('#focusCalculatorOnRestore');
    const behaviorStatus = content.querySelector('#behaviorStatus');
    const navigationSelect = content.querySelector('#navigationProfileSelect');
    const navigationHelp = content.querySelector('#navigationProfileHelp');
    const navigationStatus = content.querySelector('#navigationProfileStatus');
    function refreshNavigationHelp() {
      const profile = navigationProfile();
      navigationSelect.value = profile;
      const [modes, up, down] = navigationLabels();
      navigationHelp.textContent = up
        ? modes + ' — вкладки; ' + up + ' — компактный, ' + down + ' — полный.'
          + (profile === 'ctrl_shift_arrows' ? ' Эти сочетания заменят выделение текста со стрелками.' : '')
        : 'Вкладки и компактный режим доступны через интерфейс.';
      const compactHelp = content.querySelector('.settings-compact-help');
      if (compactHelp) compactHelp.textContent = compactNavigationHelp();
    }
    refreshNavigationHelp();
    navigationSelect.addEventListener('change', async () => {
      const requested = navigationSelect.value;
      navigationSelect.disabled = true;
      navigationStatus.textContent = '';
      navigationStatus.className = 'hotkey-status';
      try {
        const response = await state.api.set_ui_settings({ navigation_profile: requested });
        state.ui = { ...state.ui, ...(response || {}) };
        if (navigationProfile() !== requested) {
          navigationStatus.textContent = 'Сочетание занято глобальной клавишей NumCalc.';
          navigationStatus.className = 'hotkey-status error';
        }
      } catch (_) {
        navigationStatus.textContent = 'Не удалось сохранить настройку';
        navigationStatus.className = 'hotkey-status error';
      } finally {
        navigationSelect.disabled = false;
        refreshNavigationHelp();
      }
    });
    let pending = state.ui.global_hotkey || 'num lock';
    capture.value = hotkeyDisplay(pending);
    formatSelect.value = state.settings.number_format || 'auto';
    precisionInput.value = String(state.settings.precision ?? 6);
    separatorSelect.value = state.settings.decimal_separator || '.';
    selectResultOnEnter.checked = state.ui.select_result_on_enter !== false;
    focusCalculatorOnRestore.checked = state.ui.focus_calculator_on_restore !== false;

    const setStatus = (message, kind = '') => {
      status.textContent = message;
      status.className = `hotkey-status${kind ? ` ${kind}` : ''}`;
    };

    const setFormatStatus = (message, kind = '') => {
      formatStatus.textContent = message;
      formatStatus.className = `hotkey-status${kind ? ` ${kind}` : ''}`;
    };

    const setBehaviorStatus = (message, kind = '') => {
      behaviorStatus.textContent = message;
      behaviorStatus.className = `hotkey-status${kind ? ` ${kind}` : ''}`;
    };

    async function saveFormatSettings() {
      const precision = normalizeDecimalPlacesInput(
        precisionInput.value,
        state.settings.precision ?? 6,
      );
      precisionInput.value = String(precision);
      setFormatStatus('');
      try {
        const response = await state.api.set_settings({
          number_format: formatSelect.value,
          precision,
          decimal_separator: separatorSelect.value,
        });
        if (!response || !Number.isInteger(response.precision)) {
          setFormatStatus(response?.error || 'Не удалось сохранить формат', 'error');
          return;
        }
        applySettings(response);
        if (state.mode === 'calculator') {
          setInputValue(state.calculator.expression);
          scheduleCalculatorPreview(0);
        } else if (state.mode === 'units') {
          setInputValue(state.units.expression);
          scheduleUnitsPreview(0);
        } else {
          void calculateInterpolation();
        }
        setFormatStatus('');
      } catch (_) {
        setFormatStatus('Не удалось сохранить формат', 'error');
      }
    }

    [formatSelect, precisionInput, separatorSelect].forEach(control => {
      control.addEventListener('change', saveFormatSettings);
    });

    selectResultOnEnter.addEventListener('change', async () => {
      const enabled = selectResultOnEnter.checked;
      selectResultOnEnter.disabled = true;
      setBehaviorStatus('');
      try {
        const response = await state.api.set_ui_settings({
          select_result_on_enter: enabled,
        });
        state.ui = { ...state.ui, ...(response || {}) };
        selectResultOnEnter.checked = state.ui.select_result_on_enter !== false;
        setBehaviorStatus('');
      } catch (_) {
        selectResultOnEnter.checked = state.ui.select_result_on_enter !== false;
        setBehaviorStatus('Не удалось сохранить настройку', 'error');
      } finally {
        selectResultOnEnter.disabled = false;
      }
    });

    focusCalculatorOnRestore.addEventListener('change', async () => {
      const enabled = focusCalculatorOnRestore.checked;
      focusCalculatorOnRestore.disabled = true;
      setBehaviorStatus('');
      try {
        const response = await state.api.set_ui_settings({
          focus_calculator_on_restore: enabled,
        });
        state.ui = { ...state.ui, ...(response || {}) };
        focusCalculatorOnRestore.checked = state.ui.focus_calculator_on_restore !== false;
        setBehaviorStatus('');
      } catch (_) {
        focusCalculatorOnRestore.checked = state.ui.focus_calculator_on_restore !== false;
        setBehaviorStatus('Не удалось сохранить настройку', 'error');
      } finally {
        focusCalculatorOnRestore.disabled = false;
      }
    });

    capture.addEventListener('focus', () => {
      capture.classList.add('is-listening');
      capture.value = 'Нажмите комбинацию…';
      setStatus('');
    });
    capture.addEventListener('blur', () => {
      capture.classList.remove('is-listening');
      capture.value = hotkeyDisplay(pending);
    });
    capture.addEventListener('keydown', event => {
      if (event.key === 'Tab' && !event.ctrlKey && !event.altKey && !event.metaKey) return;
      event.preventDefault();
      event.stopPropagation();
      if (event.key === 'Escape') {
        pending = state.ui.global_hotkey || 'num lock';
        save.disabled = true;
        capture.blur();
        setStatus('Изменение отменено');
        return;
      }
      if (isKeypadNavigationAlias(event)) {
        setStatus('Клавиша цифрового блока не может заменять отдельную навигационную клавишу', 'error');
        return;
      }
      const next = hotkeyFromEvent(event);
      if (!next) {
        setStatus('Добавьте основную клавишу после Ctrl, Alt, Shift или Win', 'error');
        return;
      }
      pending = next;
      capture.value = hotkeyDisplay(next);
      setStatus('Нажмите «Сохранить» для применения');
      save.disabled = false;
    });
    save.addEventListener('click', async () => {
      save.disabled = true;
      setStatus('Проверка…');
      try {
        const response = await state.api.set_global_hotkey(pending);
        if (!response?.ok) {
          setStatus(response?.error || 'Комбинация занята или недоступна', 'error');
          save.disabled = false;
          return;
        }
        state.ui.global_hotkey = response.hotkey;
        capture.value = response.display || hotkeyDisplay(response.hotkey);
        setStatus(`Сохранено: ${response.display || hotkeyDisplay(response.hotkey)}`, 'success');
      } catch (_) {
        setStatus('Не удалось зарегистрировать комбинацию', 'error');
        save.disabled = false;
      }
    });
  }

  settingsButton?.addEventListener('click', () => openDrawer('settings'));
