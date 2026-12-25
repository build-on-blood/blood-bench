#!/usr/bin/env node
"use strict";
// stream_validate_bench Node.js port. Uses BigInt for 64-bit arithmetic.

const MASK = (1n << 64n) - 1n;
const SEED = 0x2545F4914F6CDD1Dn;
const FNV_OFFSET = 14695981039346656037n;
const FNV_PRIME = 1099511628211n;

function lcgNext(x) {
  return (x * 6364136223846793005n + 1442695040888963407n) & MASK;
}
function fnvStep(h, b) {
  return ((h ^ BigInt(b)) * FNV_PRIME) & MASK;
}
function sinkStep(s, v) {
  return ((s ^ BigInt(v)) * FNV_PRIME) & MASK;
}

class Gen {
  constructor() { this.x = SEED; }
  next() {
    this.x = lcgNext(this.x);
    return Number((this.x >> 33n) & 0xFFn);
  }
}

function letters(g, n) {
  let out = "";
  for (let i = 0; i < n; i++) out += String.fromCharCode(97 + (g.next() % 26));
  return out;
}

function makeLine(g) {
  const kind = g.next() % 8;
  const n = g.next() % 1000;
  const word = letters(g, 3 + (g.next() % 6));
  let line;
  if (kind <= 2) {
    line = '{"id":' + n + ',"tag":"' + word + '","vals":[' + g.next() + ',' + g.next() + '],"ok":true}';
  } else if (kind === 3) {
    const bad = g.next() % 5;
    if (bad === 0) line = '{"id":' + n + ',"tag":"' + word + '}';
    else if (bad === 1) line = '{"id":' + n + ',"tag":"' + word + '\\q"}';
    else if (bad === 2) line = '{"id":' + n + ',"vals":[' + g.next() + ',' + g.next() + '}';
    else if (bad === 3) line = '{"id":' + n + ',}';
    else line = '{"id":' + n + ',"ok":tru}';
  } else if (kind <= 5) {
    if (g.next() % 2 === 0) line = word + "," + n + "," + letters(g, 4) + ",ok";
    else line = '"' + word + "," + n + '",' + letters(g, 3) + "," + g.next() + ",ok";
  } else if (kind === 6) {
    const bad = g.next() % 4;
    if (bad === 0) line = word + "," + n + ",ok";
    else if (bad === 1) line = word + "," + n + ",a,b,extra";
    else if (bad === 2) line = '"' + word + "," + n + ",a,b";
    else line = word + '"x,' + n + ",a,b";
  } else {
    line = '{"id":' + n + ',"tag":"' + word + '\\"' + letters(g, 2) + '","ok":false}';
  }
  return line + "\n";
}

function generate(target) {
  const g = new Gen();
  let buf = "";
  if (target === 0) return Buffer.alloc(0);
  while (buf.length < target) buf += makeLine(g);
  return Buffer.from(buf, "ascii");
}

