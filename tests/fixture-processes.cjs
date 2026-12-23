'use strict';

// Linux CI shares /proc with unrelated processes, including ones the runner
// cannot inspect. Limit enumeration to the test and its registered children.
// Keep real /proc executable lookups and the full native Android process view.
const fs = require('node:fs');
const pids = new Set([String(process.pid)]);
if (process.platform === 'linux') {
  const read = fs.readdirSync;
  fs.readdirSync = (dir, ...args) => {
    const entries = read(dir, ...args);
    return dir === '/proc' ? entries.filter(pid => pids.has(pid)) : entries;
  };
}
module.exports = pids;
