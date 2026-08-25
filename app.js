"use strict";

// 面の並び順: U, R, F, D, L, B (各9マス) -- kociemba の標準展開図と同じ順序。
const FACE_ORDER = ["U", "R", "F", "D", "L", "B"];

// 展開図 (12列 x 9行グリッド) 上での各面の左上原点 [row, col] (0始まり)。
const FACE_ORIGIN = {
  U: [0, 3],
  L: [3, 0],
  F: [3, 3],
  R: [3, 6],
  B: [3, 9],
  D: [6, 3],
};

const COLOR_HEX = {
  W: "#f5f5f5",
  R: "#d92b2b",
  B: "#2b5dd9",
  O: "#ff8c1a",
  G: "#2fae4a",
  Y: "#f5df1c",
};

const COLOR_LABEL = { W: "白", R: "赤", B: "青", O: "橙", G: "緑", Y: "黄" };

const RESET_ARRANGEMENT = "WWWWWWWWWRRRRRRRRRBBBBBBBBBOOOOOOOOOGGGGGGGGGYYYYYYYYY";
const SAMPLE_ARRANGEMENTS = {
  sample1: "YOYOGGRBRYOOGRGGWGGYGRYWRRWWGORBBWRORYWBOBBYBBWBYWOYWO",
  sample2: "BOYGWOYYOYGBGBBROBGRBBRYOBWWOGWYWYWORRRYGRGGGRYWWOBWRO",
};

// 各面を時計回りに90度回したときの面替え表 (newState[i] = oldState[perm[i]])。
// pykociemba の CubieCube から機械的に導出した値 (facelet.py の標準順序に対応)。
const MOVE_PERM = {
  U: [6, 3, 0, 7, 4, 1, 8, 5, 2, 45, 46, 47, 12, 13, 14, 15, 16, 17, 9, 10, 11, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 18, 19, 20, 39, 40, 41, 42, 43, 44, 36, 37, 38, 48, 49, 50, 51, 52, 53],
  R: [0, 1, 20, 3, 4, 23, 6, 7, 26, 15, 12, 9, 16, 13, 10, 17, 14, 11, 18, 19, 29, 21, 22, 32, 24, 25, 35, 27, 28, 51, 30, 31, 48, 33, 34, 45, 36, 37, 38, 39, 40, 41, 42, 43, 44, 8, 46, 47, 5, 49, 50, 2, 52, 53],
  F: [0, 1, 2, 3, 4, 5, 44, 41, 38, 6, 10, 11, 7, 13, 14, 8, 16, 17, 24, 21, 18, 25, 22, 19, 26, 23, 20, 15, 12, 9, 30, 31, 32, 33, 34, 35, 36, 37, 27, 39, 40, 28, 42, 43, 29, 45, 46, 47, 48, 49, 50, 51, 52, 53],
  D: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 24, 25, 26, 18, 19, 20, 21, 22, 23, 42, 43, 44, 33, 30, 27, 34, 31, 28, 35, 32, 29, 36, 37, 38, 39, 40, 41, 51, 52, 53, 45, 46, 47, 48, 49, 50, 15, 16, 17],
  L: [53, 1, 2, 50, 4, 5, 47, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 0, 19, 20, 3, 22, 23, 6, 25, 26, 18, 28, 29, 21, 31, 32, 24, 34, 35, 42, 39, 36, 43, 40, 37, 44, 41, 38, 45, 46, 33, 48, 49, 30, 51, 52, 27],
  B: [11, 14, 17, 3, 4, 5, 6, 7, 8, 9, 10, 35, 12, 13, 34, 15, 16, 33, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 36, 39, 42, 2, 37, 38, 1, 40, 41, 0, 43, 44, 51, 48, 45, 52, 49, 46, 53, 50, 47],
};

let state = RESET_ARRANGEMENT.split("");
let selectedColor = "W";
let solutionMoves = [];
let stepIndex = 0;
let solving = false;

const netEl = document.getElementById("net");
const paletteEl = document.getElementById("palette");
const messageEl = document.getElementById("message");
const solutionEl = document.getElementById("solution");
const playbackEl = document.getElementById("playback");
const stepCounterEl = document.getElementById("step-counter");
const btnSolve = document.getElementById("btn-solve");
const btnPrev = document.getElementById("btn-prev");
const btnNext = document.getElementById("btn-next");

const faceU = document.querySelector(".face-u");
const faceF = document.querySelector(".face-f");
const faceR = document.querySelector(".face-r");

function buildNet() {
  FACE_ORDER.forEach((face, faceIdx) => {
    const [row0, col0] = FACE_ORIGIN[face];
    for (let i = 0; i < 9; i++) {
      const r = Math.floor(i / 3);
      const c = i % 3;
      const cell = document.createElement("div");
      cell.className = "cell";
      cell.style.gridRow = row0 + r + 1;
      cell.style.gridColumn = col0 + c + 1;
      const index = faceIdx * 9 + i;
      cell.dataset.index = String(index);
      cell.addEventListener("click", () => {
        state[index] = selectedColor;
        paintNet();
        paintCube3d();
      });
      netEl.appendChild(cell);
    }
  });
}

function buildPalette() {
  Object.keys(COLOR_HEX).forEach((c) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "swatch" + (c === selectedColor ? " selected" : "");
    btn.style.background = COLOR_HEX[c];
    btn.title = COLOR_LABEL[c];
    btn.dataset.color = c;
    btn.addEventListener("click", () => {
      selectedColor = c;
      document
        .querySelectorAll(".swatch")
        .forEach((s) => s.classList.toggle("selected", s.dataset.color === c));
    });
    paletteEl.appendChild(btn);
  });
}

