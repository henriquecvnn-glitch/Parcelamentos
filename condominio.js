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
          <button class="btn-secondary" id="condo-backup">Criar backup completo</button>
          <button class="btn-secondary" id="condo-backups">Consultar backups</button>
          <button class="btn-secondary" id="condo-report">Exportar relatório Excel</button>
        </div>
      </section>
      <div class="cards" id="condo-totals"></div><section class="panel" id="condo-guidance" style="padding:18px;margin-top:16px;line-height:1.6" aria-live="polite"></section>
      <section class="panel" style="padding:20px;margin-top:18px">
        <h3>Importação supervisionada</h3>
        <p class="muted" style="margin:9px 0">Arquivos preservados localmente por empreendimento. Planilhas existentes só são substituídas com confirmação e backup. A conciliação de PDFs Barena segue bloqueada até validação.</p>
        <div class="form-grid">
          <div class="field"><label>Tipo de arquivo</label><select id="condo-kind">
            <option value="controle">Planilha Taxa condominial (.xlsx)</option>
            <option value="entregas">Planilha entrega de chaves (.xlsx)</option>
            <option value="boleto">Boleto PDF</option>
          </select></div>
          <div class="field"><label>Arquivo local</label><input id="condo-file" type="file" accept=".xlsx"></div>
        </div>
        <label style="display:flex;gap:10px;align-items:center;margin:12px 0"><input id="condo-replace" type="checkbox"> Substituir planilha existente com backup automático</label>
        <div class="form-actions" style="justify-content:flex-start">
          <button class="btn-primary" id="condo-upload">Adicionar arquivo</button>
          <button class="btn-secondary" id="condo-import">Conciliar PDFs recebidos</button>
        </div>
        <p id="condo-message" class="muted" style="margin-top:10px"></p>
      </section>
      <section class="table-wrap" style="margin-top:18px">
        <div class="table-head"><h3>Competências e acompanhamento</h3><span id="condo-count" class="muted"></span></div>
        <div class="form-grid" style="padding:14px"><div class="field"><label>Pesquisar unidade/competência</label><input id="condo-search" placeholder="Ex.: A117 ou 2026-10"></div>
        <div class="field"><label>Situação</label><select id="condo-status">
          <option value="">Todas</option><option value="attention">Alertas / revisão</option>
          <option value="confirmed">A pagar confirmado</option><option value="pending">A conciliar</option>
          <option value="paid">Quitadas</option><option value="exception">Fora do controle</option></select></div>
          <div class="field"><label>Responsável</label><select id="condo-owner"><option value="">Todos</option>
          <option value="Construtora">Construtora</option><option value="Proprietário">Proprietário</option></select></div></div>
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
    $('#condo-owner').onchange = paint;
    $('#condo-upload').onclick = upload;
    $('#condo-import').onclick = importBills;
    $('#condo-backup').onclick = backup;
    $('#condo-backups').onclick = backups;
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
  if (!current || !$('#condo-totals')) return;
  const t = current.totals;
  const tiles = [
    ['Competências do controle', t.competencias],
    ['A conciliar', brl(t.valor_a_conciliar)],
    ['A pagar confirmado', brl(t.valor_a_pagar_confirmado)],
    ['Quitadas', brl(t.valor_quitado)],
    ['Alertas', t.alertas],
    ['Fora da planilha', t.excecoes]
  ];
  $('#condo-totals').innerHTML=tiles.map(([label,value])=>`<div class="metric-card"><div class="metric-label">${clean(label)}</div><div class="metric-value" style="font-size:clamp(18px,2vw,27px)">${clean(value)}</div></div>`).join('');
  const noBills = t.boletos === 0;
  const missingDelivery = !current.entregas_configuradas;
  $('#condo-guidance').innerHTML = `<b>Conferência dos valores</b><p style="margin:8px 0">O valor <strong>${brl(t.valor_pendente)}</strong> representa competências ainda não encerradas no controle, não um débito exigível ou um saldo a pagar confirmado. <strong>${brl(t.valor_a_pagar_confirmado)}</strong> possui decisão expressa “Em aberto confirmado” e responsabilidade da construtora.</p><p class="muted">${noBills ? 'Nenhum boleto conciliado: os valores precisam de conferência documental. ' : t.boletos+' boletos registrados. '}${missingDelivery ? 'Planilha de entrega das chaves não cadastrada: confira a responsabilidade por unidade. ' : 'Planilha de entrega das chaves cadastrada. '}Dados restritos ao ambiente ${clean(current.environment==='production'?'de produção':'de desenvolvimento')}.</p>`;
  const query=($('#condo-search')?.value||'').toLowerCase();
  const status=$('#condo-status')?.value||'';
  const owner=$('#condo-owner')?.value||'';
  const rows=(current.items||[]).filter(r=>{
    if(query && !(r.unidade+' '+r.competencia+' '+r.alerta+' '+r.responsavel).toLowerCase().includes(query))return false;
    if(owner && r.responsavel!==owner)return false;
    if(status==='paid' && r.status!=='Pago confirmado')return false;
    if(status==='pending' && (r.status==='Pago confirmado'||r.status==='Não devido'||(r.status==='Em aberto confirmado'&&r.responsavel==='Construtora')||r.fora_controle))return false;
    if(status==='confirmed' && !(r.status==='Em aberto confirmado'&&r.responsavel==='Construtora'))return false;
    if(status==='attention' && (!r.alerta||r.alerta==='Quitado'||r.fora_controle))return false;
    if(status==='exception' && !r.fora_controle)return false;
    return true;
  });
  $('#condo-count').textContent=`${rows.length} competências • ${t.boletos} boletos conciliados`;
  $('#condo-rows').innerHTML=rows.slice(0,500).map(r=>{
    const label=r.status==='Pago confirmado'?'Quitado':r.status==='Em aberto confirmado'&&r.responsavel==='Construtora'?'A pagar confirmado':r.status;
    const competence=/^\d{4}-\d{2}$/.test(r.competencia)?r.competencia.slice(5)+'/'+r.competencia.slice(0,4):r.competencia;
    return `<tr><td><b>${clean(r.unidade)}</b></td><td>${clean(competence)}</td><td class="amount">${brl(r.valor)}</td><td>${clean(r.responsavel)}</td><td>${clean(label)}</td><td title="${clean(r.alerta)}">${clean(r.alerta||'—')}</td><td><button class="link-btn" data-condo-decision="${clean(r.unidade)}" data-competencia="${clean(r.competencia)}">Registrar decisão</button></td></tr>`;
  }).join('')||'<tr><td colspan="7">Nenhuma competência neste filtro. Confira a planilha, o período ou a situação.</td></tr>';
  if(rows.length>500)message('Exibindo 500 de '+rows.length+' linhas. Refine os filtros para localizar as demais.');
  else if(!current.configurado)message('Importe a planilha de controle para iniciar a conferência.');
}
async function upload() {
  const kind=$('#condo-kind').value, file=$('#condo-file').files[0];
  if(!file){message('Selecione um arquivo para continuar.');return;}
  const replace=$('#condo-replace').checked;
  if(replace && kind!=='boleto' && !confirm('Substituir a planilha existente? O aplicativo fará backup dos arquivos e do histórico antes da alteração.'))return;
  const fd=new FormData();fd.append('tipo',kind);fd.append('arquivo',file);
  if(replace && kind!=='boleto')fd.append('substituir','sim');
  try {
    const result=await request(`/${selected}/arquivo`,{method:'POST',body:fd});
    message(result.mensagem);
    $('#condo-file').value='';$('#condo-replace').checked=false;
    await refresh();
  } catch(e){message(e.message);}
}
  async function importBills() {
    if(!confirm('Conciliar os boletos recebidos com a planilha? Uma cópia local de backup será gerada.'))return;
    try {const r=await request(`/${selected}/importar`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ano:year})}); message(`${r.novos} novos boletos importados. Relatório: ${r.relatorio}`);await refresh();}
    catch(e){message(e.message);}
  }
