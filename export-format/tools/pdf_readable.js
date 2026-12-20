// usage: node pdfauto.js <bundle_dir> <in.html> <out.pdf>  (footer seal read from the bundle itself)
const { chromium } = require('playwright'); const fs = require('fs'); const crypto = require('crypto');
const [,, B, IN, OUT] = process.argv;
const seal = crypto.createHash('sha256').update(fs.readFileSync(B + '/SHA256SUMS')).digest('hex').slice(0, 8);
const st = (JSON.parse(fs.readFileSync(B + '/manifest.json')).scope || {}).state || 'WA';
(async () => {
  const b = await chromium.launch(); const p = await b.newPage();
  await p.goto('file://' + IN);
  await p.pdf({ path: OUT, format: 'Letter', printBackground: true, displayHeaderFooter: true,
    headerTemplate: '<div></div>',
    footerTemplate: `<div style="font-size:7pt;color:#7a8591;width:100%;text-align:center;font-family:sans-serif">Draft, not a notice. ${st} nursing homes, CMS Nov 2026. Seal ${seal}… · page <span class="pageNumber"></span> of <span class="totalPages"></span></div>`,
    margin: { top: '0.6in', bottom: '0.7in', left: '0.6in', right: '0.6in' } });
  await b.close();
})();
