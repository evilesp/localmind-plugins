'use strict';
// Wersja CLI notatnika: /note [dopisz tekst] · show · edit · clear · summarize · improve · tasks
module.exports.register = (api) => {
  const { t, c, ui } = api;
  const read = () => api.store.read({ note: '' }).note;
  const write = (note) => api.store.write({ note });
  const AI = {
    summarize: 'Summarise these notes in a few bullet points, in their language.',
    improve: 'Improve the style and fix mistakes. Keep the meaning and language. Reply with the text only.',
    tasks: 'Extract the tasks from these notes as a checklist, in their language.',
  };
  api.command('note', {
    pl: 'Notatnik: dopisz tekst · show · edit · summarize · improve · tasks · clear', en: 'Notes: add text · show · edit · summarize · improve · tasks · clear', alias: 'notatka',
    args: () => ['show', 'edit', 'summarize', 'improve', 'tasks', 'clear'].map((v) => ({ value: v, info: '' })),
    run: async (app, arg) => {
      const note = read();
      if (!arg || arg === 'show') return ui.print(note ? note.split('\n').map((l) => `  ${l}`).join('\n') : c.dim(t('  Pusto — /note <tekst>', '  Empty — /note <text>')));
      if (arg === 'clear') { write(''); return ui.ok(t('Wyczyszczono', 'Cleared')); }
      if (arg === 'edit') {
        const next = await app.editor.read({ initial: note, footer: () => c.faint(t('Enter — zapisz · Alt+Enter — nowy wiersz', 'Enter to save · Alt+Enter new line')) });
        if (next.type === 'text') { write(next.text); ui.ok(t('Zapisano', 'Saved')); }
        return;
      }
      if (AI[arg]) {
        if (!note) return ui.note(t('Notatnik jest pusty.', 'The note is empty.'));
        const out = await api.ai.complete(note, { system: AI[arg], maxTokens: 1500 });
        ui.print(require_render(out));
        if (arg === 'improve' && (await ui.choose(t('Zastąpić notatkę?', 'Replace the note?'), [t('Tak', 'Yes'), t('Nie', 'No')])) === 0) write(out);
        return;
      }
      write(note ? `${note}\n${arg}` : arg);
      ui.ok(t('Dopisano', 'Added'));
    },
  });
  const require_render = (s) => s.split('\n').map((l) => `  ${l}`).join('\n');
};
