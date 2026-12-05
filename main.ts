// main.ts — news-image-20261204 entrypoint.
//
// The page itself is drawn by build.py (Python + Pillow) into entry.png
// (1024x1024). This file only hands that finished image to the grader:
// it copies entry.png into the output directory the grader provides
// through MAKEFUN_OUTPUT_DIR (falling back to /output), creating the
// directory first when it does not exist yet.

import { copyFileSync, existsSync, mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

function handImageToGrader(): void {
  const here = dirname(fileURLToPath(import.meta.url));
  const source = join(here, "entry.png");
  if (!existsSync(source)) {
    throw new Error(
      "entry.png is missing — run build.py first so the page exists.",
    );
  }
  const outDir = process.env.MAKEFUN_OUTPUT_DIR ?? "/output";
  mkdirSync(outDir, { recursive: true });
  copyFileSync(source, join(outDir, "entry.png"));
}

handImageToGrader();
