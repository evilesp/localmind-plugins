'use strict';
// Wersja CLI: /podcast search <fraza> · subs · episodes <nr|adres> · play <nr> · stop · summary <nr>
const fs = require('fs');
const path = require('path');
const { spawn } = require('child_process');

module.exports.register = (api) => {
  const { t, c, ui } = api;
  let found = [], episodes = [], child = null;
  const stop = () => { if (!child) return false; try { child.kill(); } catch {} child = null; return true; };
  api.onStop(stop);
  const subs = () => api.store.read({ subs: [] }).subs;

  const player = (file) => {
    const tries = process.platform === 'darwin' ? [['afplay', []], ['ffplay', ['-nodisp', '-autoexit']], ['mpv', ['--no-video']]] : [['mpv', ['--no-video', '--really-quiet']], ['ffplay', ['-nodisp', '-autoexit', '-loglevel', 'quiet']]];
    const dirs = (process.env.PATH || '').split(path.delimiter);
    for (const [bin, args] of tries) {
      const name = process.platform === 'win32' ? `${bin}.exe` : bin;
      const found_ = dirs.map((d) => path.join(d, name)).find((p) => fs.existsSync(p));
      if (found_) return spawn(found_, [...args, file], { stdio: 'ignore' });
    }
    return null;
  };

  async function list(feed) {
    const r = JSON.parse(await api.engine.call('episodes', { feed }));
    episodes = r.episodes.map((e) => ({ ...e, show: r.show.title }));
    ui.print(`  ${c.bold(r.show.title)}`);
    ui.print(episodes.slice(0, 15).map((e, i) => `  ${c.accent(String(i + 1).padStart(2))}  ${e.title} ${c.faint(`${e.date.slice(0, 16)} ${e.duration}`)}`).join('\n'));
    ui.note('/podcast play <nr> · /podcast summary <nr>');
  }

  api.command('podcast', {
    pl: 'Podcasty: search · episodes · play · stop · summary · sub · subs', en: 'Podcasts: search · episodes · play · stop · summary · sub · subs', alias: 'podcasty',
    args: () => ['search ', 'subs', 'sub ', 'unsub ', 'episodes ', 'play ', 'summary ', 'stop'].map((v) => ({ value: v, info: '' })),
    run: async (app, arg) => {
      const [action = 'subs', ...rest] = arg.split(/\s+/).filter(Boolean);
      const what = rest.join(' '), n = Number(what) - 1;
      if (action === 'stop') return stop() ? ui.ok(t('Zatrzymano', 'Stopped')) : ui.note(t('Nic nie gra.', 'Nothing is playing.'));
      if (action === 'search') {
        found = JSON.parse(await api.engine.call('search', { term: what })).slice(0, 12);
        if (!found.length) return ui.note(t('Nic nie znaleziono.', 'Nothing found.'));
        ui.print(found.map((p, i) => `  ${c.accent(String(i + 1).padStart(2))}  ${p.name} ${c.faint(p.artist || '')}`).join('\n'));
        return ui.note('/podcast episodes <nr> · /podcast sub <nr>');
      }
      if (action === 'sub') { const p = found[n]; if (!p) return ui.note(t('Najpierw /podcast search', 'First /podcast search')); api.store.write({ subs: [...subs().filter((x) => x.feed !== p.feed), { name: p.name, feed: p.feed }] }); return ui.ok(`${t('Subskrybujesz', 'Subscribed')}: ${p.name}`); }
      if (action === 'unsub') { const s = subs(); if (!s[n]) return ui.note('/podcast unsub <nr>'); s.splice(n, 1); api.store.write({ subs: s }); return ui.ok(t('Usunięto', 'Removed')); }
      if (action === 'episodes') { const feed = /^https?:/.test(what) ? what : (found[n] || subs()[n] || {}).feed; return feed ? list(feed) : ui.note('/podcast episodes <nr|RSS>'); }
      if (action === 'play') {
        const e = episodes[n];
        if (!e) return ui.note(t('Najpierw /podcast episodes', 'First /podcast episodes'));
        stop();
        ui.note(t('Pobieram odcinek…', 'Downloading the episode…'));
        const res = await fetch(e.audio);
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const file = path.join(api.dataDir, 'episode.mp3');
        fs.writeFileSync(file, Buffer.from(await res.arrayBuffer()));
        child = player(file);
        if (!child) return ui.error(t('Brak odtwarzacza — zainstaluj mpv albo ffmpeg.', 'No player — install mpv or ffmpeg.'));
        child.on('exit', () => { child = null; });
        return ui.ok(`♪ ${e.title} ${c.faint('· /podcast stop')}`);
      }
      if (action === 'summary') {
        const e = episodes[n];
        if (!e) return ui.note(t('Najpierw /podcast episodes', 'First /podcast episodes'));
        const out = await api.ai.complete(`${e.show}: ${e.title}\n\n${e.desc}`, { system: 'Summarise what this podcast episode is about in a few sentences, in the language of the description.' });
        return ui.print(`  ${out.replace(/\n/g, '\n  ')}`);
      }
      const s = subs();
      ui.print(s.length ? s.map((p, i) => `  ${c.accent(String(i + 1).padStart(2))}  ${p.name}`).join('\n') : c.dim(t('  Brak subskrypcji — /podcast search <fraza>', '  No subscriptions — /podcast search <phrase>')));
    },
  });
};
