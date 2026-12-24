(function () {
  'use strict';

  function queryFlag(name) {
    try {
      return new URLSearchParams(window.location.search).get(name) === '1';
    } catch (err) {
      return false;
    }
  }

  function webglAvailable() {
    if (queryFlag('nowebgl')) return false;
    try {
      var canvas = document.createElement('canvas');
      var gl = canvas.getContext('webgl2') || canvas.getContext('webgl') || canvas.getContext('experimental-webgl');
      return !!gl;
    } catch (err) {
      return false;
    }
  }

  window.MONDO_FPS_3D = { active: false, fallback: false, pending: true };

  if (!webglAvailable()) {
    window.MONDO_FPS_3D = { active: false, fallback: true, pending: false };
    return;
  }

  import('/fps/fps-3d.js?v=31').then(function (mod) {
    if (mod && typeof mod.start === 'function') mod.start();
    if (!window.MONDO_FPS_3D || !window.MONDO_FPS_3D.active) {
      window.MONDO_FPS_3D = { active: false, fallback: true, pending: false };
    } else {
      window.MONDO_FPS_3D.pending = false;
    }
  }).catch(function () {
    window.MONDO_FPS_3D = { active: false, fallback: true, pending: false };
  });
})();
