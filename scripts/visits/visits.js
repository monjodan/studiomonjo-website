/* Studio Monjo counts its visits itself. This sends one short note per page to the studio's own sheet: which page,
   the site you came from, your browser's language and time zone, phone or computer. No cookie, nothing kept on your
   device, no name and no address. */
(function () {
  'use strict';
  var TO = '/*ENDPOINT*/', HOME = 'studiomonjo.com';
  try {
    var doc = document, here = location, nav = navigator, me = doc.currentScript;
    if (here.hostname !== HOME || nav.webdriver) return;
    if (/bot|crawl|spider|headless|lighthouse|pagespeed|preview/i.test(nav.userAgent || '')) return;
    // The studio's own devices stay out of the count: open any page once with ?count=off (?count=on to be counted again).
    var asked = /[?&]count=(on|off)(?:&|$)/.exec(here.search), mine = null;
    try {
      if (asked) { if (asked[1] === 'off') localStorage.setItem('sm-count', 'off'); else localStorage.removeItem('sm-count'); }
      mine = localStorage.getItem('sm-count');
    } catch (e) {}
    if (mine === 'off') return;

    var door = !!me && me.hasAttribute('data-door');              // a page that only forwards
    var page = (me && me.getAttribute('data-page')) || here.pathname.replace(/index\.html$/, '');
    var wide = Math.min(screen.width || 0, screen.height || 0) || 9999;
    var touch = (nav.maxTouchPoints || 0) > 0;
    var device = wide < 600 ? 'phone' : (touch && wide < 1100 ? 'tablet' : 'desktop');
    var send = function (note) {
      note.p = page; note.d = device;
      var body = JSON.stringify(note);
      try {
        if (window.fetch) { fetch(TO, {method: 'POST', body: body, mode: 'no-cors', credentials: 'omit', keepalive: true}); return; }
      } catch (e) {}
      try { nav.sendBeacon(TO, body); } catch (e) {}
    };

    // The page itself. A reload or a step back is not a page seen again.
    var how = performance.getEntriesByType && performance.getEntriesByType('navigation')[0];
    if (!how || how.type === 'navigate') {
      var from = '';
      try { from = doc.referrer ? new URL(doc.referrer).hostname.toLowerCase() : ''; } catch (e) {}
      var inside = from === HOME || from === 'www.' + HOME;
      var note = {t: door ? 'door' : 'view'};
      if (page === '/404') note.to = (here.pathname.match(/^\/[A-Za-z0-9\/_.~%-]{0,80}/) || [''])[0];
      if (!inside) {                                              // arriving from elsewhere: a visit begins
        note.e = '1';
        if (/^[a-z0-9](?:[a-z0-9.-]{0,62}[a-z0-9])?$/.test(from)) note.r = from;
        var named = /[?&]utm_source=([A-Za-z0-9][A-Za-z0-9_.-]{0,31})(?:&|$)/.exec(here.search);
        if (named) note.s = named[1].toLowerCase();
        var ua = nav.userAgent || '';
        var app = /Instagram/.test(ua) ? 'instagram' : /KAKAOTALK/i.test(ua) ? 'kakaotalk' : /NAVER\(inapp|NAVER\//.test(ua) ? 'naver'
          : /FBAN|FBAV|FB_IAB/.test(ua) ? 'facebook' : /\bLine\//.test(ua) ? 'line' : /LinkedInApp/.test(ua) ? 'linkedin'
          : /Barcelona/.test(ua) ? 'threads' : '';
        if (app) note.a = app;
        if (/^[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8}){0,2}$/.test(nav.language || '')) note.l = nav.language;
        try {
          var zone = Intl.DateTimeFormat().resolvedOptions().timeZone || '';
          if (/^(?:UTC|[A-Za-z_]{1,20}(?:\/[A-Za-z0-9_+-]{1,30}){1,2})$/.test(zone)) note.z = zone;
        } catch (e) {}
      }
      send(note);
    }
    if (door) return;

    // A link followed out of the site (the Naver shop, Instagram), or a date added to a calendar.
    doc.addEventListener('click', function (ev) {
      try {
        var a = ev.target && ev.target.closest ? ev.target.closest('a[href]') : null;
        if (!a || !/^https?:$/.test(a.protocol)) return;
        var path = (a.pathname.match(/^\/[A-Za-z0-9\/_.~%-]{0,80}/) || [''])[0];
        if (a.hostname === here.hostname) {
          if (/^\/calendar\/[a-z0-9-]{1,80}\.ics$/.test(a.pathname)) send({t: 'cal', to: a.pathname});
        } else if (/^[a-z0-9][a-z0-9.-]{0,62}$/.test(a.hostname)) {
          send({t: 'out', to: a.hostname + path});
        }
      } catch (e) {}
    }, true);

    // The company enquiry, once the page shows that it was sent.
    var watch = function () {
      var done = doc.querySelector('[data-done],[data-company-form-done]');
      if (!done || !window.MutationObserver) return;
      var told = false;
      new MutationObserver(function () {
        if (!told && !done.hidden) { told = true; send({t: 'form'}); }
      }).observe(done, {attributes: true, attributeFilter: ['hidden']});
    };
    if (doc.readyState === 'loading') doc.addEventListener('DOMContentLoaded', watch); else watch();
  } catch (e) {}
})();
