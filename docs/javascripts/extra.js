// Plausible analytics
;(function () {
  if (document.querySelector('script[data-domain="keycloak.build"]')) {
    return
  }
  var script = document.createElement('script')
  script.defer = true
  script.dataset.domain = 'keycloak.build'
  script.src = 'https://plausible.io/js/script.js'
  document.head.appendChild(script)
})()
