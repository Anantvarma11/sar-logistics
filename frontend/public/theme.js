// Runs before the page paints, so a saved dark theme never flashes light first.
(function () {
  var theme = null
  var tables = null
  try {
    theme = localStorage.getItem('theme')
    tables = localStorage.getItem('tables')
  } catch (e) {
    // Storage can be blocked. The defaults are used instead.
  }
  var dark = theme === 'dark' || (theme !== 'light' && matchMedia('(prefers-color-scheme: dark)').matches)
  document.documentElement.dataset.theme = dark ? 'dark' : 'light'
  document.documentElement.dataset.tables = tables === 'compact' ? 'compact' : 'comfortable'
})()
