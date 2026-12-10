(() => {
  let dialog, opener;
  async function load(url, message = '', target = dialog) {
    const response = await fetch(url, {headers:{'X-Requested-With':'XMLHttpRequest'}, cache:'no-store'});
    const section = new DOMParser().parseFromString(await response.text(), 'text/html').querySelector('[data-broker-panel]');
    if (!response.ok || !section) throw new Error('Broker list unavailable. Check your session and try again.');
    if (target === dialog && !dialog?.open) return;
    if (target === dialog) target.replaceChildren(section); else target.replaceWith(section);
    const feedback = section.querySelector('.broker-feedback');
    feedback.textContent = message;
    if (message) feedback.focus();
  }
  document.addEventListener('click', async event => {
    const link = event.target.closest('[data-broker-editor]');
    if (link) {
      event.preventDefault();
      if (dialog?.open) return;
      opener = link; dialog = document.createElement('dialog'); dialog.className='broker-modal';
      dialog.setAttribute('aria-label','Manage brokers');
      document.querySelector('.app').append(dialog);
      dialog.innerHTML='<div class="broker-editor"><header><h2>Manage brokers</h2><button type="button" data-close-brokers aria-label="Close brokers">×</button></header><p role="status">Loading brokers…</p></div>';
      dialog.showModal();
      dialog.addEventListener('close',()=>{dialog.remove();opener?.focus();},{once:true});
      dialog.addEventListener('cancel',e=>{if(dialog.dataset.busy)e.preventDefault();});
      try {await load(link.href);} catch(error) {
        const message=document.createElement('p');message.textContent=error.message;message.setAttribute('role','alert');
        const close=document.createElement('button');close.type='button';close.dataset.closeBrokers='';close.textContent='Close';
        dialog.replaceChildren(message,close);
      }
      return;
    }
    if (event.target.closest('[data-close-brokers]') && !dialog?.dataset.busy) dialog?.close();
    const edit = event.target.closest('[data-edit-broker]');
    if (edit) {
      const panel=edit.closest('[data-broker-panel]');
      const form=panel.querySelector('.broker-save-form');
      const editor=form.closest('dialog.panel-edit-dialog');
      if (editor) {
        editor.previousElementSibling.click();
        editor.querySelector('h2').textContent='Edit broker availability';
        editor.setAttribute('aria-label','Edit broker availability');
        form.elements.broker.readOnly=true;
        editor.addEventListener('close',()=>{
          form.elements.broker.readOnly=false;
          editor.querySelector('h2').textContent='Broker settings';
          editor.setAttribute('aria-label','Add broker');
          edit.focus();
        },{once:true});
      } else if (form.closest('details')) form.closest('details').open=true;
      form.elements.broker.value=edit.dataset.editBroker; form.elements.active.checked=edit.dataset.active==='true';
      form.elements.active.focus(); return;
    }
    const navigation = event.target.closest('.broker-modal .pagination a, .broker-modal th a');
    if (navigation) {
      event.preventDefault();
      const url = new URL(navigation.getAttribute('href'), new URL('/controllers/brokers/', location.origin));
      try {await load(url);} catch(error) {dialog.querySelector('.broker-feedback').textContent=error.message;}
    }
  });
  document.addEventListener('submit', async event => {
    const panel=event.target.closest('[data-broker-panel]'); if(!panel)return;
    const form=event.target; const post=form.method.toLowerCase()==='post';
    if(!post && !dialog?.contains(panel))return;
    event.preventDefault();
    if(panel.dataset.busy)return; panel.dataset.busy='true'; if(dialog?.open)dialog.dataset.busy='true';
    const feedback=form.closest('.panel-edit-dialog')?.querySelector('[data-edit-feedback]') || panel.querySelector('.broker-feedback'); feedback.textContent=post?'Saving broker…':'Searching…';
    const button=form.querySelector('button[type=submit]');button.disabled=true;
    try {
      if(!post) {await load(form.action+'?'+new URLSearchParams(new FormData(form)));return;}
      const response=await fetch(form.action,{method:'POST',body:new FormData(form),headers:{'X-Requested-With':'XMLHttpRequest'}});
      const result=await response.json();if(!response.ok)throw new Error(result.error||'Broker could not be saved.');
      if(dialog?.contains(panel))await load(form.action,result.message);
      else {await load(form.action,result.message,panel);}
    } catch(error) {feedback.setAttribute('role','alert');feedback.textContent=error.message;}
    finally {delete panel.dataset.busy;if(dialog)delete dialog.dataset.busy;button.disabled=false;}
  });
})();
