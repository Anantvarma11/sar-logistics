// Runs before the page paints, so a saved dark theme never flashes light first.
(function () {
  var saved = null
  try {
    saved = localStorage.getItem('theme')
  } catch (e) {
    // Storage can be blocked. The system setting is used instead.
  }
  var dark = saved ? saved === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches
  document.documentElement.dataset.theme = dark ? 'dark' : 'light'
})()
