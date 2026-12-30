// The door between the main menu and The Hollow (hollow.html, the 3D adventure).
// It opens as a full-screen page inside this one, so every mode shares one menu
// and one link, and coming back is instant.
(() => {
  'use strict';
  const btn = document.getElementById('hollow-button');
  let frame = null;
  const close = () => { if (!frame) return; frame.remove(); frame = null; document.body.classList.remove('in-hollow'); btn.focus({ preventScroll: true }); };
  const open = () => {
    if (frame) return;
    frame = document.createElement('iframe');
    frame.id = 'hollow-frame'; frame.title = 'The Hollow'; frame.allow = 'fullscreen; autoplay; gamepad'; frame.src = 'hollow.html';
    document.body.append(frame); document.body.classList.add('in-hollow');
    frame.addEventListener('load', () => frame?.contentWindow?.focus());
  };
  btn.addEventListener('click', () => (window.EchoShell ? window.EchoShell.go(open) : open()));
  addEventListener('message', (e) => { if (frame && e.source === frame.contentWindow && e.data === 'hollow-leave') close(); });
})();
