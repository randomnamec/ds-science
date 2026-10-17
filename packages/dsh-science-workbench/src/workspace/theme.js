// Iframes do not inherit the guide's native DSH colors or user-selected font.
// Copy only the presentation tokens, and follow appearance changes in the host.
(()=>{
  function connect(){
    if(parent===window)return;
    try{
      const source=parent.document.body;
      const names=['--dsw-alias-bg-layer-1','--dsw-alias-label-primary','--dsw-alias-label-secondary','--dsw-alias-border-l3','--dsw-alias-interactive-bg-hover','--dsw-alias-bg-module-platform','--dsw-font-family'];
      const sync=()=>{
        const styles=parent.getComputedStyle(source);
        document.body.toggleAttribute('data-ds-dark-theme',source.hasAttribute('data-ds-dark-theme'));
        for(const name of names){
          const value=styles.getPropertyValue(name).trim();
          if(value)document.body.style.setProperty(name,value);
          else document.body.style.removeProperty(name);
        }
      };
      sync();
      new MutationObserver(sync).observe(source,{attributes:true,attributeFilter:['data-ds-dark-theme','style','class']});
    }catch{/* Standalone or cross-origin studios use the guide defaults. */}
  }
  if(document.body)connect();else document.addEventListener('DOMContentLoaded',connect,{once:true});
})();
