  // History you can reach: a calculation that was used gets recorded even
  // without Enter, the list works from the keyboard, and a past result goes
  // into the current expression instead of replacing it.
  const HISTORY_ROW = '.history-entry';
  let draftTimer;
  let draftReady = false;
  let draftRevision = Date.now() * 1000;
  let historyLimit = 500;

  function saveDraftSoon() {
    clearTimeout(draftTimer);
    draftTimer = setTimeout(() => {
      state.api.save_draft(state.calculator.expression, ++draftRevision, state.calculator.showingResult)
        .catch(() => showToast('Не удалось сохранить черновик'));
    }, SAVE_DELAY);
  }

  window.__numcalcSnapshot = () => draftReady && ({
    draft: state.calculator.expression,
    revision: ++draftRevision,
    isResult: state.calculator.showingResult,
    units: unitSnapshot(),
    interpolation: { one_d: interpolationValues() },
  });

  window.__numcalcOnToggleHide = () => {
    if (draftReady && state.mode === 'calculator'
        && !state.calculator.pendingCommits && !state.calculator.showingResult) {
      void rememberCurrentCalculation(normalize(dom.input.value));
    }
  };

  // Negative values and values with units keep their meaning inside an expression.
  function insertableResult(entry) {
    const text = normalize(entry.result);
    return /^[-−]/.test(text) || /[^\d\s.,eE+-]/.test(text) ? `(${text})` : text;
  }

  function insertHistoryResult(entry) {
    if (!entry || entry.pending) return;
    if (isDefinitionEntry(entry)) {
      loadHistoryEntry(entry);
      return;
    }
    if (state.mode !== 'calculator') switchMode('calculator');
    state.calculator.historyCursor = -1;
    insertAtSelection(insertableResult(entry));
  }

  // The backend evaluates the captured text, even before the preview timer fires.
  async function rememberCurrentCalculation(expression) {
    if (!expression) return;
    const epoch = state.calculator.historyEpoch;
    try {
      const response = await state.api.remember_calculation(expression);
      if (response?.history_entry) confirmHistoryEntry(null, response.history_entry, epoch);
    } catch (_) {
      showToast('Не удалось сохранить вычисление');
    }
  }

  function refreshHistory(history) {
    state.calculator.history = history;
    state.calculator.historyCursor = -1;
    reconcileHistory();
    if (compactHistoryOpen()) {
      dom.drawerContent.querySelector('.compact-history-search')?.dispatchEvent(new Event('input'));
    }
  }

  async function toggleHistoryPin(entry) {
    if (state.calculator.pendingCommits) return;
    try {
      refreshHistory(await state.api.pin_history(entry.id, !entry.pinned));
    } catch (_) {
      showToast('Не удалось изменить закрепление');
    }
  }

  async function restoreHistoryEntries(entries) {
    try {
      const history = await state.api.restore_history(entries);
      if (Array.isArray(history)) {
        refreshHistory(history);
      }
    } catch (_) {
      showToast('Не удалось вернуть записи');
    }
  }

  async function deleteHistoryEntry(entry) {
    if (!entry || entry.pending) return;
    if (state.calculator.pendingCommits) return;
    try {
      refreshHistory(await state.api.delete_history(entry.id));
    } catch (_) {
      showToast('Не удалось удалить запись');
      return;
    }
    showToast('Запись удалена', {
      label: 'Вернуть',
      run: () => void restoreHistoryEntries([entry]),
    });
  }

  function historyEntryFor(element) {
    const id = element?.closest('.history-slot')?.dataset.historyId;
    return state.calculator.history.find(item => item.id === id);
  }

  function historyRows() {
    return [...dom.historyList.querySelectorAll(HISTORY_ROW)];
  }

  dom.historyList.addEventListener('keydown', event => {
    const row = event.target.closest(HISTORY_ROW);
    if (!row || event.target !== row) return;
    const entry = historyEntryFor(row);
    if (!entry) return;
    const rows = historyRows();
    const index = rows.indexOf(row);

    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault();
      if (event.key === 'ArrowUp' && index === 0) {
        dom.historySearch.focus();
        return;
      }
      const step = event.key === 'ArrowDown' ? 1 : -1;
      rows[Math.max(0, Math.min(rows.length - 1, index + step))]?.focus();
      return;
    }
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault();
      if (event.shiftKey) loadHistoryEntry(entry);
      else insertHistoryResult(entry);
      return;
    }
    if (event.key === 'Delete') {
      event.preventDefault();
      const neighbour = rows[index + 1] || rows[index - 1] || dom.historySearch;
      void deleteHistoryEntry(entry).then(() => neighbour.focus());
      return;
    }
    if (event.key === 'Escape') {
      event.preventDefault();
      event.stopPropagation();
      restoreEditorFocus();
      return;
    }
    if ((event.ctrlKey || event.metaKey) && !event.altKey && event.code === 'KeyC') {
      event.preventDefault();
      void copyText(`${copyExpression(entry.expression)} = ${entry.result}`);
    }
  });

  // Ctrl+H lands in the search field; Down or Enter steps into the list.
  dom.historySearch.addEventListener('keydown', event => {
    if (event.key !== 'ArrowDown' && event.key !== 'Enter') return;
    const first = historyRows()[0];
    if (!first) return;
    event.preventDefault();
    first.focus();
  });

  // Ctrl+Z brings back what was just deleted, unless a text field owns undo.
  document.addEventListener('keydown', event => {
    if (!(event.ctrlKey || event.metaKey) || event.altKey || event.code !== 'KeyZ') return;
    if (!state.toastAction || (event.target.closest?.('input, textarea') && event.target.value)) return;
    event.preventDefault();
    state.toastAction();
  });

  // One menu for the full list and the compact history drawer.
  const historyMenu = document.createElement('div');
  historyMenu.className = 'history-menu hidden';
  historyMenu.setAttribute('role', 'menu');
  document.body.appendChild(historyMenu);
  let menuOrigin;

  function dismissHistoryMenu(returnFocus = false) {
    historyMenu.classList.add('hidden');
    if (returnFocus && menuOrigin?.isConnected) menuOrigin.focus();
    menuOrigin = null;
  }

  function openHistoryMenu(event) {
    const row = event.target.closest('.history-entry, .compact-history-row');
    if (!row) return;
    event.preventDefault();
    const entry = state.calculator.history.find(item => item.id === row.dataset.historyId);
    if (!entry || entry.pending) return;
    menuOrigin = row.querySelector('.compact-history-load') || row;
    const edit = callback => {
      if (compactHistoryOpen()) closeDrawer(false);
      callback(entry);
    };
    historyMenu.replaceChildren();
    for (const [label, action] of [
      ['Вставить результат', () => edit(insertHistoryResult)],
      ['Редактировать', () => edit(loadHistoryEntry)],
      ['Копировать результат', () => copyText(entry.result)],
      ['Копировать вычисление', () => copyText(copyExpression(entry.expression) + ' = ' + entry.result)],
      [entry.pinned ? 'Открепить' : 'Закрепить', () => toggleHistoryPin(entry)],
      ['Удалить', () => deleteHistoryEntry(entry)],
    ]) {
      const button = document.createElement('button');
      button.type = 'button';
      button.setAttribute('role', 'menuitem');
      button.textContent = label;
      button.onclick = () => {
        dismissHistoryMenu(true);
        void action();
      };
      historyMenu.appendChild(button);
    }
    historyMenu.style.left = '0px';
    historyMenu.classList.remove('hidden');
    const rect = row.getBoundingClientRect();
    historyMenu.style.left = Math.max(6, Math.min(event.clientX || rect.left, innerWidth - historyMenu.offsetWidth - 6)) + 'px';
    historyMenu.style.top = Math.max(6, Math.min(event.clientY || rect.top, innerHeight - historyMenu.offsetHeight - 6)) + 'px';
    historyMenu.firstElementChild.focus();
  }

  document.addEventListener('contextmenu', openHistoryMenu);
  document.addEventListener('pointerdown', event => {
    if (menuOrigin && !historyMenu.contains(event.target)) dismissHistoryMenu();
  }, true);
  window.addEventListener('blur', () => dismissHistoryMenu());
  document.addEventListener('keydown', event => {
    if (historyMenu.classList.contains('hidden')) return;
    if (event.key === 'Escape' || event.key === 'Tab') {
      event.preventDefault();
      event.stopImmediatePropagation();
      dismissHistoryMenu(true);
    } else if (event.key === 'ArrowUp' || event.key === 'ArrowDown') {
      event.preventDefault();
      event.stopImmediatePropagation();
      const buttons = [...historyMenu.children];
      const step = event.key === 'ArrowDown' ? 1 : -1;
      buttons[(buttons.indexOf(document.activeElement) + step + buttons.length) % buttons.length].focus();
    }
  }, true);
