import fs from 'node:fs/promises';
import path from 'node:path';
import { Workbook, SpreadsheetFile } from '@oai/artifact-tool';

const taskRoot = '${PTP_INPUT_9F03DF9C8D}';
const atlasMode = process.argv.includes('--atlases');
const stage = path.join(taskRoot, atlasMode ? 'outputs/atlas_handoff_20261208' : 'outputs/image_handoff_20261208');
const data = JSON.parse(await fs.readFile(path.join(stage, atlasMode ? 'atlas_workbook_data.json' : 'handoff_data.json'), 'utf8'));
const workbookName = atlasMode ? '1K拼图文字对照.xlsx' : '图片文字对照.xlsx';
const wb = Workbook.create();
const fontFamily = 'Helvetica Neue';

function colName(index) {
  let s = '';
  while (index) { index--; s = String.fromCharCode(65 + index % 26) + s; index = Math.floor(index / 26); }
  return s;
}

function authorSheet(name, title, subtitle, headers, rows, widths, tableName) {
  const sheet = wb.worksheets.add(name);
  const last = colName(headers.length + 1);
  const lastRow = 7 + rows.length;
  const used = sheet.getRange(`B2:${last}${lastRow}`);
  used.format.font = { name: fontFamily, size: 10, color: '#20252B' };
  used.format.verticalAlignment = 'center';
  used.format.rowHeight = 14;
  sheet.showGridLines = false;
  sheet.getRange('A:A').format.columnWidth = 2.83203125;
  sheet.getRange('B2').values = [[title]];
  sheet.getRange(`B2:${last}2`).format.font = { name: fontFamily, size: 14, color: '#233B50' };
  sheet.getRange(`B2:${last}2`).format.rowHeight = 24;
  sheet.getRange(`B2:${last}2`).format.borders = { bottom: { style: 'thin', color: '#C7D5DF' } };
  sheet.getRange('B3').values = [[name]];
  sheet.getRange('B3').format.font = { name: fontFamily, size: 10, color: '#64727F' };
  sheet.getRange('B5').values = [[subtitle]];
  sheet.getRange('B5').format.font = { name: fontFamily, size: 10, italic: true, color: '#4A5866' };
  sheet.getRange('A7').values = [['x']];
  sheet.getRange('A7').format.font = { name: fontFamily, size: 10, color: '#B8C2CB' };
  sheet.getRange(`B7:${last}7`).values = [headers];
  sheet.getRange(`B8:${last}${lastRow}`).values = rows;
  const table = sheet.tables.add(`B7:${last}${lastRow}`, true, tableName);
  table.style = 'TableStyleLight9';
  table.showFilterButton = true;
  sheet.getRange(`B7:${last}7`).format = {
    fill: '#F2F2F2', font: { name: fontFamily, size: 10, bold: true, color: '#233B50' },
    horizontalAlignment: 'center', verticalAlignment: 'center', rowHeight: 22,
  };
  sheet.getRange(`B8:${last}${lastRow}`).format.wrapText = true;
  for (let i = 0; i < widths.length; i++) {
    const c = colName(i + 2);
    sheet.getRange(`${c}:${c}`).format.columnWidthPx = widths[i];
  }
  for (let r = 0; r < rows.length; r++) {
    let lines = 1;
    for (let c = 0; c < rows[r].length; c++) {
      const value = String(rows[r][c] ?? '');
      const charsPerLine = Math.max(4, Math.floor((widths[c] - 14) / (/[\u3000-\uffff]/u.test(value) ? 14 : 6.7)));
      const wrapped = value.split('\n').reduce((n, segment) => n + Math.max(1, Math.ceil(segment.length / charsPerLine)), 0);
      lines = Math.max(lines, wrapped);
    }
    const row = sheet.getRange(`B${r + 8}:${last}${r + 8}`);
    if (lines > 1) row.format.autofitRows();
    row.format.rowHeight = lines === 1 ? 14 : lines * 15 + 5;
  }
  sheet.freezePanes.freezeRows(7);
  sheet.freezePanes.freezeColumns(atlasMode && ['图片清单', '逐处对照'].includes(name) ? 4 : name === '图片清单' ? 3 : 2);
  return sheet;
}