function skipWs(d, i) {
  while (i < d.length && (d[i] === 32 || d[i] === 9 || d[i] === 10 || d[i] === 13)) i++;
  return i;
}
function isHex(b) {
  return (b >= 48 && b <= 57) || (b >= 97 && b <= 102) || (b >= 65 && b <= 70);
}
function parseString(d, i) {
  if (i >= d.length || d[i] !== 34) return -1;
  i++;
  while (i < d.length) {
    const b = d[i];
    if (b === 34) return i + 1;
    if (b < 32) return -1;
    if (b === 92) {
      if (i + 1 >= d.length) return -1;
      const e = d[i + 1];
      if (e === 34 || e === 92 || e === 47 || e === 98 || e === 102 || e === 110 || e === 114 || e === 116) { i += 2; continue; }
      if (e === 117) {
        if (i + 5 >= d.length) return -1;
        for (let k = 2; k <= 5; k++) if (!isHex(d[i + k])) return -1;
        i += 6;
        continue;
      }
      return -1;
    }
    i++;
  }
  return -1;
}
function parseNumber(d, i) {
  const n = d.length;
  if (i < n && d[i] === 45) i++;
  if (i >= n || d[i] < 48 || d[i] > 57) return -1;
  if (d[i] === 48) {
    i++;
    if (i < n && d[i] >= 48 && d[i] <= 57) return -1;
  } else {
    while (i < n && d[i] >= 48 && d[i] <= 57) i++;
  }
  if (i < n && d[i] === 46) {
    i++;
    if (i >= n || d[i] < 48 || d[i] > 57) return -1;
    while (i < n && d[i] >= 48 && d[i] <= 57) i++;
  }
  if (i < n && (d[i] === 101 || d[i] === 69)) {
    i++;
    if (i < n && (d[i] === 43 || d[i] === 45)) i++;
    if (i >= n || d[i] < 48 || d[i] > 57) return -1;
    while (i < n && d[i] >= 48 && d[i] <= 57) i++;
  }
  return i;
}
function starts(d, i, s) {
  if (i + s.length > d.length) return false;
  for (let k = 0; k < s.length; k++) if (d[i + k] !== s.charCodeAt(k)) return false;
  return true;
}
function parseValue(d, i, depth) {
  i = skipWs(d, i);
  if (i >= d.length) return -1;
  const b = d[i];
  if (b === 123) {
    if (depth + 1 > 64) return -1;
    i = skipWs(d, i + 1);
    if (i < d.length && d[i] === 125) return i + 1;
    for (;;) {
      i = skipWs(d, i);
      i = parseString(d, i);
      if (i < 0) return -1;
      i = skipWs(d, i);
      if (i >= d.length || d[i] !== 58) return -1;
      i = parseValue(d, i + 1, depth + 1);
      if (i < 0) return -1;
      i = skipWs(d, i);
      if (i < d.length && d[i] === 44) { i++; continue; }
      if (i < d.length && d[i] === 125) return i + 1;
      return -1;
    }
  }
  if (b === 91) {
    if (depth + 1 > 64) return -1;
    i = skipWs(d, i + 1);
    if (i < d.length && d[i] === 93) return i + 1;
    for (;;) {
      i = parseValue(d, i, depth + 1);
      if (i < 0) return -1;
      i = skipWs(d, i);
      if (i < d.length && d[i] === 44) { i++; continue; }
      if (i < d.length && d[i] === 93) return i + 1;
      return -1;
    }
  }
  if (b === 34) return parseString(d, i);
  if (starts(d, i, "true")) return i + 4;
  if (starts(d, i, "false")) return i + 5;
  if (starts(d, i, "null")) return i + 4;
  if (b === 45 || (b >= 48 && b <= 57)) return parseNumber(d, i);
  return -1;
}
function validJson(line) {
  let end = parseValue(line, 0, 0);
  if (end < 0) return false;
  end = skipWs(line, end);
  return end === line.length;
}
function validCsv(line) {
  const n = line.length;
  let cols = 1;
  let i = 0;
  let inQuotes = false;
  let afterQuote = false;
  let fieldStart = true;
  while (i < n) {
    const b = line[i];
    if (inQuotes) {
      if (b === 34) {
        if (i + 1 < n && line[i + 1] === 34) { i += 2; continue; }
        inQuotes = false;
        afterQuote = true;
      } else if (b < 32 && b !== 9) return false;
      i++;
      continue;
    }
    if (afterQuote) {
      if (b === 44) {
        cols++;
        afterQuote = false;
        fieldStart = true;
        i++;
        continue;
      }
      return false;
    }
    if (b === 34) {
      if (!fieldStart) return false;
      inQuotes = true;
      fieldStart = false;
      i++;
      continue;
    }
    if (b === 44) {
      cols++;
      fieldStart = true;
      i++;
      continue;
    }
    if (b < 32 && b !== 9) return false;
    fieldStart = false;
    i++;
  }
  if (inQuotes) return false;
  return cols === 4;
}
function classify(line) {
  let i = 0;
  while (i < line.length && (line[i] === 32 || line[i] === 9)) i++;
  if (i < line.length && (line[i] === 123 || line[i] === 91)) return validJson(line) ? 1 : 2;
  return validCsv(line) ? 3 : 4;
}
function fnv1a(data) {
  let h = FNV_OFFSET;
  for (let i = 0; i < data.length; i++) h = fnvStep(h, data[i]);
  return h;
}

function main() {
  let target = 4194304;
  let rounds = 4;
  if (process.argv.length > 2) target = Number(process.argv[2]);
  if (process.argv.length > 3) rounds = Number(process.argv[3]);
  if (rounds === 0) rounds = 1;
  const data = generate(target);
  const digest = fnv1a(data);
  let sink = 0n;
  let records = 0, vj = 0, bj = 0, vc = 0, bc = 0;
  for (let r = 0; r < rounds; r++) {
    records = vj = bj = vc = bc = 0;
    let start = 0;
    let i = 0;
    while (i <= data.length) {
      if (i === data.length || data[i] === 10) {
        if (i > start) {
          let end = i;
          if (end > start && data[end - 1] === 13) end--;
          if (end > start) {
            const line = data.subarray(start, end);
            const code = classify(line);
            records++;
            if (code === 1) vj++;
            else if (code === 2) bj++;
            else if (code === 3) vc++;
            else bc++;
            sink = sinkStep(sink, code);
            sink = sinkStep(sink, end - start);
          }
        }
        start = i + 1;
      }
      i++;
    }
    sink = sinkStep(sink, digest);
  }
  process.stdout.write(
    "stream_validate records=" + records +
    " valid_json=" + vj +
    " bad_json=" + bj +
    " valid_csv=" + vc +
    " bad_csv=" + bc +
    " bytes=" + data.length +
    " digest=" + digest.toString() +
    " sink=" + sink.toString() +
    "\n"
  );
}
main();
