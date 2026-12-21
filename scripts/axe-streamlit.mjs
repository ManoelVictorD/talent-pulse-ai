// Gate axe executável do dashboard Streamlit (ESP-16, 2026-12-21).
//
// Sobe a UI de verdade num Chromium headless (playwright-core), espera
// o dashboard renderizar (h1 + filtros da sidebar), injeta o axe-core
// pinado em tools-axe/ e REPROVA (exit 1) com qualquer violação
// critical/serious. Não é menção documental: é a ferramenta rodando
// sobre o DOM renderizado, no CI (job axe-streamlit) e localmente.
//
// Uso:
//   python scripts/fixture_axe.py
//   streamlit run dashboard_app.py --server.headless true --server.port 8511 &
//   npm ci --ignore-scripts --prefix tools-axe
//   CHROME_PATH=/caminho/do/chrome node scripts/axe-streamlit.mjs [url]
//
// Sem CHROME_PATH usa o Chromium do playwright-core, se instalado; no
// runner do GitHub o google-chrome pré-instalado é passado via env.
import { createRequire } from "node:module";
import { join } from "node:path";

const require = createRequire(join(process.cwd(), "tools-axe", "package.json"));
const { chromium } = require("playwright-core");
const axePath = require.resolve("axe-core/axe.min.js");

const url = process.argv[2] || "http://127.0.0.1:8511/";
const executablePath = process.env.CHROME_PATH || undefined;

const browser = await chromium.launch({
  executablePath,
  args: ["--no-sandbox", "--disable-gpu"],
});
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await page.goto(url, { waitUntil: "domcontentloaded", timeout: 60000 });
  // Dashboard renderizado de verdade: título e filtros presentes.
  await page.waitForSelector("h1", { timeout: 60000 });
  await page.waitForFunction(
    () => document.body.innerText.includes("Configurações de Análise"),
    null,
    { timeout: 60000 },
  );
  await page.waitForTimeout(2000);
  await page.addScriptTag({ path: axePath });
  const resultado = await page.evaluate(async () => {
    return await window.axe.run(document, {
      resultTypes: ["violations"],
    });
  });
  const graves = resultado.violations.filter((v) =>
    ["critical", "serious"].includes(v.impact),
  );
  for (const v of resultado.violations) {
    console.log(`axe: ${v.impact} ${v.id} (${v.nodes.length} nós) ${v.help}`);
  }
  if (graves.length) {
    console.error(
      `axe-streamlit: REPROVA com ${graves.length} violação(ões) critical/serious: ` +
        graves.map((v) => v.id).join(", "),
    );
    process.exit(1);
  }
  console.log(
    `axe-streamlit: 0 violações critical/serious no dashboard renderizado ` +
      `(${resultado.violations.length} menores registradas)`,
  );
} finally {
  await browser.close();
}
