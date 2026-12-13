/* FiscalFlow Condomínios: supervised integration with the original condominium engine.
   No real data is embedded in this script. */
(() => {
  let selected = 'livus-oriente', year = new Date().getFullYear(), current = null;
  const api = '/api/condominios';
  const $ = s => document.querySelector(s);
  const clean = value => String(value ?? '').replace(/[&<>"']/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
  const brl = value => new Intl.NumberFormat('pt-BR', {style:'currency',currency:'BRL'}).format(Number(value)||0);

  async function request(path, options = {}) {
    const response = await fetch(api + path, {cache:'no-store', ...options});
    const type = response.headers.get('content-type') || '';
    const data = type.includes('json') ? await response.json() : {};
    if (!response.ok) throw new Error(data.error || 'Falha na operação');
    return data;
  }

  function layout() {
    const title = $('#page-title'); if (title) title.textContent = 'Gestão de condomínios';
    $('#app').innerHTML = `
      <div class="page-intro"><div><h2>Gestão de condomínios</h2><p>Controle por unidade, competência e responsabilidade. Despesas condominiais não são tributos.</p></div></div>
      <section class="panel" style="padding:20px;margin-bottom:18px">
        <div class="form-grid">
          <div class="field"><label>Empreendimento</label><select id="condo-company">
            <option value="livus-oriente">Livus Oriente</option><option value="livus-barena">Livus Barena</option>
          </select></div>
          <div class="field"><label>Ano</label><input id="condo-year" type="number" min="2020" max="2100" value="${year}"></div>
        </div>
        <div class="form-actions" style="justify-content:flex-start">
          <button class="btn-secondary" id="condo-refresh">Atualizar</button>
          <button class="btn-secondary" id="condo-backup">Criar backup local</button>
          <button class="btn-secondary" id="condo-report">Exportar relatório Excel</button>
        </div>
      </section>
      <div class="cards" id="condo-totals"></div>
      <section class="panel" style="padding:20px;margin-top:18px">
        <h3>Importação supervisionada</h3>
        <p class="muted" style="margin:9px 0">Os arquivos ficam somente neste computador, separados do banco tributário. O processamento de boletos Barena ainda requer validação do leitor.</p>
        <div class="form-grid">
          <div class="field"><label>Tipo de arquivo</label><select id="condo-kind">
            <option value="controle">Planilha Taxa condominial (.xlsx)</option>
            <option value="entregas">Planilha entrega de chaves (.xlsx)</option>
            <option value="boleto">Boleto PDF</option>
          </select></div>
          <div class="field"><label>Arquivo local</label><input id="condo-file" type="file" accept=".xlsx"></div>
        </div>
        <div class="form-actions" style="justify-content:flex-start">
          <button class="btn-primary" id="condo-upload">Adicionar arquivo</button>
          <button class="btn-secondary" id="condo-import">Conciliar PDFs recebidos</button>
        </div>
        <p id="condo-message" class="muted" style="margin-top:10px"></p>
      </section>
      <section class="table-wrap" style="margin-top:18px">
        <div class="table-head"><h3>Competências e acompanhamento</h3><span id="condo-count" class="muted"></span></div>
        <div class="form-grid" style="padding:14px"><div class="field"><label>Pesquisar unidade/competência</label><input id="condo-search" placeholder="Ex.: A117 ou 2026-10"></div>
        <div class="field"><label>Situação</label><select id="condo-status"><option value="">Todas</option><option value="pending">Pendentes / revisão</option><option value="paid">Quitadas</option><option value="exception">Fora do controle</option></select></div></div>
        <div style="overflow:auto"><table class="data-table"><thead><tr><th>Unidade</th><th>Competência</th><th>Valor</th><th>Responsável</th><th>Status</th><th>Alertas</th><th>Ação</th></tr></thead><tbody id="condo-rows"></tbody></table></div>
      </section>
    `;
    document.querySelectorAll('.nav-item').forEach(b => b.classList.toggle('active', b.dataset.view === 'condominios'));
    $('#condo-company').value = selected;
    $('#condo-company').onchange = e => {selected=e.target.value;refresh()};
    $('#condo-year').onchange = e => {year=Number(e.target.value);refresh()};
    $('#condo-refresh').onclick = refresh;
    $('#condo-kind').onchange = e => {$('#condo-file').accept=e.target.value==='boleto'?'.pdf':'.xlsx';};
    $('#condo-search').oninput = paint;
    $('#condo-status').onchange = paint;
    $('#condo-upload').onclick = upload;
    $('#condo-import').onclick = importBills;
    $('#condo-backup').onclick = backup;
    $('#condo-report').onclick = () => {window.location.href = `${api}/${selected}/relatorio?ano=${year}`;};
    $('#condo-rows').onclick = event => {
      const btn = event.target.closest('[data-condo-decision]');
      if (btn) decision(btn.dataset.condoDecision, btn.dataset.competencia);
    };
    refresh();
  }
  function message(t) {const el = $('#condo-message'); if(el)el.textContent=t;}
  async function refresh() {
    const tbody = $('#condo-rows'); if(tbody)tbody.innerHTML='<tr><td colspan="7">Carregando…</td></tr>';
    try {current = await request(`/${selected}/painel?ano=${year}`); paint(); }
    catch(error) {current=null;message(error.message); if(tbody)tbody.innerHTML='<tr><td colspan="7">Não foi possível carregar o painel.</td></tr>';}
  }
  function paint() {
    if(!current || !$('#condo-totals'))return;
    const t=current.totals;
    $('#condo-totals').innerHTML = [
      ['Competências',t.competencias],
      ['Quitadas',t.quitados],
      ['Valor pendente',brl(t.valor_pendente)],
      ['Exceções',t.excecoes]
    ].map(([label,value]) => `<div class="metric-card"><div class="metric-label">${clean(label)}</div><div class="metric-value" style="font-size:25px">${clean(value)}</div></div>`).join('');
    const query=($('#condo-search')?.value||'').toLowerCase(), status=$('#condo-status')?.value||'';
    const items=(current.items||[]).filter(r => {
      if(query && !(r.unidade+' '+r.competencia+' '+r.alerta).toLowerCase().includes(query))return false;
      if(status==='paid' && r.status!=='Pago confirmado')return false;
      if(status==='pending' && (r.status==='Pago confirmado'||r.status==='Não devido'||r.fora_controle))return false;
      if(status==='exception' && !r.fora_controle)return false;
      return true;
    });
    $('#condo-count').textContent=`${items.length} registros • ${t.boletos} boletos históricos`;
    $('#condo-rows').innerHTML=items.slice(0,500).map(r=>`<tr><td><b>${clean(r.unidade)}</b></td><td>${clean(r.competencia)}</td><td class="amount">${brl(r.valor)}</td><td>${clean(r.responsavel)}</td><td>${clean(r.status==='Pago confirmado'?'Quitado':r.status)}</td><td title="${clean(r.alerta)}">${clean(r.alerta||'—')}</td><td><button class="link-btn" data-condo-decision="${clean(r.unidade)}" data-competencia="${clean(r.competencia)}">Registrar decisão</button></td></tr>`).join('') || '<tr><td colspan="7">Nenhum registro. Importe a planilha de controle ou altere o filtro.</td></tr>';
    if(items.length>500) message('Exibindo somente os primeiros 500 registros. Use os filtros.');
    if(!current.configurado) message('Planilha de controle ainda não cadastrada para este empreendimento.');
  }
  async function upload() {
    const kind=$('#condo-kind').value,file=$('#condo-file').files[0];
    if(!file){message('Selecione um arquivo');return;}
    const fd=new FormData();fd.append('tipo',kind);fd.append('arquivo',file);
    try {const result=await request(`/${selected}/arquivo`, {method:'POST',body:fd});message(result.mensagem);await refresh();}
    catch(e){message(e.message);}
  }
  async function importBills() {
    if(!confirm('Conciliar os boletos recebidos com a planilha? Uma cópia local de backup será gerada.'))return;
    try {const r=await request(`/${selected}/importar`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ano:year})}); message(`${r.novos} novos boletos importados. Relatório: ${r.relatorio}`);await refresh();}
    catch(e){message(e.message);}
  }
  async function backup() {
    try {const r=await request(`/${selected}/backup`,{method:'POST'});message(`${r.mensagem}: ${r.arquivo}`);}
    catch(e){message(e.message);}
  }
  async function decision(unidade,competencia) {
    const choices=['Pago confirmado','Não devido','Em aberto confirmado','Revisar','Boleto recebido'];
    const status=prompt('Situação ('+choices.join(' / ')+')','Revisar');
    if(status===null)return;
    if(!choices.includes(status)){message('Situação não reconhecida');return;}
    const justification=prompt('Evidência/justificativa obrigatória:');
    if(!justification?.trim())return;
    try {await request(`/${selected}/decisao`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({unidade,competencia,status,justificativa:justification})});message('Decisão registrada e auditada');await refresh();}
    catch(e){message(e.message);}
  }
  const oldRender=render;
  render=function(){if(currentView==='condominios')return layout();return oldRender();};
})();
