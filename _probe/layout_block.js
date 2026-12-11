/* ================= 键盘布局（取自本机 Aura Creator 设备表） ================= */
const DEVICE_INFO = { model: 'ROG STRIX SCOPE II RX', vidpid: '0B051AB5', leds: 111, csv: 'ROG STRIX SCOPE II RX_US' };

const DEV_DATA = __DEV__;

const U = 46;                  // 1u 像素
const PITCH = 137;             // 设备表中 1u = 137 像素
const S = U / PITCH;
const PAD = 22;
const CAP_X = 19, CAP_Y = 18;  // 灯珠区域外扩成键帽
const DEV_X0 = 279, DEV_Y0 = 295;

const LABELS = {
  ESC: 'Esc', TLIDE: '`', NEG: '-', EQUATION: '=', L_BRACKETS: '[', R_BRACKETS: ']',
  BACKSLASH: '\\', SEMICOLON: ';', APOSTROPHE: "'", COMMA: ',', DOT: '.', SLASH: '/',
  PRINT: 'PrtSc', SCROLL: 'ScrLk', PAUSE: 'Pause', INSERT: 'Ins', DEL: 'Del',
  HOME: 'Home', END: 'End', PGUP: 'PgUp', PGDN: 'PgDn',
  UP_ARROW: '↑', DN_ARROW: '↓', L_ARROW: '←', R_ARROW: '→',
  NUM_LOCK: 'Num', NUM_DIV: '/', NUM_STAR: '*', NUM_NEG: '-', NUM_PLUS: '+',
  NUM_DOT: '.', NUM_ENTER: 'Enter',
  CAP: 'Caps', L_SHIFT: 'Shift', R_SHIFT: 'Shift', L_CTRL: 'Ctrl', R_CTRL: 'Ctrl',
  L_WIN: 'Win', L_ALT: 'Alt', R_ALT: 'Alt', FN: 'Fn', APP: 'Menu',
  'ROG Logo': 'ROG', BACKSPACE: 'Bksp', SPACE: '', TAB: 'Tab', ENTER: 'Enter'
};

function labelOf(n){
  if(LABELS[n] !== undefined) return LABELS[n];
  if(n.indexOf('NUM_') === 0) return n.slice(4);
  return n;
}

function buildKeys(){
  const out = [];
  DEV_DATA.forEach(function(d){
    if(d.n === 'IND') return;
    const g = d.n === 'ROG Logo' ? 'logo' : (d.x < 2340 ? 'main' : (d.x < 2800 ? 'nav' : 'pad'));
    out.push({
      label: labelOf(d.n),
      x: (d.x - DEV_X0) * S,
      y: (d.y - DEV_Y0) * S,
      w: (d.w + CAP_X * 2) * S - 3,
      h: (d.h + CAP_Y * 2) * S - 3,
      g: g,
      key: d.n,
      leds: d.m ? [d.i].concat(d.m) : [d.i]
    });
  });
  DEV_DATA.filter(function(d){ return d.n === 'IND'; }).forEach(function(d, i){
    out.push({
      label: '', x: (2812 - DEV_X0) * S + i * 27, y: (400 - DEV_Y0) * S,
      w: 20, h: 20, g: 'ind', key: 'IND', leds: [d.i], ind: true
    });
  });
  return out;
}

const KEYS = buildKeys();
let TOTAL_W = 0, TOTAL_H = 0;
KEYS.forEach(function(k){
  TOTAL_W = Math.max(TOTAL_W, k.x + k.w);
  TOTAL_H = Math.max(TOTAL_H, k.y + k.h);
});
