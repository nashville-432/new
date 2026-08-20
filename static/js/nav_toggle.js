// nav_toggle.js — Nav collapse + dark mode toggle

// ── Nav collapse ───────────────────────────────────
const nav = document.getElementById('top-nav');
const btn = document.getElementById('nav-toggle-btn');

btn.addEventListener('click', () => {
  nav.classList.toggle('nav-hidden');
  btn.classList.toggle('nav-is-hidden');
  btn.title = nav.classList.contains('nav-hidden') ? 'Show navigation' : 'Hide navigation';
});

// ── Dark mode ──────────────────────────────────────
const html        = document.documentElement;
const darkBtn     = document.getElementById('dark-mode-btn');
const darkIcon    = document.getElementById('dark-mode-icon');
const DARK_KEY    = 'cairn-theme';

function applyTheme(isDark) {
  html.setAttribute('data-theme', isDark ? 'dark' : 'light');
  if (darkIcon) {
    darkIcon.className = isDark ? 'bi bi-sun-fill' : 'bi bi-moon-fill';
  }
  if (darkBtn) {
    darkBtn.title = isDark ? 'Switch to light mode' : 'Switch to dark mode';
  }
}

// Load saved preference (default: light)
const saved = localStorage.getItem(DARK_KEY);
applyTheme(saved === 'dark');

if (darkBtn) {
  darkBtn.addEventListener('click', () => {
    const isDark = html.getAttribute('data-theme') !== 'dark';
    applyTheme(isDark);
    localStorage.setItem(DARK_KEY, isDark ? 'dark' : 'light');
  });
}
