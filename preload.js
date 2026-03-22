'use strict';

const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('edex', {
  // ─── Terminal ──────────────────────────────────────────────────────────────
  terminal: {
    create: (id, cols, rows) => ipcRenderer.invoke('terminal:create', { id, cols, rows }),
    write: (id, data) => ipcRenderer.send('terminal:write', { id, data }),
    resize: (id, cols, rows) => ipcRenderer.send('terminal:resize', { id, cols, rows }),
    destroy: (id) => ipcRenderer.send('terminal:destroy', { id }),
    onData: (cb) => {
      const handler = (_e, payload) => cb(payload);
      ipcRenderer.on('terminal:data', handler);
      return () => ipcRenderer.removeListener('terminal:data', handler);
    },
    onExit: (cb) => {
      const handler = (_e, payload) => cb(payload);
      ipcRenderer.on('terminal:exit', handler);
      return () => ipcRenderer.removeListener('terminal:exit', handler);
    },
  },

  // ─── System Info ───────────────────────────────────────────────────────────
  sysinfo: {
    start: () => ipcRenderer.send('sysinfo:start'),
    stop: () => ipcRenderer.send('sysinfo:stop'),
    onUpdate: (cb) => {
      const handler = (_e, data) => cb(data);
      ipcRenderer.on('sysinfo:update', handler);
      return () => ipcRenderer.removeListener('sysinfo:update', handler);
    },
  },

  // ─── File System ───────────────────────────────────────────────────────────
  fs: {
    readdir: (dirPath) => ipcRenderer.invoke('fs:readdir', dirPath),
    stat: (filePath) => ipcRenderer.invoke('fs:stat', filePath),
  },

  // ─── Window Controls ───────────────────────────────────────────────────────
  window: {
    minimize: () => ipcRenderer.send('window:minimize'),
    maximize: () => ipcRenderer.send('window:maximize'),
    close: () => ipcRenderer.send('window:close'),
  },
});
