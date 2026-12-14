const fs = require('fs');
const L = require('./lib.js');
const { D, FONT, CONTENT_W, state, out, push, run } = L;
const { Document, Packer, Paragraph, TextRun, AlignmentType, Footer, PageNumber, PositionalTab, PositionalTabAlignment, PositionalTabRelativeTo, PositionalTabLeader, LevelFormat } = D;
const p1 = require('./part1.js'), p2 = require('./part2.js'), p3 = require('./part3.js'), p4 = require('./part4.js');

const pages = fs.existsSync(__dirname + '/pages.json') ? JSON.parse(fs.readFileSync(__dirname + '/pages.json', 'utf8')) : {};

p1.titlePage();
p1.task();
// место под содержание
const tocIndex = out.length;
p1.intro(); p1.chapter1(); p2.chapter2(); p2.chapter3(); p3.chapter4(); p4.chapter5(); p4.conclusion(); p4.bibliography(); p4.appendices();

// содержание (после того, как известны заголовки)
const toc = [new Paragraph({ pageBreakBefore: true, alignment: AlignmentType.CENTER, spacing: { after: 360 }, children: [run('СОДЕРЖАНИЕ', { bold: true })] })];
for (const h of state.headings) {
  if (h.text.startsWith('Задание')) { /* задание тоже в содержании */ }
  toc.push(new Paragraph({
    spacing: { line: 300, after: 40 }, indent: { left: h.level === 1 ? 0 : 360, right: 500 },
    tabStops: [{ type: D.TabStopType.RIGHT, position: CONTENT_W, leader: D.LeaderType.DOT }],
    children: [run(h.text, { size: 26, bold: h.level === 1 }),
      new TextRun({ children: [new D.Tab(), String(pages[h.text] || '')], font: FONT, size: 26 })],
  }));
}
out.splice(tocIndex, 0, ...toc);

const style = (id, name, size, bold) => ({ id, name, basedOn: 'Normal', next: 'Normal', quickFormat: true, run: { font: FONT, size, bold }, paragraph: { spacing: { before: 0, after: 0 }, keepNext: true } });
const doc = new Document({
  title: 'Курсовая работа: Разработка веб-приложения для оптимизации работы Банка',
  styles: {
    default: { document: { run: { font: FONT, size: 28 } } },
    paragraphStyles: [
      { ...style('Heading1', 'Heading 1', 28, true), run: { font: FONT, size: 28, bold: true }, paragraph: { spacing: { before: 0, after: 360 }, keepNext: true, outlineLevel: 0 } },
      { ...style('Heading2', 'Heading 2', 28, true), run: { font: FONT, size: 28, bold: true }, paragraph: { spacing: { before: 240, after: 120 }, keepNext: true, outlineLevel: 1 } },
      { ...style('Heading3', 'Heading 3', 28, true), run: { font: FONT, size: 28, bold: true, italics: true }, paragraph: { spacing: { before: 120, after: 60 }, keepNext: true, outlineLevel: 2 } },
    ],
  },
  numbering: { config: [
    { reference: 'bul', levels: [{ level: 0, format: LevelFormat.BULLET, text: '–', alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 1069, hanging: 360 } } } }] },
    ...L.numConfigs,
  ] },
  sections: [{
    properties: { titlePage: true, page: { size: { width: 11906, height: 16838 }, margin: { top: 1134, bottom: 1134, left: 1701, right: 850 } } },
    footers: {
      default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ children: [PageNumber.CURRENT], font: FONT, size: 24 })] })] }),
      first: new Footer({ children: [new Paragraph({ children: [] })] }),
    },
    children: out,
  }],
});
Packer.toBuffer(doc).then((buf) => { fs.writeFileSync(process.argv[2] || 'report.docx', buf); console.log('written', buf.length, 'tables', state.tbl, 'figures', state.fig); });
fs.writeFileSync(__dirname + '/headings.json', JSON.stringify(state.headings));
