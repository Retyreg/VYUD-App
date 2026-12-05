const { compile } = require('svelte/compiler');
const fs = require('fs');
const code = fs.readFileSync('src/routes/billing/+page.svelte', 'utf-8');
try {
  const result = compile(code, { filename: 'billing.svelte' });
  console.log('SUCCESS');
} catch(e) {
  console.log('ERROR:', e.message);
  console.log('Line:', e.start.line, 'Column:', e.start.column);
}
