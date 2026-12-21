// usage: node pdf_cross_section.js <bundle_dir> <in.html> <out.pdf> <label for the footer, e.g. 'public edition'>
const { chromium } = require('playwright'); const fs = require('fs'); const crypto = require('crypto');
const [,, B, IN, OUT, KIND] = process.argv;
const seal = crypto.createHash('sha256').update(fs.readFileSync(B + '/SHA256SUMS')).digest('hex').slice(0, 8);
const ed = JSON.parse(fs.readFileSync(B + '/manifest.json')).edition;
(async () => {
  const b = await chromium.launch(); const p = await b.newPage();
  await p.goto('file://' + IN, { timeout: 600000 });
  await p.pdf({ path: OUT, format: 'Letter', printBackground: true, displayHeaderFooter: true, timeout: 0,
    headerTemplate: '<div></div>',
    footerTemplate: `<div style="font-size:7pt;color:#7a8591;width:100%;text-align:center;font-family:sans-serif">Draft, not a notice. ${ed} (${KIND}). Seal ${seal}… · page <span class="pageNumber"></span> of <span class="totalPages"></span></div>`,
    margin: { top: '0.6in', bottom: '0.7in', left: '0.6in', right: '0.6in' } });
  await b.close();
})();
