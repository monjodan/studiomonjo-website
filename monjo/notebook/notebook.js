/* The languages of a notebook's page. The page has already chosen one before it was drawn (see the head);
   this lets the reader change it, remembers the choice for the next notebook, and fetches the Chinese
   typeface only when Chinese is read. */
(function () {
  var root = document.documentElement;
  var titles = /*TITLES*/, buys = /*BUYS*/, late = /*LATE_FONTS*/;
  var links = [].slice.call(document.querySelectorAll('.langs a'));
  var go = document.querySelector('.after .go');
  var line = document.querySelector('.top .line');

  function show(lang, moved) {
    if (!titles[lang]) return;
    root.setAttribute('data-l', lang);
    root.lang = lang;
    document.title = titles[lang];
    links.forEach(function (a) {
      var on = a.getAttribute('data-l') === lang, row = a.parentNode;
      a.setAttribute('aria-current', on ? 'true' : 'false');
      // on a narrow phone the row of languages scrolls sideways: keep the chosen one in sight
      if (on && row.scrollWidth > row.clientWidth) row.scrollLeft = a.offsetLeft - (row.clientWidth - a.offsetWidth) / 2;
    });
    if (go && buys[lang]) { go.firstElementChild.textContent = buys[lang]; go.lang = lang; }
    if (line) line.href = line.href.replace(/\/(en|ko)\//, '/' + (lang === 'ko' ? 'ko' : 'en') + '/');
    if (late[lang] && !document.querySelector('link[data-late="' + lang + '"]')) {
      var font = document.createElement('link');
      font.rel = 'stylesheet'; font.href = late[lang]; font.setAttribute('data-late', lang);
      document.head.appendChild(font);
    }
    if (moved) {
      try { localStorage.setItem('monjo-reading', lang); } catch (e) {}
      try { history.replaceState(null, '', '?l=' + lang); } catch (e) {}
      // a reader deep in one letter starts the other at its first line
      var words = document.getElementById(lang), bar = document.querySelector('.langs');
      if (words) {
        words.classList.add('arriving');
        words.addEventListener('animationend', function () { words.classList.remove('arriving'); }, { once: true });
      }
      if (words && bar && bar.getBoundingClientRect().top <= 1 && words.getBoundingClientRect().top < 0) {
        window.scrollTo(0, window.pageYOffset + words.getBoundingClientRect().top - bar.offsetHeight);
      }
    }
  }

  links.forEach(function (a) {
    a.addEventListener('click', function (event) { event.preventDefault(); show(a.getAttribute('data-l'), true); });
  });
  window.addEventListener('hashchange', function () { show(decodeURIComponent(location.hash.slice(1)), false); });
  show(root.getAttribute('data-l'), false);
})();
