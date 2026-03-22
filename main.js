'use strict';

const { app, BrowserWindow, ipcMain, screen } = require('electron');
const path = require('path');
const pty = require('node-pty');
const si = require('systeminformation');
const fs = require('fs');
const os = require('os');

let mainWindow;
const terminals = new Map();
let siInterval = null;

function createWindow() {
  const { width, height } = screen.getPrimaryDisplay().workAreaSize;

  mainWindow = new BrowserWindow({
    width,
    height,
    minWidth: 1024,
    minHeight: 768,
    frame: false,
    backgroundColor: '#000000',
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: false,
    },
    title: 'eDEX-REAL',
    icon: path.join(__dirname, 'assets', 'icon.png'),
  });

  mainWindow.loadFile(path.join(__dirname, 'src', 'index.html'));

  mainWindow.on('closed', () => {
    mainWindow = null;
    stopSysInfo();
    terminals.forEach((t) => t.kill());
    terminals.clear();
  });
}

// ─── Terminal IPC ────────────────────────────────────────────────────────────

ipcMain.handle('terminal:create', (event, { id, cols, rows }) => {
  const shell = process.env.SHELL || (process.platform === 'win32' ? 'cmd.exe' : '/bin/bash');
  const ptyProcess = pty.spawn(shell, [], {
    name: 'xterm-256color',
    cols: cols || 80,
    rows: rows || 24,
    cwd: os.homedir(),
    env: { ...process.env, TERM: 'xterm-256color', COLORTERM: 'truecolor' },
  });

  terminals.set(id, ptyProcess);

  ptyProcess.onData((data) => {
    if (mainWindow && !mainWindow.isDestroyed()) {
      mainWindow.webContents.send('terminal:data', { id, data });
    }
  });

  ptyProcess.onExit(() => {
    terminals.delete(id);
    if (mainWindow && !mainWindow.isDestroyed()) {
      mainWindow.webContents.send('terminal:exit', { id });
    }
  });

  return { success: true };
});

ipcMain.on('terminal:write', (event, { id, data }) => {
  const t = terminals.get(id);
  if (t) t.write(data);
});

ipcMain.on('terminal:resize', (event, { id, cols, rows }) => {
  const t = terminals.get(id);
  if (t) t.resize(cols, rows);
});

ipcMain.on('terminal:destroy', (event, { id }) => {
  const t = terminals.get(id);
  if (t) {
    t.kill();
    terminals.delete(id);
  }
});

// ─── System Information IPC ──────────────────────────────────────────────────

async function getSysInfo() {
  const [cpu, mem, fsSize, networkStats, osInfo, cpuTemp] = await Promise.all([
    si.currentLoad(),
    si.mem(),
    si.fsSize(),
    si.networkStats(),
    si.osInfo(),
    si.cpuTemperature().catch(() => ({ main: null })),
  ]);

  const cpuHistory = global.cpuHistory || [];
  cpuHistory.push(Math.round(cpu.currentLoad));
  if (cpuHistory.length > 60) cpuHistory.shift();
  global.cpuHistory = cpuHistory;

  const ramHistory = global.ramHistory || [];
  const ramPct = Math.round((mem.active / mem.total) * 100);
  ramHistory.push(ramPct);
  if (ramHistory.length > 60) ramHistory.shift();
  global.ramHistory = ramHistory;

  const netIn = networkStats.reduce((s, n) => s + (n.rx_sec || 0), 0);
  const netOut = networkStats.reduce((s, n) => s + (n.tx_sec || 0), 0);

  const netInHistory = global.netInHistory || [];
  const netOutHistory = global.netOutHistory || [];
  netInHistory.push(netIn);
  netOutHistory.push(netOut);
  if (netInHistory.length > 60) netInHistory.shift();
  if (netOutHistory.length > 60) netOutHistory.shift();
  global.netInHistory = netInHistory;
  global.netOutHistory = netOutHistory;

  return {
    cpu: {
      load: Math.round(cpu.currentLoad),
      cores: cpu.cpus ? cpu.cpus.map((c) => Math.round(c.load)) : [],
      history: [...cpuHistory],
      temp: cpuTemp.main,
    },
    mem: {
      total: mem.total,
      used: mem.active,
      free: mem.available,
      pct: ramPct,
      history: [...ramHistory],
    },
    disk: fsSize.slice(0, 4).map((d) => ({
      fs: d.fs,
      mount: d.mount,
      size: d.size,
      used: d.used,
      pct: d.use,
    })),
    net: {
      inBytes: netIn,
      outBytes: netOut,
      inHistory: [...netInHistory],
      outHistory: [...netOutHistory],
    },
    os: {
      distro: osInfo.distro,
      release: osInfo.release,
      hostname: osInfo.hostname,
      platform: osInfo.platform,
      uptime: os.uptime(),
    },
  };
}

function startSysInfo() {
  if (siInterval) return;
  siInterval = setInterval(async () => {
    if (mainWindow && !mainWindow.isDestroyed()) {
      try {
        const data = await getSysInfo();
        mainWindow.webContents.send('sysinfo:update', data);
      } catch (_) {}
    }
  }, 1500);
}

function stopSysInfo() {
  if (siInterval) {
    clearInterval(siInterval);
    siInterval = null;
  }
}

ipcMain.on('sysinfo:start', () => startSysInfo());
ipcMain.on('sysinfo:stop', () => stopSysInfo());

// ─── File System IPC ─────────────────────────────────────────────────────────

ipcMain.handle('fs:readdir', async (event, dirPath) => {
  try {
    const resolved = path.resolve(dirPath || os.homedir());
    const entries = fs.readdirSync(resolved, { withFileTypes: true });
    return {
      path: resolved,
      entries: entries.map((e) => ({
        name: e.name,
        isDir: e.isDirectory(),
        isSymlink: e.isSymbolicLink(),
      })),
    };
  } catch (err) {
    return { path: dirPath, error: err.message, entries: [] };
  }
});

ipcMain.handle('fs:stat', async (event, filePath) => {
  try {
    const stat = fs.statSync(filePath);
    return { size: stat.size, mtime: stat.mtime, isDir: stat.isDirectory() };
  } catch (err) {
    return { error: err.message };
  }
});

// ─── Window controls IPC ─────────────────────────────────────────────────────

ipcMain.on('window:minimize', () => mainWindow && mainWindow.minimize());
ipcMain.on('window:maximize', () => {
  if (!mainWindow) return;
  mainWindow.isMaximized() ? mainWindow.unmaximize() : mainWindow.maximize();
});
ipcMain.on('window:close', () => {
  if (mainWindow) mainWindow.close();
});

// ─── App lifecycle ────────────────────────────────────────────────────────────

app.whenReady().then(createWindow);

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') app.quit();
});

app.on('activate', () => {
  if (BrowserWindow.getAllWindows().length === 0) createWindow();
});
