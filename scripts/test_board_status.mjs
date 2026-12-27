import assert from 'node:assert/strict';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
global.document = {
  readyState: 'loading',
  addEventListener() {},
  querySelector() { return null; }
};
const { boardStatusText } = require('../board/board.js');

assert.equal(boardStatusText({ configured: false }), 'On this device only.');
assert.equal(boardStatusText({ started: false, connected: false }), 'Offline');
assert.equal(boardStatusText({ started: true, connected: false, everConnected: false }), 'Connecting…');
assert.equal(boardStatusText({ started: true, connected: false, everConnected: true }), 'Reconnecting');
assert.equal(boardStatusText({ started: true, connected: true, boardReady: false }), 'Connecting…');
assert.equal(boardStatusText({
  started: true, connected: true, boardReady: true, presenceDenied: true
}), 'Live, viewers hidden');
assert.equal(boardStatusText({
  started: true, connected: true, boardReady: true, onlineCount: 1
}), 'Live · 1 person online');
assert.equal(boardStatusText({
  started: true, connected: true, boardReady: true, onlineCount: 3
}), 'Live · 3 people online');
assert.equal(boardStatusText({
  started: true, connected: true, boardReady: true
}), 'Live');
assert.equal(boardStatusText({
  started: true, connected: true, boardReady: true, boardFailed: true
}), 'Could not load the shared board.');
assert.equal(boardStatusText({
  started: true, connected: false, everConnected: true, boardReady: true, onlineCount: 4
}), 'Reconnecting');

console.log('board status text follows connection, first snapshot, and presence');
