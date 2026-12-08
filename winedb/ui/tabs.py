"""Tabs in the program window (owner, 2026-12-08), as in a browser: more than one screen can be open at the
same time.

- The page `/` is the tab bar. The first tab is the main menu (`/menu`); it cannot be closed.
- Each tab shows one screen in its own frame, so a screen keeps its place, filter and selection while another
  tab is shown. A move inside a screen (for example from an invoice to its lines) stays in its tab.
- open_tab() opens a screen in a new tab, or shows the tab that already has that screen.
- close_tab() (the Back and Cancel buttons) closes the tab and shows the tab that opened it.
- on_activated(): a screen with a list reads its data again when its tab is shown again, so it shows the
  changes made in other tabs.
- In a tab, a link in the heading bar opens its screen in a tab too ("Main menu" shows the menu tab).

Outside the tab bar (a browser on another page, and the tests) the same functions move to the page instead.
"""
import json
from collections.abc import Callable

from nicegui import ui

MENU = "/menu"
ACTIVATED = "wim_activated"

# In every page: the functions that ask the tab bar (window.top.wimShell) to do something. Each one returns
# false when the page is not in a tab; the server then moves to the page itself.
PAGE_SCRIPT = """<script>
(function () {
  const shell = () => { try { return window.top !== window.self ? window.top.wimShell || null : null; } catch (e) { return null; } };
  window.wimOpen = (url, title) => { const s = shell(); if (!s) return false; s.open(url, title, window); return true; };
  window.wimClose = () => { const s = shell(); if (!s) return false; s.close(window); return true; };
  window.wimRestart = () => { const s = shell(); if (!s) return false; window.top.location.href = '/'; return true; };
  // In a tab, a link in the heading bar opens its screen in a tab.
  document.addEventListener('click', (e) => {
    const s = shell();
    const a = s && e.target.closest ? e.target.closest('.q-header a[href]') : null;
    if (!a) return;
    e.preventDefault();
    e.stopPropagation();
    const url = new URL(a.href, location.href);
    s.open(url.pathname + url.search, a.innerText.trim(), window);
  }, true);
  // In a tab, after a move inside the tab, the title of the new screen becomes the title of the tab.
  setInterval(() => {
    const s = shell();
    const title = s ? document.querySelector('.q-header .text-xl') : null;
    if (title) s.retitle(window, title.innerText.trim());
  }, 700);
})();
</script>"""

SHELL_CSS = """
#wim-shell { position: fixed; inset: 0; display: flex; flex-direction: column; background: #fff; z-index: 3000; }
#wim-bar { display: flex; gap: 2px; padding: 4px 6px 0; background: #e8ecf1; border-bottom: 1px solid #c4ccd6;
           overflow-x: auto; flex: none; }
.wim-tab { display: flex; align-items: center; gap: 6px; max-width: 16rem; padding: 5px 8px 5px 12px; cursor: pointer;
           border: 1px solid transparent; border-bottom: none; border-radius: 6px 6px 0 0; font-size: 13px;
           white-space: nowrap; color: #333; user-select: none; }
.wim-tab span { overflow: hidden; text-overflow: ellipsis; }
.wim-tab:hover { background: #f4f6f9; }
.wim-tab.wim-active { background: #fff; border-color: #c4ccd6; margin-bottom: -1px; font-weight: 600; }
.wim-close { border: none; background: none; cursor: pointer; font-size: 15px; line-height: 1; padding: 0 3px;
             border-radius: 3px; color: #666; }
.wim-close:hover { background: #d5dbe3; color: #000; }
#wim-frames { flex: 1; position: relative; }
.wim-frame { position: absolute; inset: 0; width: 100%; height: 100%; border: none; background: #fff; }
"""

