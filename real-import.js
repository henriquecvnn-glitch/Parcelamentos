/* Importador local dos formatos reais de parcelamentos. Os arquivos nunca saem do navegador. */
(function () {
  const clean = value => String(value ?? '').trim();
  const key = value => clean(value).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '');
  const number = value => {
    if (typeof value === 'number') return value;
    const text = clean(value).replace(/R\$|\s/g, '');
    if (!text) return 0;
    const normalized = text.includes(',') ? text.replace(/\./g, '').replace(',', '.') : text;
    return Number(normalized.replace(/[^0-9.-]/g, '')) || 0;
  };
  const date = value => {
    if (!value) return '';
    if (value instanceof Date && !Number.isNaN(value.getTime())) return value.toISOString().slice(0, 10);
    const text = clean(value);
    const br = text.match(/^(\d{1,2})\/(\d{1,2})\/(\d{4})/);
    if (br) return `${br[3]}-${br[2].padStart(2, '0')}-${br[1].padStart(2, '0')}`;
    const parsed = new Date(text);
    return Number.isNaN(parsed.getTime()) ? '' : parsed.toISOString().slice(0, 10);
  };
  const rows = sheet => XLSX.utils.sheet_to_json(sheet, { header: 1, defval: '', raw: true });
  const headerIndex = (matrix, words) => matrix.findIndex(row => {
    const joined = row.map(key).join('|');
    return words.every(word => joined.includes(key(word)));
  });
  const createBase = () => ({ companies: [], obligations: [], installments: [], audit: [] });
  const addCompany = (out, name, cnpj) => {
    name = clean(name) || 'Empresa não identificada'; cnpj = clean(cnpj);
    const found = out.companies.find(c => (cnpj && c.cnpj === cnpj) || c.name.toLowerCase() === name.toLowerCase());
    if (found) return found;
    const item = { id: `c${out.companies.length + 1}`, name, short: name.replace(/\s+(LTDA|SPE|S\.A\.).*$/i, '').slice(0, 24), cnpj: cnpj || 'Não informado', status: 'Ativa' };
    out.companies.push(item); return item;
  };
  const addInstallment = (out, company, values) => {
    const numberId = clean(values.number) || `IMPORT-${out.installments.length + 1}`;
    let item = out.installments.find(i => i.company === company.id && i.number === numberId);
    if (!item) {
      item = { id: `i${out.installments.length + 1}`, company: company.id, tax: values.tax || 'Parcelamento RFB', authority: values.authority || 'Federal', number: numberId, total: Number(values.total) || 0, paidCount: 0, balance: number(values.balance), nextDue: values.nextDue || '', status: 'Ativo' };
      out.installments.push(item);
    } else {
      item.total = Math.max(item.total, Number(values.total) || 0); item.balance = Math.max(item.balance, number(values.balance));
    }
    return item;
  };
  const addObligation = (out, values) => {
    const duplicate = out.obligations.find(o => o.company === values.company && o.tax === values.tax && o.due === values.due && Math.abs(o.value - values.value) < 0.01);
    if (duplicate) return duplicate;
    const paid = number(values.paid);
    const value = number(values.value);
    const item = { id: `o${out.obligations.length + 1}`, company: values.company, tax: values.tax || 'Importado', type: values.type || 'Parcela', authority: values.authority || 'Federal', competence: (values.due || '').slice(0, 7), due: values.due || '', value, paid, paidDate: values.paidDate || '', status: paid >= value && value > 0 ? 'Pago' : values.status || 'A vencer', notes: values.notes || '' };
    out.obligations.push(item); return item;
  };
  const parseSchedule = (out, matrix, company, installment, source) => {
    const h = headerIndex(matrix, ['parcela', 'vencimento']); if (h < 0) return 0;
    const headers = matrix[h].map(key); let count = 0;
    const col = (...names) => names.map(key).map(n => headers.findIndex(hd => hd.includes(n))).find(i => i >= 0);
    const nCol = col('parcela', 'nparcela'), totalCol = col('totalparcelas'), valueCol = col('valorbaseprevisto', 'valor'), dueCol = col('vencimento'), statusCol = col('status'), paidDateCol = col('datapagamento'), paidCol = col('valorpago');
    for (const row of matrix.slice(h + 1)) {
      const n = Number(row[nCol]); if (!n || !row[dueCol]) continue;
      const due = date(row[dueCol]); const value = number(row[valueCol]); const paid = number(row[paidCol]);
      addObligation(out, { company: company.id, tax: `${installment.tax} · parcela ${n}`, type: 'Parcela de parcelamento', authority: installment.authority, due, value, paid, paidDate: date(row[paidDateCol]), status: clean(row[statusCol]), notes: `Importado de ${source}` });
      installment.total = Math.max(installment.total, Number(row[totalCol]) || n); if (paid >= value && value > 0) installment.paidCount += 1; if (!installment.nextDue || due < installment.nextDue) installment.nextDue = due; count++;
    }
    installment.balance = Math.max(0, installment.balance - out.obligations.filter(o => o.company === company.id && o.tax.includes(installment.tax) && o.paid).reduce((s, o) => s + o.paid, 0));
    return count;
  };
  const parseConsolidated = (wb, out) => {
    const sheet = wb.Sheets['Consolidado']; if (!sheet) return { companies: 0, installments: 0, obligations: 0 };
    const matrix = rows(sheet); const h = headerIndex(matrix, ['empresa', 'cnpj', 'parcelamento']); if (h < 0) return { companies: 0, installments: 0, obligations: 0 };
    const headers = matrix[h].map(key); const at = name => headers.findIndex(v => v.includes(key(name)));
    let c = 0, i = 0, o = 0;
    for (const row of matrix.slice(h + 1)) {
      if (!row[0] || key(row[0]) === 'total') continue;
      const company = addCompany(out, row[at('empresa')], row[at('cnpj')]); const inst = addInstallment(out, company, { number: row[at('nparcelamento')], total: row[at('qtdparcelas')], balance: row[at('dividaconsolidada')], tax: 'Parcelamento RFB', authority: 'Federal' });
      c++; i++; const detail = wb.Sheets[row[at('aba')]]; if (detail) { const parsed = parseSchedule(out, rows(detail), company, inst, wb.SheetNames[0]); o += parsed; }
    }
    return { companies: c, installments: i, obligations: o };
  };
  const parseSummary = (wb, out) => {
    const sheet = wb.Sheets['Resumo']; if (!sheet) return { companies: 0, installments: 0, obligations: 0 };
    const matrix = rows(sheet); const h = headerIndex(matrix, ['codigo', 'empresa', 'cnpj']); if (h < 0) return { companies: 0, installments: 0, obligations: 0 };
    const headers = matrix[h].map(key); const at = name => headers.findIndex(v => v.includes(key(name))); let c = 0, i = 0, o = 0;
    for (const row of matrix.slice(h + 1)) {
      if (!row[at('empresa')]) continue;
      const company = addCompany(out, row[at('empresa')], row[at('cnpj')]); const parcelText = clean(row[at('parcelamento')]); const match = parcelText.match(/(\d+)\s*x/i); const inst = addInstallment(out, company, { number: parcelText || `À vista · ${row[at('codigo')]}`, total: match ? Number(match[1]) : 0, balance: 0, tax: 'Parcelamento RFB', authority: 'Federal' });
      c++; i++; const detail = wb.Sheets[wb.SheetNames.find(name => key(name).includes(key(clean(row[at('empresa')]).split(' ')[0])) && name !== 'Resumo')]; if (detail) o += parseSchedule(out, rows(detail), company, inst, 'Resumo 23.11');
    }
    return { companies: c, installments: i, obligations: o };
  };
  const parsePayments = (wb, out) => {
    const sheet = wb.Sheets['Processos']; if (!sheet) return { companies: 0, installments: 0, obligations: 0 };
    const matrix = rows(sheet); const h = 2; const headers = matrix[h].map(key); const at = name => headers.findIndex(v => v.includes(key(name)));
    const companyCol = at('descempresa'), taxCol = at('tipodeimposto'), dueCol = at('vencimento'), valueCol = at('val pagar') >= 0 ? at('val pagar') : at('valorapagar'), installmentValueCol = at('valorparcela'), supplierCol = at('fornecedor'), docCol = at('doc fiscal'); let o = 0, companies = new Set();
    for (const row of matrix.slice(h + 1)) { const name = row[companyCol]; const due = date(row[dueCol]); const value = number(row[valueCol] || row[installmentValueCol]); if (!name || !due || !value) continue; const company = addCompany(out, name, ''); companies.add(company.id); addObligation(out, { company: company.id, tax: clean(row[taxCol]) || 'Imposto', type: 'Pagamento fiscal', authority: 'Federal', due, value, notes: `Fornecedor: ${clean(row[supplierCol])}${row[docCol] ? ` · Documento: ${row[docCol]}` : ''}` }); o++; }
    return { companies: companies.size, installments: 0, obligations: o };
  };
  const parseWorkbook = (file, out) => new Promise((resolve, reject) => { const reader = new FileReader(); reader.onload = () => { try { const wb = XLSX.read(reader.result, { type: 'array', cellDates: true }); const a = parseConsolidated(wb, out), b = parseSummary(wb, out), c = parsePayments(wb, out); const result = { file: file.name, sheets: wb.SheetNames.length, companies: a.companies + b.companies + c.companies, installments: a.installments + b.installments + c.installments, obligations: a.obligations + b.obligations + c.obligations }; resolve(result); } catch (error) { reject(error); } }; reader.onerror = reject; reader.readAsArrayBuffer(file); });
  async function importFile(event) {
    event.preventDefault(); const files = [...(el('#import-file')?.files || [])]; if (!files.length) return;
    const imported = createBase(); const results = []; for (const file of files) results.push(await parseWorkbook(file, imported));
    const summary = results.map(r => `<li>${esc(r.file)}: ${r.companies} empresas, ${r.installments} parcelamentos e ${r.obligations} registros</li>`).join('');
    openModal('PRÉVIA DA IMPORTAÇÃO', 'Dados encontrados', `<p class="muted">Os dados serão salvos somente neste navegador. Confira a leitura antes de substituir os dados de exemplo.</p><ul style="line-height:1.8">${summary}</ul><p class="muted"><b>${imported.companies.length}</b> empresas · <b>${imported.installments.length}</b> parcelamentos · <b>${imported.obligations.length}</b> obrigações</p><div class="form-actions"><button type="button" class="btn-secondary" data-close-modal>Cancelar</button><button id="confirm-real-import" class="btn-primary">Usar dados reais localmente</button></div>`);
    el('#confirm-real-import').onclick = () => { window.__fiscalflow.setData(imported); el('#modal').classList.add('hidden'); showToast('Dados reais importados localmente'); };
  }
  window.importFile = importFile;
  document.addEventListener('click', event => { if (event.target.closest('[data-action="import"]')) setTimeout(() => { const input = el('#import-file'); if (input) { input.multiple = true; input.accept = '.xlsx,.xls,.csv'; } }, 0); });
})();

