import fs from 'node:fs';
import path from 'node:path';

const distDir = path.resolve(process.cwd(), 'dist', 'assets');
if (!fs.existsSync(distDir)) {
  console.error(`ERROR: Build output directory not found: ${distDir}`);
  process.exit(1);
}

const forbidden = [
  'WinterSaathiDemo',
  '/auth/mock-login',
  'development_mock_only',
  'demo@example.com',
];

const files = fs.readdirSync(distDir).filter((f) => f.endsWith('.js'));
const hits = [];

for (const file of files) {
  const content = fs.readFileSync(path.join(distDir, file), 'utf8');
  for (const needle of forbidden) {
    if (content.includes(needle)) {
      hits.push({ file, needle });
    }
  }
}

if (hits.length > 0) {
  console.error('ERROR: Production bundle contains forbidden mock-auth/demo strings:');
  for (const h of hits) {
    console.error(`  - ${h.file}: "${h.needle}"`);
  }
  process.exit(1);
}

const swPath = path.resolve(process.cwd(), 'dist', 'sw.js');
if (fs.existsSync(swPath)) {
  const swContent = fs.readFileSync(swPath, 'utf8');
  if (swContent.includes('winter-saathi-api-cache')) {
    console.error('ERROR: Service worker must not cache private API responses (winter-saathi-api-cache).');
    process.exit(1);
  }
}

console.log(`Production bundle security scan PASSED (${files.length} JS chunks scanned; no mock auth or API SW cache).`);

