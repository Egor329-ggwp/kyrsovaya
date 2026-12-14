const fs = require('fs');
const D = require('docx');
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, ImageRun, AlignmentType, WidthType, BorderStyle,
  ShadingType, LevelFormat, HeadingLevel, Footer, PageNumber, PageBreak, PositionalTab, PositionalTabAlignment,
  PositionalTabRelativeTo, PositionalTabLeader, VerticalAlign, TabStopType,
} = D;

const FONT = 'Times New Roman';
const CONTENT_W = 11906 - 1701 - 850; // A4, поля 30/15 мм
const sizes = JSON.parse(fs.readFileSync(__dirname + '/sizes.json', 'utf8'));

const state = { tbl: 0, fig: 0, headings: [], pages: {} };
const out = [];            // блоки документа
const push = (...b) => out.push(...b);

const run = (t, o = {}) => new TextRun({ text: t, font: FONT, size: 28, ...o });
const mono = (t, o = {}) => new TextRun({ text: t, font: 'Courier New', size: 18, ...o });

function p(text, o = {}) {
  const parts = Array.isArray(text) ? text : [text];
  push(new Paragraph({
    alignment: o.align || AlignmentType.JUSTIFIED,
    spacing: { line: 360, before: 0, after: 0 },
    indent: o.noIndent ? undefined : { firstLine: 709 },
    keepNext: o.keepNext,
    children: parts.map((t) => (typeof t === 'string' ? run(t, o.run) : t)),
  }));
}
const b = (t) => run(t, { bold: true });
const i = (t) => run(t, { italics: true });
const c = (t) => new TextRun({ text: t, font: 'Courier New', size: 24 }); // inline-код

function h1(text, o = {}) {
  state.headings.push({ level: 1, text });
  push(new Paragraph({
    heading: HeadingLevel.HEADING_1, pageBreakBefore: o.pageBreak !== false, alignment: o.left ? AlignmentType.LEFT : AlignmentType.CENTER,
    spacing: { before: 0, after: 360, line: 360 }, keepNext: true, children: [run(text.toUpperCase(), { bold: true })],
  }));
}
function h2(text) {
  state.headings.push({ level: 2, text });
  push(new Paragraph({
    heading: HeadingLevel.HEADING_2, spacing: { before: 240, after: 120, line: 360 }, keepNext: true,
    indent: { firstLine: 709 }, children: [run(text, { bold: true })],
  }));
}
function h3(text) {
  push(new Paragraph({
    heading: HeadingLevel.HEADING_3, spacing: { before: 120, after: 60, line: 360 }, keepNext: true,
    indent: { firstLine: 709 }, children: [run(text, { bold: true, italics: true })],
  }));
}

function ul(items, ref = 'bul') {
  for (const it of items) {
    push(new Paragraph({
      numbering: { reference: ref, level: 0 }, alignment: AlignmentType.JUSTIFIED, spacing: { line: 360 },
      children: (Array.isArray(it) ? it : [it]).map((t) => (typeof t === 'string' ? run(t) : t)),
    }));
  }
}
let numRefCounter = 0;
const numConfigs = [];
function ol(items) { // каждый список — отдельная нумерация
  const ref = 'ol' + (++numRefCounter);
  numConfigs.push({ reference: ref, levels: [{ level: 0, format: LevelFormat.DECIMAL, text: '%1)', alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 1069, hanging: 360 } } } }] });
  ul(items, ref);
}

const border = { style: BorderStyle.SINGLE, size: 4, color: '000000' };
const borders = { top: border, bottom: border, left: border, right: border };

function cell(content, w, o = {}) {
  const parts = Array.isArray(content) ? content : [content];
  return new TableCell({
    width: { size: w, type: WidthType.DXA }, borders, verticalAlign: VerticalAlign.TOP,
    shading: o.head ? { fill: 'E7E6E6', type: ShadingType.CLEAR, color: 'auto' } : undefined,
    margins: { top: 40, bottom: 40, left: 80, right: 80 },
    children: [new Paragraph({
      alignment: o.head ? AlignmentType.CENTER : (o.align || AlignmentType.LEFT), spacing: { line: 252 },
      children: parts.map((t) => (typeof t === 'string' ? new TextRun({ text: t, font: o.mono ? 'Courier New' : FONT, size: o.mono ? 20 : 24, bold: !!o.head }) : t)),
    })],
  });
}
// table(caption, header[], rows[][], widths (доли), o)
function table(caption, header, rows, ratios, o = {}) {
  state.tbl += 1;
  push(new Paragraph({ spacing: { before: 120, after: 60, line: 360 }, keepNext: true, children: [run(`Таблица ${state.tbl} – ${caption}`)] }));
  const sum = ratios.reduce((a, x) => a + x, 0);
  const w = ratios.map((r) => Math.floor((CONTENT_W * r) / sum));
  w[w.length - 1] += CONTENT_W - w.reduce((a, x) => a + x, 0);
  push(new Table({
    width: { size: CONTENT_W, type: WidthType.DXA }, columnWidths: w,
    rows: [
      new TableRow({ tableHeader: true, cantSplit: true, children: header.map((h, k) => cell(h, w[k], { head: true })) }),
      ...rows.map((r) => new TableRow({ cantSplit: true, children: r.map((t, k) => cell(String(t), w[k], { mono: (o.monoCols || []).includes(k) })) })),
    ],
  }));
  push(new Paragraph({ spacing: { after: 120 }, children: [] }));
}

