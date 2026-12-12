'use strict';
// Wersja CLI: /monitor — obciążenie, pamięć i dysk na żywo (bez skryptu zsh, działa na każdym systemie).
const os = require('os');
const fs = require('fs');
const { execFileSync } = require('child_process');

function disk() {
  try { const s = fs.statfsSync(os.homedir()); return { total: s.blocks * s.bsize, used: (s.blocks - s.bavail) * s.bsize }; } catch { return null; }
}
function cpuTimes() {
  return os.cpus().reduce((a, c) => { const total = Object.values(c.times).reduce((x, y) => x + y, 0); return { idle: a.idle + c.times.idle, total: a.total + total }; }, { idle: 0, total: 0 });
}
function freeMemory() {
  try {
    if (process.platform === 'linux') return Number(fs.readFileSync('/proc/meminfo', 'utf8').match(/MemAvailable:\s+(\d+)/)[1]) * 1024;
    if (process.platform === 'darwin') {
      const out = execFileSync('/usr/bin/vm_stat', { encoding: 'utf8' });
      const page = Number((out.match(/page size of (\d+)/) || [0, 16384])[1]);
      const get = (name) => Number((out.match(new RegExp(`${name}:\\s+(\\d+)`)) || [0, 0])[1]);
      return (get('Pages free') + get('Pages inactive') + get('Pages speculative') + get('Pages purgeable')) * page;
    }
  } catch {}
  return os.freemem();
}
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function stats() {
  const a = cpuTimes();
  await sleep(400);
  const b = cpuTimes();
  return { cores: os.cpus().length, cpu: 1 - (b.idle - a.idle) / Math.max(1, b.total - a.total), memTotal: os.totalmem(), memUsed: os.totalmem() - freeMemory(), disk: disk(), uptime: os.uptime() };
}
const gb = (v) => `${(v / 1073741824).toFixed(1)} GB`;

module.exports.register = (api) => {
  const { t, c, ui } = api;
  const line = (name, share, extra) => `  ${name.padEnd(6)} ${c.accent('█'.repeat(Math.round(share * 30)))}${c.faint('░'.repeat(30 - Math.round(share * 30)))} ${String(Math.round(share * 100)).padStart(3)}% ${c.faint(extra)}`;
  const print = async () => {
    const s = await stats();
    ui.print(line('CPU', s.cpu, `${s.cores} ${t('rdzeni', 'cores')}`));
    ui.print(line('RAM', s.memUsed / s.memTotal, `${gb(s.memUsed)} / ${gb(s.memTotal)}`));
    if (s.disk) ui.print(line(t('Dysk', 'Disk'), s.disk.used / s.disk.total, `${gb(s.disk.used)} / ${gb(s.disk.total)}`));
    ui.print(c.faint(`  ${t('działa od', 'up')} ${Math.floor(s.uptime / 3600)} h ${Math.floor((s.uptime % 3600) / 60)} min`));
  };
  api.command('monitor', { pl: 'Monitor systemu (CPU, RAM, dysk)', en: 'System monitor (CPU, RAM, disk)', run: print });
  api.tool({
    name: 'system_stats', description: 'CPU load, memory, disk and uptime of this computer.', parameters: { type: 'object', properties: {} }, summary: () => '',
    run: async () => { const s = await stats(); return { text: JSON.stringify(s), note: `CPU ${Math.round(s.cpu * 100)}% · RAM ${gb(s.memUsed)}/${gb(s.memTotal)}` }; },
  });
};