function paintNet() {
  netEl.querySelectorAll(".cell").forEach((cell) => {
    const idx = Number(cell.dataset.index);
    cell.style.background = COLOR_HEX[state[idx]];
  });
}

function fillFace(faceEl, colors) {
  faceEl.innerHTML = "";
  colors.forEach((c) => {
    const d = document.createElement("div");
    d.style.background = COLOR_HEX[c];
    faceEl.appendChild(d);
  });
}

function paintCube3d() {
  const uIdx = FACE_ORDER.indexOf("U") * 9;
  const fIdx = FACE_ORDER.indexOf("F") * 9;
  const rIdx = FACE_ORDER.indexOf("R") * 9;
  fillFace(faceU, state.slice(uIdx, uIdx + 9));
  fillFace(faceF, state.slice(fIdx, fIdx + 9));
  fillFace(faceR, state.slice(rIdx, rIdx + 9));
}

function setState(arr) {
  state = arr.slice();
  solutionMoves = [];
  stepIndex = 0;
  playbackEl.hidden = true;
  solutionEl.innerHTML = '<p class="hint">「解く」を押すと、ここに手順が表示されます。</p>';
  showMessage("");
  paintNet();
  paintCube3d();
}

function showMessage(text, kind) {
  messageEl.textContent = text;
  messageEl.className = "message" + (kind ? " " + kind : "");
}

function countColors() {
  const counts = { W: 0, R: 0, B: 0, O: 0, G: 0, Y: 0 };
  state.forEach((c) => {
    if (counts[c] === undefined) counts[c] = 0;
    counts[c] += 1;
  });
  return counts;
}

function movesToNotation(moves) {
  return moves.map((m) => {
    if (m.dir === 1) return m.face;
    if (m.dir === -1) return m.face + "'";
    return m.face + String(m.dir);
  });
}

function applyPermutation(perm) {
  const next = new Array(54);
  for (let i = 0; i < 54; i++) next[i] = state[perm[i]];
  state = next;
}

function turnsForward(dir) {
  if (dir === 1) return 1;
  if (dir === -1) return 3;
  return 2;
}

function applyFaceTurn(face, turns) {
  const perm = MOVE_PERM[face];
  for (let t = 0; t < turns; t++) applyPermutation(perm);
}

function renderSolution() {
  const tokens = movesToNotation(solutionMoves);
  solutionEl.innerHTML = "";
  tokens.forEach((tok, i) => {
    const span = document.createElement("span");
    span.className = "move" + (i === stepIndex ? " current" : i < stepIndex ? " done" : "");
    span.textContent = tok;
    solutionEl.appendChild(span);
  });
  stepCounterEl.textContent = `${stepIndex} / ${solutionMoves.length}`;
  btnPrev.disabled = stepIndex === 0;
  btnNext.disabled = stepIndex === solutionMoves.length;
}

async function solve() {
  const counts = countColors();
  const bad = Object.entries(counts).filter(([, n]) => n !== 9);
  if (bad.length > 0) {
    showMessage(
      "各色がちょうど9マスになるように入力してください (" +
        bad.map(([c, n]) => `${COLOR_LABEL[c]}:${n}`).join(", ") +
        ")。",
      "error"
    );
    return;
  }

  solving = true;
  btnSolve.disabled = true;
  showMessage("計算中...");

  try {
    const res = await fetch("/api/solve", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ colors: state }),
    });
    const data = await res.json();
    if (!res.ok) {
      showMessage(data.error || "解を求められませんでした。", "error");
      solutionMoves = [];
      playbackEl.hidden = true;
      solutionEl.innerHTML = '<p class="hint">「解く」を押すと、ここに手順が表示されます。</p>';
      return;
    }
    solutionMoves = data.moves;
    stepIndex = 0;
    if (solutionMoves.length === 0) {
      showMessage("すでに揃っています！", "ok");
      solutionEl.innerHTML = '<p class="hint">手順はありません (揃っています)。</p>';
      playbackEl.hidden = true;
    } else {
      showMessage(`解けました (${solutionMoves.length}手)。`, "ok");
      playbackEl.hidden = false;
      renderSolution();
    }
  } catch (e) {
    showMessage("通信エラーが発生しました: " + e, "error");
  } finally {
    solving = false;
    btnSolve.disabled = false;
  }
}

function next() {
  if (stepIndex >= solutionMoves.length) return;
  const m = solutionMoves[stepIndex];
  applyFaceTurn(m.face, turnsForward(m.dir));
  stepIndex += 1;
  paintNet();
  paintCube3d();
  renderSolution();
}

function prev() {
  if (stepIndex <= 0) return;
  stepIndex -= 1;
  const m = solutionMoves[stepIndex];
  applyFaceTurn(m.face, (4 - turnsForward(m.dir)) % 4);
  paintNet();
  paintCube3d();
  renderSolution();
}

buildPalette();
buildNet();
paintNet();
paintCube3d();

document.getElementById("btn-reset").addEventListener("click", () => setState(RESET_ARRANGEMENT.split("")));
document.getElementById("btn-sample1").addEventListener("click", () => setState(SAMPLE_ARRANGEMENTS.sample1.split("")));
document.getElementById("btn-sample2").addEventListener("click", () => setState(SAMPLE_ARRANGEMENTS.sample2.split("")));
btnSolve.addEventListener("click", () => { if (!solving) solve(); });
btnPrev.addEventListener("click", prev);
btnNext.addEventListener("click", next);
