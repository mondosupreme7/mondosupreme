/* Firebase App Check with reCAPTCHA Enterprise.
   The site key is public. It is not a secret.
   While the key is still the placeholder, App Check stays off so a merge
   before the key arrives does not throw on the live site. */
(function () {
  'use strict';
  const APPCHECK_SITE_KEY = '6LeHGFAuAAAAAMtCB-92yfZoanVGIKCr0LIeV3Dd';
  const PLACEHOLDER = 'REPLACE_WITH_RECAPTCHA_ENTERPRISE_SITE_KEY';
  var skippedLogged = false;
  var activated = false;

  function keyReady() {
    return !!(APPCHECK_SITE_KEY && APPCHECK_SITE_KEY !== PLACEHOLDER);
  }

  function activate() {
    if (!keyReady()) {
      if (!skippedLogged) {
        skippedLogged = true;
        console.info('Firebase App Check skipped until the reCAPTCHA Enterprise site key is set.');
      }
      return;
    }
    if (activated) return;
    if (!window.firebase || !firebase.appCheck || !firebase.appCheck.ReCaptchaEnterpriseProvider) return;
    activated = true;
    try {
      firebase.appCheck().activate(
        new firebase.appCheck.ReCaptchaEnterpriseProvider(APPCHECK_SITE_KEY),
        true
      );
    } catch (e) {
      activated = false;
    }
  }

  function wrapInit() {
    if (!window.firebase || typeof firebase.initializeApp !== 'function') return;
    if (firebase.initializeApp._mondoAppCheck) return;
    var original = firebase.initializeApp;
    function wrapped(options, name) {
      var app = original.call(this, options, name);
      activate();
      return app;
    }
    wrapped._mondoAppCheck = true;
    firebase.initializeApp = wrapped;
  }

  wrapInit();
  if (window.firebase && firebase.apps && firebase.apps.length) activate();
})();
