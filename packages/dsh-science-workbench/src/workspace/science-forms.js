// Renew the form token on a user's submit without replaying a failed POST.
export function installScienceForms({document,fetch}) {
  const session=document.body.dataset.scienceSession;
  if(!session)return;
  const pending=new WeakSet(),ready=new WeakSet(),submitted=new WeakSet();
  for(const form of document.querySelectorAll('form[method="post"]')) {
    const input=form.querySelector('input[name="csrf"]');
    if(!input)continue;
    let notice;
    form.addEventListener('submit',async event=>{
      if(ready.delete(form)){submitted.add(form);return;}
      event.preventDefault();
      if(pending.has(form))return;
      pending.add(form);
      const buttons=[...form.querySelectorAll('button[type="submit"],button:not([type])')];
      const disabled=buttons.map(button=>button.disabled);
      buttons.forEach(button=>{button.disabled=true;});
      if(notice)notice.textContent='';
      try {
        const response=await fetch('/science?'+new URLSearchParams({session,csrf:'1'}),{credentials:'same-origin',cache:'no-store',signal:AbortSignal.timeout(15000)});
        if(!response.ok)throw Error('TOKEN_REFRESH_FAILED');
        const value=await response.json();
        if(!/^[a-f0-9]{48}$/.test(value.csrf))throw Error('TOKEN_REFRESH_INVALID');
        input.value=value.csrf;
        buttons.forEach((button,i)=>{button.disabled=disabled[i];});
        ready.add(form);
        form.requestSubmit(event.submitter??undefined);
        // Constraint validation can prevent requestSubmit from emitting submit.
        ready.delete(form);
      } catch {
        notice??=document.createElement('p');
        notice.setAttribute('role','alert');
        notice.textContent='页面校验刷新失败，选择尚未保存。请刷新页面后重新保存。';
        form.append(notice);
      } finally {
        if(!submitted.has(form))pending.delete(form);
        buttons.forEach((button,i)=>{button.disabled=submitted.has(form)||disabled[i];});
      }
    });
  }
}

if(typeof document!=='undefined')installScienceForms({document,fetch:globalThis.fetch.bind(globalThis)});
