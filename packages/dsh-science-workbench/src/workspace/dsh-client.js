// DSH's documented Client bundle protocol; React is supplied by the host.
window.__ModuleLoader__.load({
  id: 'dsh-science-workbench',
  factory(require) {
    const { createElement } = require('react');
    const provider='dsh-science-workbench',kind='science-workspace';
    function Workspace({scienceSessionId}) {
      return createElement('iframe',{
        title:'Science · 服务器文件与终端',
        src:'/science?session='+encodeURIComponent(scienceSessionId)+'&dock=1',
        style:{display:'block',width:'100%',height:'100%',minHeight:0,border:0},
      });
    }
    function OpenWorkspace({openScience}) {
      return createElement('button',{type:'button',onClick:openScience,title:'打开服务器目录、文件预览与终端',
        style:{font:'inherit',fontSize:12,color:'inherit',background:'transparent',border:'1px solid currentColor',borderRadius:6,padding:'4px 9px',cursor:'pointer'}},'服务器');
    }
    return {
      inject:['slots','sidebarRight','sidebarRightTabs'],
      apply(ctx) {
        ctx.effect(()=>ctx.sidebarRightTabs.register({id:provider,kind,multiple:false,priority:'extension',
          title:()=> 'Science · 文件与终端',guide:[{id:'science-server',order:25,title:()=> 'Science · 服务器',
            description:()=> '目录浏览、文件预览、SSH 与 Colab 终端'}]}),'science-workspace.tab');
        ctx.effect(()=>ctx.slots.inject('sidebar.right.pane.tab',()=>ctx.slots.register({
          name:'sidebar.right.pane.tab',key:provider,inject:sessionId=>({scienceSessionId:sessionId}),
        },Workspace)),'science-workspace.body');
        ctx.effect(()=>ctx.slots.inject('conversation.session.header.actions',()=>ctx.slots.register({
          name:'conversation.session.header.actions',id:'science-workspace-open',
          inject:sessionId=>({openScience:()=>ctx.sidebarRight.openTabIn(sessionId,kind)}),
        },OpenWorkspace)),'science-workspace.header');
      },
    };
  },
});
