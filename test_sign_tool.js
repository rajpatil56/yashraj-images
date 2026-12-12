const { chromium } = require('playwright-core');
const path = require('path');
const fs = require('fs');

async function test() {
  const browser = await chromium.launch({
    executablePath: 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
    headless: true
  });
  const page = await browser.newPage();
  
  const consoleMessages = [];
  const errors = [];
  page.on('console', msg => consoleMessages.push(`[${msg.type()}] ${msg.text()}`));
  page.on('pageerror', err => errors.push(err.message));

  console.log('Navigating to http://localhost:8000/sign-pdf.html...');
  await page.goto('http://localhost:8000/sign-pdf.html', { waitUntil: 'networkidle' });

  // 1. Upload PDF
  const testPdf = path.resolve('test_pdf2_cn_assignment.pdf');
  const fileInput = await page.$('#fileInput');
  await fileInput.setInputFiles(testPdf);
  await page.waitForTimeout(1000);

  const uploaderDisplay = await page.$eval('#uploaderView', el => getComputedStyle(el).display);
  const workspaceDisplay = await page.$eval('#workspaceView', el => getComputedStyle(el).display);
  console.log(`uploaderView: ${uploaderDisplay}, workspaceView: ${workspaceDisplay}`);

  // 2. Test Drawing on SigPad
  console.log('Testing drawing on signature pad with pointer events...');
  const pad = await page.$('#sigPad');
  const padBox = await pad.boundingBox();
  await page.mouse.move(padBox.x + 20, padBox.y + 40);
  await page.mouse.down();
  await page.mouse.move(padBox.x + 60, padBox.y + 20);
  await page.mouse.move(padBox.x + 100, padBox.y + 60);
  await page.mouse.move(padBox.x + 140, padBox.y + 30);
  await page.mouse.up();
  await page.waitForTimeout(500);

  // 3. Test radio selection for "All Pages"
  console.log('Selecting "All Pages" radio option...');
  await page.click('input[name="sigPagesMode"][value="all"]');

  // 4. Test position preset
  console.log('Clicking "Bottom-Right" position preset...');
  await page.click('button[data-pos="bottom-right"]');

  // 5. Click process button
  console.log('Clicking processTaskBtn (Sign & Download)...');
  const processBtn = await page.$('#processTaskBtn');
  await processBtn.click();
  await page.waitForTimeout(6000);

  const successDisplay = await page.$eval('#successScreen', el => getComputedStyle(el).display);
  console.log(`successScreen display: ${successDisplay}`);

  if (errors.length) {
    console.log('Page Errors:', errors);
  }
  
  const dlHref = await page.$eval('#downloadResultBtn', el => el.href);
  console.log('Download result link:', dlHref ? dlHref.substring(0, 45) + '...' : 'NONE');

  await browser.close();
  console.log('--- SIGN PDF TOOL VERIFICATION COMPLETE ---');
}

test().catch(e => console.error(e));
