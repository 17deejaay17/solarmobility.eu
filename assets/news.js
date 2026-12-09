/* Home news slider: no autoplay, no storage, no network. Without this file all tiles show one below the other. */
(function () {
  var root = document.getElementById('news');
  if (!root || root.getAttribute('data-mode') !== 'slider') return;
  var tiles = Array.prototype.slice.call(root.querySelectorAll('.news-tile'));
  var track = root.querySelector('.news-track');
  var pos = root.querySelector('.news-pos');
  if (tiles.length < 2) return;
  var cur = 0;
  function show(i) {
    cur = (i + tiles.length) % tiles.length;
    tiles.forEach(function (t, k) { t.classList.toggle('cur', k === cur); });
    pos.textContent = (cur + 1) + ' / ' + tiles.length;
  }
  function fit() {
    root.classList.add('measure');
    track.style.minHeight = '';
    var h = 0;
    tiles.forEach(function (t) { h = Math.max(h, t.offsetHeight); });
    track.style.minHeight = h + 'px';
    root.classList.remove('measure');
  }
  root.querySelector('.news-prev').addEventListener('click', function () { show(cur - 1); });
  root.querySelector('.news-next').addEventListener('click', function () { show(cur + 1); });
  root.addEventListener('keydown', function (ev) {
    if (ev.key === 'ArrowLeft') { show(cur - 1); ev.preventDefault(); }
    else if (ev.key === 'ArrowRight') { show(cur + 1); ev.preventDefault(); }
  });
  fit();
  window.addEventListener('resize', fit);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(fit);
})();
