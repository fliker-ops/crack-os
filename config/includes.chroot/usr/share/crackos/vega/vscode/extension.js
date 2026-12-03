// Vega (Crack OS): escribe un aviso cuando aparece un error nuevo para que Vega se frustre.
// Sin dependencias; no manda nada por la red.
const vscode = require('vscode');
const fs = require('fs');
const os = require('os');
const path = require('path');

function stateDir() {
  const base = process.env.XDG_RUNTIME_DIR || os.tmpdir();
  return path.join(base, 'crackos-vega');
}

let lastSent = 0;
function notify(source, detail) {
  const now = Date.now();
  if (now - lastSent < 4000) return;           // como mucho un berrinche cada 4 s
  lastSent = now;
  try {
    const dir = stateDir();
    fs.mkdirSync(dir, { recursive: true });
    const tmp = path.join(dir, 'error.json.tmp');
    fs.writeFileSync(tmp, JSON.stringify({ source, detail, ts: now / 1000 }));
    fs.renameSync(tmp, path.join(dir, 'error.json'));
  } catch (e) { /* Vega no es critico */ }
}

function errorCount() {
  let n = 0;
  for (const [, diags] of vscode.languages.getDiagnostics()) {
    for (const d of diags) if (d.severity === vscode.DiagnosticSeverity.Error) n++;
  }
  return n;
}

function activate(context) {
  let errors = errorCount();
  let timer = null;
  context.subscriptions.push(vscode.languages.onDidChangeDiagnostics(() => {
    clearTimeout(timer);
    // espera a que dejes de escribir para no frustrarse con cada letra
    timer = setTimeout(() => {
      const n = errorCount();
      if (n > errors) notify('vscode', n + ' errores');
      errors = n;
    }, 1500);
  }));
  if (vscode.window.onDidEndTerminalShellExecution) {
    context.subscriptions.push(vscode.window.onDidEndTerminalShellExecution((e) => {
      if (e.exitCode !== undefined && e.exitCode !== 0 && e.exitCode !== 130) notify('vscode-terminal', 'codigo ' + e.exitCode);
    }));
  }
  context.subscriptions.push(vscode.tasks.onDidEndTaskProcess((e) => {
    if (e.exitCode) notify('vscode-tarea', e.execution.task.name);
  }));
}

function deactivate() {}

module.exports = { activate, deactivate };
