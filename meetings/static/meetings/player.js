(function () {
  var I = {
    play: '<svg viewBox="0 0 24 24"><path d="M8 5.6v12.8a1 1 0 0 0 1.5.86l10.4-6.4a1 1 0 0 0 0-1.72L9.5 4.74A1 1 0 0 0 8 5.6z"/></svg>',
    pause: '<svg viewBox="0 0 24 24"><rect x="6" y="5" width="4.2" height="14" rx="1.3"/><rect x="13.8" y="5" width="4.2" height="14" rx="1.3"/></svg>',
    back: '<svg viewBox="0 0 24 24"><path d="M12 5V2L7.2 6 12 10V7a6 6 0 1 1-6 6H4a8 8 0 1 0 8-8z"/><text x="12" y="16.6" font-size="7.2" font-weight="700" text-anchor="middle">10</text></svg>',
    fwd: '<svg viewBox="0 0 24 24"><path d="M12 5V2l4.8 4L12 10V7a6 6 0 1 0 6 6h2a8 8 0 1 1-8-8z"/><text x="12" y="16.6" font-size="7.2" font-weight="700" text-anchor="middle">10</text></svg>',
    vol: '<svg viewBox="0 0 24 24"><path d="M4 9.5v5h3.5l4.5 3.8V5.7L7.5 9.5H4zm11.5-1.2a5 5 0 0 1 0 7.4l-1.2-1.3a3.2 3.2 0 0 0 0-4.8l1.2-1.3zm2.3-2.3a8.3 8.3 0 0 1 0 12l-1.2-1.3a6.6 6.6 0 0 0 0-9.4L17.8 6z"/></svg>',
    mute: '<svg viewBox="0 0 24 24"><path d="M4 9.5v5h3.5l4.5 3.8V5.7L7.5 9.5H4zm11.3.6 1.4-1.4 2.3 2.3 2.3-2.3 1.4 1.4-2.3 2.3 2.3 2.3-1.4 1.4-2.3-2.3-2.3 2.3-1.4-1.4 2.3-2.3-2.3-2.3z"/></svg>',
    pip: '<svg viewBox="0 0 24 24"><path d="M4 5h16a1.5 1.5 0 0 1 1.5 1.5v11A1.5 1.5 0 0 1 20 19H4a1.5 1.5 0 0 1-1.5-1.5v-11A1.5 1.5 0 0 1 4 5zm1 1.8v9.4h14V6.8H5zM12.5 11H18v4h-5.5v-4z"/></svg>',
    full: '<svg viewBox="0 0 24 24"><path d="M4 4h6v2H6v4H4V4zm10 0h6v6h-2V6h-4V4zM4 14h2v4h4v2H4v-6zm14 0h2v6h-6v-2h4v-4z"/></svg>',
    exit: '<svg viewBox="0 0 24 24"><path d="M8 4h2v6H4V8h4V4zm6 0h2v4h4v2h-6V4zM4 14h6v6H8v-4H4v-2zm10 0h6v2h-4v4h-2v-6z"/></svg>'
  };
  var SPEEDS = [1, 1.25, 1.5, 2, 0.75];

  function fmt(t) {
    t = Math.max(0, t | 0);
    var h = (t / 3600) | 0, m = ((t % 3600) / 60) | 0, s = t % 60;
    return (h ? h + ':' + String(m).padStart(2, '0') : m) + ':' + String(s).padStart(2, '0');
  }

  function init(root) {
    var v = root.querySelector('video');
    v.controls = false;
    v.setAttribute('playsinline', '');
    root.tabIndex = 0;

    var ui = document.createElement('div');
    ui.className = 'vp-ui';
    ui.innerHTML =
      '<div class="vp-seekrow"><div class="vp-tip">0:00</div>' +
      '<input class="vp-seek" type="range" min="0" max="1000" step="1" value="0" aria-label="Перемотка"></div>' +
      '<div class="vp-row">' +
      '<button class="vp-btn" data-a="play" aria-label="Воспроизвести"></button>' +
      '<button class="vp-btn" data-a="back" aria-label="Назад на 10 секунд"></button>' +
      '<button class="vp-btn" data-a="fwd" aria-label="Вперёд на 10 секунд"></button>' +
      '<span class="vp-time">0:00 / 0:00</span>' +
      '<button class="vp-btn" data-a="mute" aria-label="Звук"></button>' +
      '<div class="vp-volwrap"><input class="vp-vol" type="range" min="0" max="1" step="0.05" value="1" aria-label="Громкость"></div>' +
      '<span class="vp-sp"></span>' +
      '<button class="vp-btn vp-speed" data-a="speed" aria-label="Скорость">1×</button>' +
      '<button class="vp-btn" data-a="pip" aria-label="Картинка в картинке"></button>' +
      '<button class="vp-btn" data-a="full" aria-label="Во весь экран"></button>' +
      '</div>';
    var big = document.createElement('button');
    big.className = 'vp-big'; big.setAttribute('aria-label', 'Воспроизвести'); big.innerHTML = I.play;
    var load = document.createElement('div'); load.className = 'vp-load';
    root.append(big, load, ui);

    var $ = function (s) { return ui.querySelector(s); };
    var seek = $('.vp-seek'), time = $('.vp-time'), tip = $('.vp-tip'), vol = $('.vp-vol');
    var bPlay = $('[data-a=play]'), bMute = $('[data-a=mute]'), bFull = $('[data-a=full]'), bSpeed = $('[data-a=speed]'), bPip = $('[data-a=pip]');
    $('[data-a=back]').innerHTML = I.back; $('[data-a=fwd]').innerHTML = I.fwd; bPip.innerHTML = I.pip;
    bPlay.innerHTML = I.play; bMute.innerHTML = I.vol; bFull.innerHTML = I.full;
    if (!document.pictureInPictureEnabled || !v.requestPictureInPicture) bPip.style.display = 'none';

    var dur = function () { return isFinite(v.duration) ? v.duration : 0; };
    function paint() {
      var d = dur();
      var p = d ? v.currentTime / d * 100 : 0;
      var b = 0;
      if (d && v.buffered.length) b = v.buffered.end(v.buffered.length - 1) / d * 100;
      seek.style.setProperty('--p', p + '%');
      seek.style.setProperty('--b', b + '%');
      if (document.activeElement !== seek) seek.value = d ? v.currentTime / d * 1000 : 0;
      time.textContent = fmt(v.currentTime) + ' / ' + fmt(d);
    }
    function toggle() { v.paused ? v.play() : v.pause(); }
    function skip(s) { v.currentTime = Math.min(Math.max(0, v.currentTime + s), dur() || 1e9); }
    function fullscreen() {
      var fs = document.fullscreenElement || document.webkitFullscreenElement;
      if (fs) (document.exitFullscreen || document.webkitExitFullscreen).call(document);
      else (root.requestFullscreen || root.webkitRequestFullscreen).call(root);
    }

    big.addEventListener('click', toggle);
    v.addEventListener('click', toggle);
    v.addEventListener('dblclick', fullscreen);
    v.addEventListener('play', function () { root.classList.add('playing'); bPlay.innerHTML = I.pause; bPlay.setAttribute('aria-label', 'Пауза'); });
    v.addEventListener('pause', function () { root.classList.remove('playing'); bPlay.innerHTML = I.play; bPlay.setAttribute('aria-label', 'Воспроизвести'); });
    v.addEventListener('ended', function () { root.classList.remove('playing'); bPlay.innerHTML = I.play; });
    ['timeupdate', 'progress', 'loadedmetadata', 'durationchange', 'seeked'].forEach(function (e) { v.addEventListener(e, paint); });
    v.addEventListener('waiting', function () { root.classList.add('wait'); });
    ['playing', 'canplay', 'seeked'].forEach(function (e) { v.addEventListener(e, function () { root.classList.remove('wait'); }); });

    seek.addEventListener('input', function () {
      var d = dur(); if (!d) return;
      v.currentTime = seek.value / 1000 * d;
      seek.style.setProperty('--p', seek.value / 10 + '%');
    });
    seek.addEventListener('mousemove', function (e) {
      var r = seek.getBoundingClientRect(), x = Math.min(Math.max(e.clientX - r.left, 0), r.width);
      tip.style.left = x + 'px'; tip.textContent = fmt(x / r.width * dur());
    });

    function setVol() {
      v.volume = +vol.value; v.muted = v.volume === 0;
      bMute.innerHTML = v.muted ? I.mute : I.vol;
      vol.style.setProperty('--v', (v.muted ? 0 : v.volume * 100) + '%');
    }
    vol.addEventListener('input', setVol);
    bMute.addEventListener('click', function () {
      v.muted = !v.muted;
      bMute.innerHTML = v.muted ? I.mute : I.vol;
      vol.style.setProperty('--v', (v.muted ? 0 : v.volume * 100) + '%');
    });

    ui.addEventListener('click', function (e) {
      var b = e.target.closest('[data-a]'); if (!b) return;
      var a = b.dataset.a;
      if (a === 'play') toggle();
      else if (a === 'back') skip(-10);
      else if (a === 'fwd') skip(10);
      else if (a === 'full') fullscreen();
      else if (a === 'pip') { document.pictureInPictureElement ? document.exitPictureInPicture() : v.requestPictureInPicture(); }
      else if (a === 'speed') {
        var i = (SPEEDS.indexOf(v.playbackRate) + 1) % SPEEDS.length;
        v.playbackRate = SPEEDS[i]; bSpeed.textContent = SPEEDS[i] + '×';
      }
    });
    document.addEventListener('fullscreenchange', function () {
      var on = document.fullscreenElement === root; bFull.innerHTML = on ? I.exit : I.full;
    });

    var idle;
    function wake() { root.classList.remove('idle'); clearTimeout(idle); idle = setTimeout(function () { root.classList.add('idle'); }, 2600); }
    ['mousemove', 'touchstart', 'keydown'].forEach(function (e) { root.addEventListener(e, wake, { passive: true }); });
    wake();

    root.addEventListener('keydown', function (e) {
      if (e.target === seek || e.target === vol) { if (e.key.indexOf('Arrow') === 0) return; }
      var k = e.key.toLowerCase(), used = true;
      if (k === ' ' || k === 'k') toggle();
      else if (k === 'arrowleft') skip(-5);
      else if (k === 'arrowright') skip(5);
      else if (k === 'j') skip(-10);
      else if (k === 'l') skip(10);
      else if (k === 'f') fullscreen();
      else if (k === 'm') bMute.click();
      else used = false;
      if (used) e.preventDefault();
    });
    paint(); setVol();
  }
  document.querySelectorAll('.vp').forEach(init);
})();
