(() => {
  const dialog=document.querySelector('#host-reload-dialog');
  if(!dialog)return;
  const form=dialog.querySelector('form');
  const feedback=form.querySelector('[data-reload-feedback]');
  let busy=false;
  document.querySelectorAll('[data-open-host-reload]').forEach(button=>button.addEventListener('click',()=>{
    form.reset();form.elements.host.value=button.dataset.openHostReload;
    dialog.querySelector('[data-reload-scope]').textContent='Machine: '+button.dataset.hostLabel;
    feedback.textContent='';feedback.className='';feedback.setAttribute('role','status');dialog.showModal();
  }));
  dialog.querySelector('[data-cancel-host-reload]').addEventListener('click',()=>{if(!busy)dialog.close();});
  dialog.addEventListener('cancel',event=>{if(busy)event.preventDefault();});
  form.addEventListener('submit',async event=>{
    event.preventDefault();if(busy)return;
    busy=true;form.querySelectorAll('button').forEach(button=>button.disabled=true);
    feedback.className='notice';feedback.setAttribute('role','status');
    feedback.textContent='Reloading services… Please wait. Account recovery is checked separately.';
    try{
      const response=await fetch(location.pathname,{method:'POST',body:new FormData(form),credentials:'same-origin',headers:{'X-Requested-With':'XMLHttpRequest'}});
      if(response.redirected || !response.headers.get('content-type')?.includes('application/json'))throw new Error('Your session may have expired. Sign in again and check account status before retrying.');
      const result=await response.json();
      if(!response.ok)throw new Error(result.error || 'Reload could not be confirmed. Check account status.');
      const resultPanel=document.querySelector('[data-host-reload-result]');
      resultPanel.className='notice';resultPanel.textContent=result.message;
      dialog.close();
    }catch(error){feedback.className='error';feedback.setAttribute('role','alert');feedback.textContent=error.message || 'Reload could not be confirmed. Check Accounts before retrying.';}
    finally{busy=false;form.querySelectorAll('button').forEach(button=>button.disabled=false);}
  });
})();
