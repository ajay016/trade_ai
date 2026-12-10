document.addEventListener('submit',async event=>{
  const form=event.target;if(!form.matches('[data-billing-form]'))return;
  event.preventDefault();if(form.dataset.busy)return;
  if(form.dataset.confirm&&!window.confirm(form.dataset.confirm))return;
  form.dataset.busy='1';form.setAttribute('aria-busy','true');
  const button=form.querySelector('button[type=submit]');if(button)button.disabled=true;
  const editor=form.closest('.panel-edit-dialog');
  const list=form.closest('.access-list');
  const feedback=list?.querySelector('.access-feedback')||editor?.querySelector('[data-edit-feedback]')||document.querySelector('[data-billing-feedback]');
  if(list) form.before(feedback);
  feedback.setAttribute('role','status');feedback.textContent='Saving…';
  try{
    const response=await fetch(form.getAttribute('action')||location.href,{method:'POST',body:new FormData(form),headers:{'X-Requested-With':'XMLHttpRequest'},credentials:'same-origin'});
    if(response.redirected)throw new Error('Your session has expired. Sign in again before retrying.');
    if(!(response.headers.get('Content-Type')||'').includes('application/json'))throw new Error('The server could not confirm this change. Refresh to check its status before retrying.');
    const data=await response.json();
    const page=new DOMParser().parseFromString(data.html,'text/html');
    const updated=page.querySelector('[data-billing-workspace]');
    if(!updated)throw new Error('The response could not be displayed. Refresh to check whether the change was saved.');
    if(list){
      if(!response.ok)throw new Error(updated.querySelector('.access-feedback [role=alert]')?.textContent||'The list could not be updated.');
      const replacement=updated.querySelector('#'+list.id);
      const controls=updated.querySelector('#access-controls');
      window.jQuery?.(list).find('.select2-hidden-accessible').select2('destroy');
      list.replaceWith(replacement);
      document.querySelector('#access-controls').replaceWith(controls);
      window.initializePanelSelects?.(replacement);
      const notice=replacement.querySelector('.access-feedback');
      if(form.elements.action.value==='remove')replacement.querySelector('.access-members h3').after(notice);
      notice.setAttribute('role','status');
      notice.textContent=data.message;
      notice.focus({preventScroll:true});
      return;
    }
    if(editor && !response.ok){
      const errors=Array.from(updated.querySelectorAll('.errorlist,.error')).map(node=>node.textContent.trim()).filter(Boolean);
      throw new Error(errors.join(' ')||data.message||'Check the values and try again.');
    }
    if (response.ok) updated.querySelectorAll('details[data-edit-modal][open]').forEach(details => details.open = false);
    document.querySelector('[data-billing-workspace]').replaceWith(updated);
    window.initializePanelSelects?.(updated);
    updated.dispatchEvent(new Event('billing-workspace-updated', {bubbles:true}));

    const notice=updated.querySelector('[data-billing-feedback]');
    notice.textContent=data.message||(response.ok?'Saved.':'Please correct the highlighted fields.');
    notice.setAttribute('role',response.ok?'status':'alert');
    if(editor){notice.tabIndex=-1;notice.focus();}
    if(updated.querySelector('.policy-form')){
      notice.tabIndex=-1;
      notice.focus();
    }
  }catch(error){feedback.textContent=error.message||'Could not confirm the result. Refresh before retrying.';feedback.setAttribute('role','alert');}
  finally{delete form.dataset.busy;form.removeAttribute('aria-busy');if(button)button.disabled=false;}
});

document.addEventListener('click', event => {
  if (event.target.closest('[data-print-invoice]')) window.print();
});
