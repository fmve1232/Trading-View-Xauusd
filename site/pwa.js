/* Install the site as an app (operator request 2026-11-29: "make sure that we can install our website as an app ... that
   was only shortcut"). Display only: it registers sw.js and offers the browser's own install. It reads no market data and
   changes no value on the page.

   - Android / desktop Chrome and Edge: the "Install app" button opens the browser's install prompt.
   - iPhone / iPad: there is no install prompt on iOS; the button shows the two taps (Share, then Add to Home Screen).
   - Opened from the installed app (standalone window): the button is hidden. */
(function () {
  "use strict";
  var deferred = null;

  function standalone() {
    return (window.matchMedia && window.matchMedia("(display-mode: standalone)").matches) || window.navigator.standalone === true;
  }

  function isIOS() {
    var ua = navigator.userAgent || "";
    return /iPhone|iPad|iPod/.test(ua) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
  }

  var HELP = {
    ios: "On iPhone or iPad: tap the Share button, then <b>Add to Home Screen</b>, then Add. It opens full screen, as an app.",
    other: "Open the browser menu (⋮) and choose <b>Install app</b> (Chrome, Edge) or <b>Add to Home screen</b>. "
      + "Already installed? Open it from your home screen or app list.",
  };

  function el(id) { return document.getElementById(id); }

  function setHelp(open) {
    var h = el("install-help"), b = el("install-app");
    if (!h || !b) return;
    h.innerHTML = isIOS() ? HELP.ios : HELP.other;
    h.hidden = !open;
    b.setAttribute("aria-expanded", open ? "true" : "false");
  }

  function sync() {
    var b = el("install-app");
    if (!b) return;
    b.hidden = standalone();
    if (b.hidden) setHelp(false);
  }

  if ("serviceWorker" in navigator) {
    window.addEventListener("load", function () {
      navigator.serviceWorker.register("sw.js", { scope: "./" }).catch(function () { /* the site works without it */ });
    });
  }

  window.addEventListener("beforeinstallprompt", function (e) {
    e.preventDefault();
    deferred = e;
    sync();
  });

  window.addEventListener("appinstalled", function () {
    deferred = null;
    setHelp(false);
  });

  document.addEventListener("DOMContentLoaded", function () {
    var b = el("install-app");
    if (!b) return;
    b.addEventListener("click", function () {
      if (deferred) {
        var p = deferred;
        deferred = null;
        p.prompt();
        if (p.userChoice) p.userChoice.then(sync, sync);
        return;
      }
      setHelp(el("install-help").hidden);
    });
    sync();
    if (window.matchMedia) {
      var mq = window.matchMedia("(display-mode: standalone)");
      if (mq.addEventListener) mq.addEventListener("change", sync);
    }
  });
})();
