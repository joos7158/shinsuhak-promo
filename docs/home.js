(()=>{
  const select=document.getElementById('school-name');
  const schools=[...document.querySelectorAll('[data-school]')];
  const terms=[...document.querySelectorAll('.terms button')];
  function displaySchool(name){
    if(!schools.some(s=>s.dataset.school===name))name='가좌고';
    select.value=name;
    schools.forEach(el=>el.hidden=el.dataset.school!==name);
  }
  function shelf(btn){
    terms.forEach(el=>{
      el.setAttribute('aria-pressed',String(btn===el));
      document.getElementById(el.getAttribute('aria-controls')).hidden=el!==btn;
    });
  }
  function savedLink(key,value,anchor){
    const url=new URL(location.href);url.searchParams.set(key,value);url.hash=anchor;
    history.replaceState(null,'',url);
  }
  select.onchange=()=>{
    displaySchool(select.value);savedLink('school',select.value,'schools');
  };
  terms.forEach((btn,i)=>btn.onclick=()=>{shelf(btn);savedLink('term',String(i),'books')});
  function restore(){
    const url=new URL(location.href);
    displaySchool(url.searchParams.get('school'));
    shelf(terms[url.searchParams.get('term')]||terms[0]);
  }
  function openTarget(){
    const target=document.getElementById(location.hash.slice(1));
    if(target?.tagName==='DETAILS')target.open=true;
  }
  restore();openTarget();
  window.addEventListener('pageshow',restore);
  window.addEventListener('hashchange',openTarget);
  document.querySelectorAll('details').forEach(d=>d.addEventListener('toggle',()=>{
    if(!d.open&&location.hash==='#'+d.id)history.replaceState(null,'',location.pathname+location.search);
  }));
})();
