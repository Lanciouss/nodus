const { createHash } = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');

const originalHash = 'caa3f2c8b45dfe1e91db22ae10743af68de8d96f26515132bb52485ec0f037fa';
const original = "const decodeComponent = require('decode-uri-component');";
const patched = "const { default: decodeComponent } = require('decode-uri-component');";

function patchQueryString(source) {
  const unpatched = source.replace(patched, original);
  if (createHash('sha256').update(unpatched).digest('hex') !== originalHash) {
    throw new Error('query-string changed; review its decoder compatibility before building.');
  }
  return unpatched.replace(original, patched);
}

if (require.main === module) {
  const entry = require.resolve('query-string');
  const metadata = JSON.parse(fs.readFileSync(path.join(path.dirname(entry), 'package.json'), 'utf8'));
  if (metadata.version !== '7.1.3') throw new Error('Review the query-string compatibility patch for this version.');
  const decoder = require.resolve('decode-uri-component', { paths: [path.dirname(entry)] });
  const decoderMetadata = JSON.parse(fs.readFileSync(path.join(path.dirname(decoder), 'package.json'), 'utf8'));
  if (decoderMetadata.version !== '0.5.0') throw new Error('Review the compatibility patch for this decoder version.');
  // query-string 7 expects a callable CommonJS export; the patched decoder is ESM.
  const source = fs.readFileSync(entry, 'utf8');
  const result = patchQueryString(source);
  if (result !== source) fs.writeFileSync(entry, result);
}

module.exports = { patchQueryString };