function code(text, caption) {
  const MAXC = 90;
  const lines = [];
  for (const raw of text.replace(/\t/g, '    ').replace(/\s+$/, '').split('\n')) {
    let ln = raw; const lead = (ln.match(/^ */) || [''])[0] + '    ';
    while (ln.length > MAXC) {
      let cut = ln.lastIndexOf(' ', MAXC); if (cut <= lead.length) cut = MAXC;
      lines.push(ln.slice(0, cut)); ln = lead + ln.slice(cut).trimStart();
    }
    lines.push(ln);
  }
  if (caption) push(new Paragraph({ spacing: { before: 120, after: 60, line: 360 }, keepNext: true, children: [run(caption)] }));
  lines.forEach((ln, idx) => push(new Paragraph({
    spacing: { line: 220, before: 0, after: 0 }, keepLines: true, keepNext: idx < Math.min(3, lines.length - 1),
    shading: { fill: 'F2F2F2', type: ShadingType.CLEAR, color: 'auto' },
    indent: { left: 60 }, children: [mono(ln.length ? ln : ' ')],
  })));
  push(new Paragraph({ spacing: { after: 120 }, children: [] }));
}
// фрагмент файла: от строки с from до строки перед to
function snip(file, from, to) {
  const src = fs.readFileSync(__dirname + '/../' + file, 'utf8').split('\n');
  const s = src.findIndex((l) => l.includes(from));
  if (s < 0) throw new Error('snip start not found: ' + from);
  let e = src.length;
  if (to) { e = src.findIndex((l, k) => k > s && l.includes(to)); if (e < 0) throw new Error('snip end not found: ' + to); }
  return src.slice(s, e).join('\n');
}
const whole = (file) => fs.readFileSync(__dirname + '/../' + file, 'utf8');

function figure(name, caption, maxW = 600) {
  state.fig += 1;
  const [w, h] = sizes[name];
  const width = Math.min(maxW, 620), height = Math.round((h * width) / w);
  push(new Paragraph({ alignment: AlignmentType.CENTER, keepNext: true, spacing: { before: 120, after: 60 }, children: [
    new ImageRun({ type: 'png', data: fs.readFileSync(`${__dirname}/../docs/${name}.png`), transformation: { width, height },
      altText: { title: caption, description: caption, name } })] }));
  push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 200, line: 360 }, children: [run(`Рисунок ${state.fig} – ${caption}`)] }));
}
function shot(file, caption) { // место под скриншот
  state.fig += 1;
  push(new Table({ width: { size: CONTENT_W, type: WidthType.DXA }, columnWidths: [CONTENT_W], rows: [new TableRow({ height: { value: 3600, rule: 'atLeast' }, cantSplit: true, children: [
    new TableCell({ width: { size: CONTENT_W, type: WidthType.DXA }, borders: { top: { ...border, style: BorderStyle.DASHED }, bottom: { ...border, style: BorderStyle.DASHED }, left: { ...border, style: BorderStyle.DASHED }, right: { ...border, style: BorderStyle.DASHED } }, verticalAlign: VerticalAlign.CENTER, children: [
      new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ text: `[Вставьте скриншот: screenshots/${file}]`, font: FONT, size: 24, color: '7F7F7F' })] })] })] })] }));
  push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 60, after: 200, line: 360 }, children: [run(`Рисунок ${state.fig} – ${caption}`)] }));
}

module.exports = { D, FONT, CONTENT_W, state, out, push, run, mono, p, b, i, c, h1, h2, h3, ul, ol, numConfigs, table, code, snip, whole, figure, shot, cell, border };
