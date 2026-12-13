// Isolated invocation of this title's bundled TyranoScript parser.
// This reads .ks files only; it does not load Electron, the game, or scenario code.
const fs = require('fs');
const path = require('path');
const vm = require('vm');

function walk(root) {
  const rows = [];
  for (const entry of fs.readdirSync(root, { withFileTypes: true })) {
    const full = path.join(root, entry.name);
    if (entry.isDirectory()) rows.push(...walk(full));
    else if (entry.isFile() && entry.name.toLowerCase().endsWith('.ks')) rows.push(full);
  }
  return rows.sort((a, b) => a.localeCompare(b, 'en'));
}

function main() {
  const [sourceRoot, parserFile, outputFile] = process.argv.slice(2);
  if (!sourceRoot || !parserFile || !outputFile) {
    throw new Error('usage: node parse_tyrano.js <source-root> <kag.parser.js> <tokens.jsonl>');
  }
  const context = {
    console,
    text: '',
    alert: () => {},
    $: {
      trim: value => String(value).trim(),
      replaceAll: (value, search, replacement) => String(value).split(search).join(replacement),
      lang: () => '',
    },
    tyrano: { plugin: { kag: { parser: {} } } },
  };
  vm.createContext(context);
  vm.runInContext(fs.readFileSync(parserFile, 'utf8'), context, { filename: 'bundled-kag.parser.js' });
  const template = context.tyrano.plugin.kag.parser;
  if (typeof template.parseScenario !== 'function' || typeof template.makeTag !== 'function') {
    throw new Error('bundled parser API not found');
  }

  fs.mkdirSync(path.dirname(outputFile), { recursive: true });
  const out = fs.createWriteStream(outputFile, { encoding: 'utf8' });
  const files = walk(sourceRoot);
  let tokenCount = 0;
  let warningCount = 0;
  for (const file of files) {
    const warnings = [];
    const parser = Object.assign({}, template, {
      flag_script: false,
      deep_if: 0,
      kag: { warning: warning => warnings.push(String(warning)) },
    });
    const text = fs.readFileSync(file, 'utf8');
    const result = parser.parseScenario(text);
    const member = path.relative(sourceRoot, file).split(path.sep).join('/');
    result.array_s.forEach((token, index) => {
      const row = {
        member,
        index,
        line0: token.line ?? token.pm?.line ?? null,
        name: token.name,
        pm: token.pm || {},
        val: token.val ?? '',
      };
      out.write(JSON.stringify(row) + '\n');
      tokenCount++;
    });
    if (warnings.length || parser.deep_if !== 0) {
      warningCount += warnings.length + (parser.deep_if !== 0 ? 1 : 0);
      console.error(JSON.stringify({ member, warnings, finalDeepIf: parser.deep_if }));
    }
  }
  out.end();
  out.on('finish', () => {
    console.log(JSON.stringify({ files: files.length, tokens: tokenCount, parserWarnings: warningCount, output: outputFile }));
  });
}

main();
