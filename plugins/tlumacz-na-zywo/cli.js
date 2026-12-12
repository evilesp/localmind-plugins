'use strict';
// Wersja CLI: /live <język> — każda kolejna linijka jest tłumaczona, pusta kończy (mikrofon jest tylko w aplikacji).
module.exports.register = (api) => {
  const { t, c, ui } = api;
  api.command('live', {
    pl: 'Tłumacz na żywo: /live <język> — pisz linijkami', en: 'Live translator: /live <language> — type line by line', alias: 'tlumacz-na-zywo',
    args: () => ['en', 'pl', 'de', 'es', 'fr', 'it', 'uk'].map((v) => ({ value: v, info: '' })),
    run: async (app, arg) => {
      const to = arg || api.store.read({ to: 'en' }).to;
      api.store.write({ to });
      ui.note(t(`Tłumaczę na: ${to}. Pusta linijka kończy.`, `Translating into: ${to}. An empty line stops.`));
      await app.ensureBackend();
      for (;;) {
        const line = await app.editor.read({ footer: () => c.faint(`→ ${to} · ${t('Enter na pustym kończy', 'Enter on empty stops')}`) });
        if (line.type !== 'text' || !line.text.trim()) break;
        const out = await api.ai.complete(line.text, { system: `You are an interpreter. Translate into ${to}. Reply with the translation only.`, maxTokens: 600 });
        ui.print(`  ${c.accent('→')} ${c.bold(out)}`);
      }
    },
  });
};