async function backup() {
  try{
    const r=await request(`/${selected}/backup`,{method:'POST'});
    message('Backup completo criado: '+r.arquivo);
    const href=`${api}/${selected}/backups/${encodeURIComponent(r.arquivo)}`;
    const a=document.createElement('a');a.href=href;a.download=r.arquivo;a.click();
  }catch(e){message(e.message);}
}
async function backups() {
  try{
    const r=await request(`/${selected}/backups`);
    if(!r.arquivos.length){message('Não há backups salvos para este empreendimento.');return;}
    openModal('BACKUPS LOCAIS','Cópias de segurança',
      `<p class="muted">Os arquivos permanecem neste computador e podem ser baixados para um local seguro.</p>
      <div style="max-height:330px;overflow:auto">${r.arquivos.map(b=>`<div style="display:flex;justify-content:space-between;gap:10px;padding:12px;border-bottom:1px solid #ddd">
      <span>${clean(b.arquivo)} <small>${Math.round(b.bytes/1024)} KB</small></span>
      <a href="${api}/${selected}/backups/${encodeURIComponent(b.arquivo)}" download>Baixar ZIP</a></div>`).join('')}</div>`);
  }catch(e){message(e.message);}
}


async function decision(unidade,competencia) {
  if(typeof openModal!=='function'){message('Janela de registro indisponível.');return;}
  const row=(current?.items||[]).find(r=>r.unidade===unidade&&r.competencia===competencia);
  if(!row){message('Competência não localizada. Atualize a tela.');return;}
  openModal('DECISÃO CONDOMINIAL',`${unidade} — ${competencia}`,
    `<form id="condo-decision-form"><p class="muted">Valor da planilha: ${brl(row.valor)} • Responsável: ${clean(row.responsavel)}</p>
    <div class="field"><label>Situação</label><select id="condo-decision-status" required>
    <option value="Revisar">Revisar / solicitar evidência</option>
    <option value="Em aberto confirmado">Em aberto confirmado</option>
    <option value="Pago confirmado">Pago confirmado</option>
    <option value="Não devido">Não devido</option>
    <option value="Boleto recebido">Boleto recebido</option></select></div>
    <div class="field"><label>Evidência / justificativa</label><textarea id="condo-decision-note" required rows="4" placeholder="Referência do comprovante, data, conferência ou motivo da decisão"></textarea></div>
    <p class="muted">O histórico será registrado e um backup local será criado antes da decisão. Uma marcação “PAGO” na planilha não comprova a quitação desta competência.</p>
    <div class="form-actions"><button type="button" class="btn-secondary" data-close-modal>Cancelar</button><button class="btn-primary">Salvar decisão</button></div></form>`);
  $('#condo-decision-form').onsubmit=async e=>{
    e.preventDefault();
    const status=$('#condo-decision-status').value, justificativa=$('#condo-decision-note').value.trim();
    if(status==='Pago confirmado' && justificativa.length<8){message('Descreva a evidência do pagamento.');return;}
    try{
      await request(`/${selected}/decisao`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({unidade,competencia,status,justificativa})});
      $('#modal').classList.add('hidden');message('Decisão registrada com rastreabilidade e backup.');await refresh();
    }catch(e){alert(e.message);}
  };
}
  const oldRender=render;
  render=function(){if(currentView==='condominios')return layout();return oldRender();};
})();
