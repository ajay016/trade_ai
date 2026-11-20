document.addEventListener('submit',async event=>{
  const form=event.target;if(!form.matches('[data-billing-form]'))return;
  event.preventDefault();if(form.dataset.busy)return;
  if(form.dataset.confirm&&!window.confirm(form.dataset.confirm))return;
  form.dataset.busy='1';form.setAttribute('aria-busy','true');
  const button=form.querySelector('button[type=submit]');if(button)button.disabled=true;
  const feedback=document.querySelector('[data-billing-feedback]');feedback.textContent='Saving…';
  try{
    const response=await fetch(form.getAttribute('action')||location.href,{method:'POST',body:new FormData(form),headers:{'X-Requested-With':'XMLHttpRequest'},credentials:'same-origin'});
    if(response.redirected)throw new Error('Your session has expired. Sign in again before retrying.');
    if(!(response.headers.get('Content-Type')||'').includes('application/json'))throw new Error('The server could not confirm this change. Refresh to check its status before retrying.');
    const data=await response.json();
    const page=new DOMParser().parseFromString(data.html,'text/html');
    const updated=page.querySelector('[data-billing-workspace]');
    if(!updated)throw new Error('The response could not be displayed. Refresh to check whether the change was saved.');
    document.querySelector('[data-billing-workspace]').replaceWith(updated);

    const notice=updated.querySelector('[data-billing-feedback]');
    notice.textContent=data.message||(response.ok?'Saved.':'Please correct the highlighted fields.');
    notice.setAttribute('role',response.ok?'status':'alert');
    if(updated.querySelector('.policy-form')){
      notice.tabIndex=-1;
      notice.focus();
    }
  }catch(error){feedback.textContent=error.message||'Could not confirm the result. Refresh before retrying.';feedback.setAttribute('role','alert');}
  finally{delete form.dataset.busy;form.removeAttribute('aria-busy');if(button)button.disabled=false;}
});
