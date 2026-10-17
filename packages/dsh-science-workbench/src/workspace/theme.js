// Share only presentation tokens with embedded workbench pages.
(()=>{
  const names=['--dsw-alias-bg-layer-1','--dsw-alias-label-primary','--dsw-alias-label-secondary','--dsw-alias-border-l3','--dsw-alias-interactive-bg-hover','--dsw-alias-bg-module-platform','--dsw-font-family'];
  function apply(dark,values){
    document.body.toggleAttribute('data-ds-dark-theme',dark);
    for(const name of names){
      const value=values[name];
      if(typeof value==='string'&&value.trim())document.body.style.setProperty(name,value);
      else document.body.style.removeProperty(name);
    }
  }
  function connect(){
    if(parent===window)return;
    try{
      const source=parent.document.body;
      const sync=()=>{const styles=parent.getComputedStyle(source);apply(source.hasAttribute('data-ds-dark-theme'),Object.fromEntries(names.map(name=>[name,styles.getPropertyValue(name).trim()])));};
      sync();new MutationObserver(sync).observe(source,{attributes:true,attributeFilter:['data-ds-dark-theme','style','class']});
    }catch{
      // The local plotting server uses a different port from DSH.
      let origin;try{origin=new URL(document.referrer).origin;}catch{return;}
      if(!/^https?:\/\/(127\.0\.0\.1|localhost)(:\d+)?$/.test(origin))return;
      window.addEventListener('message',event=>{
        if(event.source===parent&&event.origin===origin&&event.data?.type==='science-guide-theme')apply(event.data.dark===true,event.data.values??{});
      });
      parent.postMessage({type:'science-guide-theme-request'},origin);
    }
  }
  if(document.body)connect();else document.addEventListener('DOMContentLoaded',connect,{once:true});
})();
