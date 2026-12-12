'use strict';
// Wersja CLI (macOS): /cal [dni] · todo · remind "tytuł" [RRRR-MM-DD GG:MM] · event "tytuł" RRRR-MM-DD GG:MM
module.exports.register = (api) => {
  const { ui } = api;
  const parse = (s) => { const m = s.match(/^(.*?)\s*(\d{4}-\d{2}-\d{2}(?: \d{1,2}:\d{2})?)?$/); return { title: m[1].replace(/^["„]|["”]$/g, '').trim(), when: m[2] }; };
  api.command('cal', {
    pl: 'Kalendarz: [dni] · todo · remind <tytuł> [data] · event <tytuł> <data godz>', en: 'Calendar: [days] · todo · remind <title> [date] · event <title> <date time>', alias: 'kalendarz',
    args: () => ['7', '30', 'todo', 'remind ', 'event '].map((v) => ({ value: v, info: '' })),
    run: async (app, arg) => {
      const [action = '', ...rest] = arg.split(/\s+/);
      const text = rest.join(' ');
      if (action === 'todo') return ui.print(await api.engine.call('list_reminders', {}));
      if (action === 'remind') { const { title, when } = parse(text); if (!title) return ui.note('/cal remind Mleko 2026-01-05 18:00'); return ui.ok(await api.engine.call('add_reminder', { title, when })); }
      if (action === 'event') { const { title, when } = parse(text); if (!title || !when) return ui.note('/cal event Dentysta 2026-01-05 10:00'); return ui.ok(await api.engine.call('add_event', { title, start: when })); }
      ui.print(await api.engine.call('list_events', { days: Number(action) || 7 }));
    },
  });
};
