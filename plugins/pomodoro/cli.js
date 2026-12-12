'use strict';
// Wersja CLI: /pomodoro [minuty pracy] [minuty przerwy] · status · stop
module.exports.register = (api) => {
  const { t, c, ui } = api;
  let timer = null, until = 0, phase = 'work', work = 25, pause = 5, done = 0;
  const stop = () => { const was = !!timer; clearTimeout(timer); timer = null; return was; };
  api.onStop(stop);
  const left = () => { const s = Math.max(0, Math.round((until - Date.now()) / 1000)); return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`; };
  const start = (kind) => {
    phase = kind;
    const ms = (kind === 'work' ? work : pause) * 60000;
    until = Date.now() + ms;
    timer = setTimeout(() => {
      if (phase === 'work') done++;
      process.stdout.write('\x07');
      ui.async(`  ${c.accent('⏰')} ${phase === 'work' ? t(`Przerwa! ${pause} min`, `Break! ${pause} min`) : t(`Wracamy do pracy — ${work} min`, `Back to work — ${work} min`)} ${c.faint(`(${done} 🍅)`)}`);
      start(phase === 'work' ? 'break' : 'work');
    }, ms);
    timer.unref();
  };
  api.command('pomodoro', {
    pl: 'Pomodoro: [praca] [przerwa] · status · stop', en: 'Pomodoro: [work] [break] · status · stop',
    args: () => ['25 5', '50 10', 'status', 'stop'].map((v) => ({ value: v, info: '' })),
    run: async (app, arg) => {
      if (arg === 'stop') return stop() ? ui.ok(t('Zatrzymano', 'Stopped')) : ui.note(t('Nie działa.', 'Not running.'));
      if (arg === 'status' || (!arg && timer)) return ui.note(timer ? `${phase === 'work' ? t('praca', 'work') : t('przerwa', 'break')} ${left()} · ${done} 🍅` : t('Nie działa — /pomodoro', 'Not running — /pomodoro'));
      const [a, b] = arg.split(/\s+/).map(Number);
      work = a > 0 ? a : 25; pause = b > 0 ? b : 5;
      stop(); start('work');
      ui.ok(t(`Start: ${work} min pracy, ${pause} min przerwy.`, `Started: ${work} min work, ${pause} min break.`));
    },
  });
};
