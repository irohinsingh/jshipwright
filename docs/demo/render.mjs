// Draws demo.html to demo.mp4 and demo.gif. In an empty folder: npm i playwright ffmpeg-static
// then, from that folder: node <repo>/docs/demo/render.mjs [seconds for a still, e.g. 3 8 17]
import { createRequire } from "node:module"
import { execFileSync } from "node:child_process"
import { mkdirSync, rmSync } from "node:fs"
import { fileURLToPath } from "node:url"
import path from "node:path"

const need = createRequire(path.join(process.cwd(), "x.js"))
const { chromium } = need("playwright"), ffmpeg = need("ffmpeg-static")
const here = path.dirname(fileURLToPath(import.meta.url)), out = path.dirname(here)
const FPS = 20, frames = path.resolve("frames"), stills = process.argv.slice(2).map(Number)

const browser = await chromium.launch()
const open = async () => {
  const page = await browser.newPage({ viewport: { width: 1280, height: 720 } })
  await page.goto("file://" + path.join(here, "demo.html") + "#frames")
  return page
}
if (stills.length) {
  const page = await open()
  for (const t of stills) {
    await page.evaluate((t) => render(t), t)
    await page.screenshot({ path: `still-${t}.png` })
  }
} else {
  rmSync(frames, { recursive: true, force: true })
  mkdirSync(frames)
  const total = Math.round((await (await open()).evaluate(() => DURATION)) * FPS)
  let next = 0
  await Promise.all([1, 2, 3, 4].map(async () => {
    const page = await open()
    for (let i = next++; i < total; i = next++) {
      await page.evaluate((t) => render(t), i / FPS)
      await page.screenshot({ path: path.join(frames, String(i).padStart(5, "0") + ".png") })
    }
  }))
  const input = ["-y", "-loglevel", "error", "-framerate", String(FPS), "-i", path.join(frames, "%05d.png")]
  execFileSync(ffmpeg, [...input, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-movflags", "+faststart", path.join(out, "demo.mp4")])
  execFileSync(ffmpeg, [...input, "-vf", "fps=10,scale=960:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=64[p];[b][p]paletteuse=dither=none:diff_mode=rectangle", path.join(out, "demo.gif")])
}
await browser.close()
