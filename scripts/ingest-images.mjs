#!/usr/bin/env node
/**
 * Local AI-image ingestion pipeline for SentenceBuster (KlingAI, X, Muse, or any local drop).
 *
 * Drop raw images into:
 *   _image-incoming/<slug>/
 *
 * Run:
 *   node scripts/ingest-images.mjs                    # optimize all slug folders to WebP
 *   node scripts/ingest-images.mjs --slug my-post     # process one slug
 *   node scripts/ingest-images.mjs --bw               # bake high-contrast monochrome xerox look into the WebP
 *   node scripts/ingest-images.mjs --keep             # keep originals in place
 */

import fs from 'node:fs/promises';
import path from 'node:path';
import sharp from 'sharp';

const ROOT = path.resolve(import.meta.dirname, '..');
const INCOMING = path.join(ROOT, '_image-incoming');
const PROCESSED = path.join(INCOMING, '_processed');
const PUBLIC_IMAGES = path.join(ROOT, 'public', 'images');
const SUPPORTED = new Set(['.png', '.jpg', '.jpeg', '.webp', '.avif', '.gif', '.tiff']);

const args = process.argv.slice(2);
const slugIdx = args.indexOf('--slug');
const targetSlug = slugIdx !== -1 ? args[slugIdx + 1] : null;
const keepOriginals = args.includes('--keep');
const bakeBw = args.includes('--bw');

function toSeoSlug(filename) {
  const base = path.parse(filename).name;
  return (
    base
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, '-')
      .replace(/^-+|-+$/g, '') || 'image'
  );
}

async function processFolder(slug) {
  const srcDir = path.join(INCOMING, slug);
  const entries = await fs.readdir(srcDir, { withFileTypes: true });
  const files = entries.filter(
    (e) => e.isFile() && SUPPORTED.has(path.extname(e.name).toLowerCase()),
  );
  if (files.length === 0) return [];

  const outDir = path.join(PUBLIC_IMAGES, slug);
  await fs.mkdir(outDir, { recursive: true });
  if (!keepOriginals) {
    await fs.mkdir(path.join(PROCESSED, slug), { recursive: true });
  }

  const results = [];
  for (const file of files) {
    const srcPath = path.join(srcDir, file.name);
    const outName = `${toSeoSlug(file.name)}.webp`;
    const outPath = path.join(outDir, outName);

    let pipeline = sharp(srcPath).rotate().resize({ width: 1400, withoutEnlargement: true });
    if (bakeBw) {
      pipeline = pipeline.grayscale().linear(1.22, -18);
    }

    const info = await pipeline.webp({ quality: 80 }).toFile(outPath);
    const webPath = `/images/${slug}/${outName}`;
    results.push({
      source: file.name,
      webPath,
      width: info.width,
      height: info.height,
      kb: Math.round(info.size / 1024),
    });

    if (!keepOriginals) {
      await fs.rename(srcPath, path.join(PROCESSED, slug, file.name));
    }
  }
  return results;
}

async function main() {
  try {
    await fs.access(INCOMING);
  } catch {
    console.log('No _image-incoming/ directory found. Drop AI images into _image-incoming/<slug>/ first.');
    return;
  }

  const dirs = targetSlug
    ? [targetSlug]
    : (await fs.readdir(INCOMING, { withFileTypes: true }))
        .filter((d) => d.isDirectory() && !d.name.startsWith('_'))
        .map((d) => d.name);

  if (dirs.length === 0) {
    console.log('Drop AI images into _image-incoming/<post-slug>/ and re-run.');
    return;
  }

  for (const slug of dirs) {
    const res = await processFolder(slug);
    if (res.length === 0) continue;
    console.log(`\n=== ${slug} (${res.length} optimized${bakeBw ? ' [xerox B&W]' : ''}) ===`);
    for (const r of res) {
      console.log(`  ${r.source} -> ${r.webPath} (${r.width}x${r.height}, ${r.kb} KB)`);
    }
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