if (atlasMode) {
  authorSheet('拼图总览', '玩具箱之国的爱丽丝 1K拼图总览',
    `${data.summary.length}张1024×1024拼图，423张小图均保留原始像素。按拼图文件和I编号查看中文。`,
    ['拼图文件','分类','小图数量','文字区域数','画布尺寸（像素）'],
    data.summary, [160, 110, 100, 110, 200], 'AtlasSummary');
  authorSheet('图片清单', '1K拼图图片文字清单',
    '按拼图、I编号排列。切图范围为[left, top, right, bottom]，右和下不包含在区域中。',
    ['拼图文件','图块编号','原图片文件名','分类','需清除的原字','替换中文','切图范围（像素）','处理说明'],
    data.files, [140, 80, 330, 115, 280, 280, 190, 355], 'AtlasImages');
  authorSheet('逐处对照', '1K拼图文字逐处对照',
    '文字位置为拼图上的原始像素坐标，仅供定位。多处文字和所有状态均需处理。',
    ['拼图文件','图块编号','原图片文件名','区域序号','位置或状态','需清除的原字','替换中文','文字位置（拼图像素）'],
    data.labels, [140, 80, 330, 80, 260, 280, 280, 210], 'AtlasLabels');
  authorSheet('修图说明', '1K拼图处理及返回说明',
    '保持同名1024×1024 PNG及透明通道，处理完成后按坐标切回原尺寸图片。',
    ['项目','要求'], data.instructions, [155, 880], 'AtlasInstructions');
} else {
authorSheet('图片清单', '玩具箱之国的爱丽丝 图片修图清单',
  `${data.files.length}张原图，${data.labels.length}处文字与状态。图片统一放在“待P图片”文件夹。`,
  ['序号','图片文件名','分类','需清除的原字','替换中文','尺寸（像素）','处理说明'],
  data.files, [55, 370, 112, 285, 285, 112, 350], 'ImageFileList');

authorSheet('逐处对照', '图片文字逐处对照',
  '同一文件的各处文字分别列出。位置范围为原图像素[x0, y0, x1, y1]，仅供定位。',
  ['图片文件名','区域序号','位置或状态','需清除的原字','替换中文','位置范围（像素）','参考字号','字色','描边色','方向'],
  data.labels, [370, 65, 255, 255, 255, 165, 70, 85, 85, 115], 'ImageLabelList');

authorSheet('修图说明', '图片修图交接要求',
  '按已确认的字重处理。游戏Logo保持原样。',
  ['项目','要求'], data.instructions, [155, 880], 'ImageHandoffNotes');
}

wb.worksheets.setActiveWorksheet(atlasMode ? '拼图总览' : '图片清单');
wb.recalculate();
console.log((await wb.inspect({kind:'table',range:'图片清单!B7:H11',include:'values',tableMaxRows:5,tableMaxCols:7,maxChars:2200})).ndjson);
console.log((await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A',options:{useRegex:true,maxResults:10},maxChars:800})).ndjson);
const output = await SpreadsheetFile.exportXlsx(wb);
await output.save(path.join(stage, workbookName));
const previews = atlasMode ? [
  ['拼图总览','B2:F14','atlas_summary_preview.png'],
  ['图片清单','B2:I10','file_list_preview.png'],
  ['逐处对照','B2:I11','label_list_preview.png'],
  ['修图说明','B2:C17','instructions_preview.png'],
] : [
  ['图片清单','B2:H12','file_list_preview.png'],
  ['逐处对照','B2:K12','label_list_preview.png'],
  ['修图说明','B2:C19','instructions_preview.png'],
];
for (const [sheetName, range, filename] of previews) {
  const preview = await wb.render({sheetName,range,scale:1.4,format:'png'});
  await fs.writeFile(path.join(stage,filename),new Uint8Array(await preview.arrayBuffer()));
}
console.log('WORKBOOK_SAVED',path.join(stage,workbookName));