# The tab bar. A tab: {url, title, closable, frame, seen (the address the title belongs to), opener (a tab)}.
SHELL_SCRIPT = """<div id="wim-shell"><div id="wim-bar"></div><div id="wim-frames"></div></div>
<script>
window.wimShell = (function () {
  const bar = document.getElementById('wim-bar');
  const frames = document.getElementById('wim-frames');
  const tabs = [];
  let active = null;
  const where = (t) => {               // the address the tab shows now
    try { const l = t.frame.contentWindow.location; return l.href === 'about:blank' ? t.url : l.pathname + l.search; }
    catch (e) { return t.url; }
  };
  const byWindow = (win) => tabs.find((t) => t.frame.contentWindow === win);
  function render() {
    bar.replaceChildren();
    for (const t of tabs) {
      const el = document.createElement('div');
      el.className = 'wim-tab' + (t === active ? ' wim-active' : '');
      el.title = t.title;
      const label = document.createElement('span');
      label.textContent = t.title;
      el.appendChild(label);
      if (t.closable) {
        const x = document.createElement('button');
        x.className = 'wim-close';
        x.textContent = '\\u00d7';
        x.title = 'Close this tab';
        x.onclick = (e) => { e.stopPropagation(); close(t); };
        el.appendChild(x);
      }
      el.onclick = () => activate(t);
      el.onauxclick = (e) => { if (e.button === 1 && t.closable) close(t); };   // middle click closes
      bar.appendChild(el);
    }
  }
  function activate(t) {
    const changed = active !== t;
    active = t;
    for (const o of tabs) o.frame.style.display = o === t ? 'block' : 'none';
    render();
    if (changed) {                      // the screen reads its data again (tabs.on_activated)
      try { t.frame.contentWindow.emitEvent('""" + ACTIVATED + """'); } catch (e) { /* not loaded yet */ }
    }
  }
  function add(url, title, closable, opener) {
    const frame = document.createElement('iframe');
    frame.className = 'wim-frame';
    frame.src = url;
    frames.appendChild(frame);
    const t = {url, title, closable, frame, seen: url, opener};
    tabs.push(t);
    activate(t);
  }
  function open(url, title, fromWindow) {
    if (url === '""" + MENU + """' || url === '/') { activate(tabs[0]); return; }
    const found = tabs.find((t) => where(t) === url);
    if (found) { activate(found); return; }
    add(url, title || url, true, byWindow(fromWindow) || active);
  }
  function close(t) {
    if (t && !t.frame) t = byWindow(t);          // close(window) from a page
    if (!t || !t.closable) return;
    tabs.splice(tabs.indexOf(t), 1);
    t.frame.remove();
    if (active === t) {
      const back = tabs.includes(t.opener) ? t.opener : tabs[0];
      active = null;
      activate(back);
    } else {
      render();
    }
  }
  function retitle(win, title) {
    const t = byWindow(win);
    const now = t ? where(t) : null;
    if (!t || now === t.seen) return;
    t.seen = now;
    if (title && t.closable && title !== t.title) { t.title = title; render(); }
  }
  add('""" + MENU + """', 'Main menu', false, null);
  return {open, close, retitle};
})();
</script>"""

ui.add_head_html(PAGE_SCRIPT, shared=True)


async def _ask_tab_bar(code: str) -> bool:
    """Run `code` in the page; True when the tab bar did the work, False when the page is not in a tab."""
    try:
        return bool(await ui.run_javascript(code, timeout=3))
    except TimeoutError:
        return False


async def open_tab(url: str, title: str) -> None:
    """Open the screen `url` in a new tab with `title`, or show the tab that already shows it."""
    if not await _ask_tab_bar(f"wimOpen({json.dumps(url)}, {json.dumps(title)})"):
        ui.navigate.to(url)


async def close_tab() -> None:
    """Close the tab of this screen and show the tab that opened it (Back, Cancel). Outside a tab: the menu."""
    if not await _ask_tab_bar("wimClose()"):
        ui.navigate.to(MENU)


async def restart() -> None:
    """Close all tabs and start again with the menu (after a restore every screen must read the new data)."""
    if not await _ask_tab_bar("wimRestart()"):
        ui.navigate.to(MENU)


def on_activated(handler: Callable[[], None]) -> None:
    """Run `handler()` each time the tab of this screen is shown again."""
    ui.on(ACTIVATED, lambda _: handler())


@ui.page("/")
def tabs_page():
    ui.add_css(SHELL_CSS)
    ui.add_body_html(SHELL_SCRIPT)
