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
  return { cores: os.cpus().length, cpu: 1 - (b.idle - a.idle) / Math.max(1, b.total - a.total), gpu: gpu(), memTotal: os.totalmem(), memUsed: os.totalmem() - freeMemory(), disk: disk(), uptime: os.uptime(), processes: top() };
}
const gb = (v) => `${(v / 1073741824).toFixed(1)} GB`;
// obciążenie grafiki (tylko macOS) i najcięższe procesy (poza Windows)
function gpu() {
  if (process.platform !== 'darwin') return null;
  try { const m = execFileSync('/usr/sbin/ioreg', ['-r', '-d', '1', '-w', '0', '-c', 'IOAccelerator'], { encoding: 'utf8' }).match(/"Device Utilization %"=(\d+)/); return m ? Number(m[1]) / 100 : null; } catch { return null; }
}
function top() {
  if (process.platform === 'win32') return [];
  try {
    const out = execFileSync('ps', ['-Ao', 'pcpu=,rss=,comm='], { encoding: 'utf8', maxBuffer: 4 << 20 });
    return out.split('\n').map((l) => l.trim().match(/^([\d.,]+)\s+(\d+)\s+(.*)$/)).filter(Boolean)
      .map((m) => ({ cpu: parseFloat(m[1].replace(',', '.')), memory: Number(m[2]) * 1024, name: m[3].split('/').pop() }))
      .sort((a, b) => b.cpu - a.cpu).slice(0, 5);
  } catch { return []; }
}

module.exports.register = (api) => {
  const { t, c, ui } = api;
  const line = (name, share, extra) => `  ${name.padEnd(6)} ${c.accent('█'.repeat(Math.round(share * 30)))}${c.faint('░'.repeat(30 - Math.round(share * 30)))} ${String(Math.round(share * 100)).padStart(3)}% ${c.faint(extra)}`;
  const print = async () => {
    const s = await stats();
    ui.print(line('CPU', s.cpu, `${s.cores} ${t('rdzeni', 'cores')}`));
    if (s.gpu !== null) ui.print(line('GPU', s.gpu, ''));
    ui.print(line('RAM', s.memUsed / s.memTotal, `${gb(s.memUsed)} / ${gb(s.memTotal)}`));
    if (s.disk) ui.print(line(t('Dysk', 'Disk'), s.disk.used / s.disk.total, `${gb(s.disk.used)} / ${gb(s.disk.total)}`));
    ui.print(c.faint(`  ${t('działa od', 'up')} ${Math.floor(s.uptime / 3600)} h ${Math.floor((s.uptime % 3600) / 60)} min`));
    if (s.processes.length) {
      ui.print('');
      for (const p of s.processes) ui.print(`  ${p.name.slice(0, 28).padEnd(28)} ${c.accent(`${p.cpu.toFixed(1)}%`.padStart(7))} ${c.faint(p.memory < 1073741824 ? `${Math.round(p.memory / 1048576)} MB` : gb(p.memory))}`);
    }
  };
  api.command('monitor', { pl: 'Monitor systemu (CPU, GPU, RAM, dysk, procesy)', en: 'System monitor (CPU, GPU, RAM, disk, processes)', run: print });
  api.tool({
    name: 'system_stats', description: 'CPU, GPU, memory, disk, uptime and the top processes of this computer.', parameters: { type: 'object', properties: {} }, summary: () => '',
    run: async () => { const s = await stats(); return { text: JSON.stringify(s), note: `CPU ${Math.round(s.cpu * 100)}% · RAM ${gb(s.memUsed)}/${gb(s.memTotal)}` }; },
  });
};
