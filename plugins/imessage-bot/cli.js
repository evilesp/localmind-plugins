'use strict';
// Wersja CLI bota: /imessage start · stop · status · settings. Silnik to ten sam engine.py co w aplikacji.
module.exports.register = (api) => {
  const { t, c, ui } = api;
  let on = false;
  const show = (a) => ui.async(`  ${a.incoming ? c.accent('←') : c.ok('→')} ${c.faint('imessage')} ${a.who}: ${c.dim(String(a.text).replace(/\s+/g, ' ').slice(0, 100))}`);
  let wired = false;
  const wire = () => {
    if (wired) return;
    wired = true;
    api.engine.on('activity', show);
    api.engine.on('status', (s) => ui.async(`  ${c.faint('imessage:')} ${c.dim(s.status)}`));
  };
  const stop = () => { const was = on; on = false; api.engine.stop(); return was; };
  api.onStop(stop);
  api.command('imessage', {
    pl: 'iMessage: start · stop · status · settings', en: 'iMessage: start · stop · status · settings',
    args: () => ['start', 'stop', 'status', 'settings'].map((v) => ({ value: v, info: '' })),
    run: async (app, arg) => {
      if (arg === 'stop') return stop() ? ui.ok(t('Bot wyłączony', 'Bot stopped')) : ui.note(t('Bot nie działa.', 'The bot is not running.'));
      if (arg.startsWith('settings')) return app.command(`/plugin settings ${api.id} ${arg.slice(9)}`);
      if (arg === 'status' || (!arg && on)) {
        if (!on) return ui.note(t('Bot nie działa — /imessage start', 'The bot is off — /imessage start'));
        const s = await api.engine.call('status', {});
        ui.note(s.status);
        for (const a of (s.activity || []).slice(-10)) show(a);
        return;
      }
      if (api.settings.get('everyone') !== 'true' && !api.settings.get('allowed')) ui.note(t('Dodaj numery: /plugin settings imessage-bot allowed', 'Add numbers: /plugin settings imessage-bot allowed'));
      ui.note(t('Terminal potrzebuje „Pełnego dostępu do dysku” (Ustawienia → Prywatność).', 'Your terminal needs “Full Disk Access” (Settings → Privacy).'));
      await app.ensureBackend();
      stop();
      wire();
      on = true;
      api.engine.start();
      ui.ok(t('Bot włączony — działa, dopóki LocalMind jest uruchomiony.', 'Bot started — it runs while LocalMind is open.'));
    },
  });
};
