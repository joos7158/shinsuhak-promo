(()=>{
  const bar=document.querySelector('.mast'),toggle=document.getElementById('nav-toggle');
  function menu(on){
    bar.classList.toggle('expanded',on);
    toggle.setAttribute('aria-expanded',String(on));
    toggle.setAttribute('aria-label',on?'메뉴 닫기':'메뉴 열기');
  }
  toggle.addEventListener('click',()=>menu(!bar.classList.contains('expanded')));
  document.addEventListener('click',e=>{if(!bar.contains(e.target)||e.target.closest('a'))menu(false)});
  document.addEventListener('keydown',e=>{
    if(e.key==='Escape'&&bar.classList.contains('expanded')){menu(false);toggle.focus()}
  });
  bar.addEventListener('focusout',e=>{if(e.relatedTarget&&!bar.contains(e.relatedTarget))menu(false)});
  matchMedia('(min-width:881px)').addEventListener('change',()=>menu(false));
  const box=document.getElementById('photo-view'), photo=document.getElementById('big-photo'),nav=document.getElementById('view-nav');
  let items=[],pos=0;
  function paint(n){
    pos=(n+items.length)%items.length;
    const b=items[pos],im=b.querySelector('img');
    photo.alt=im.alt;photo.src=im.src;
    document.getElementById('photo-caption').textContent=b.dataset.caption||im.alt;
    nav.hidden=items.length<2;
    nav.querySelector('span').textContent=(pos+1)+' / '+items.length;
  }
  document.addEventListener('click',e=>{
    const b=e.target.closest('button[data-gallery]');
    if(!b)return;
    items=Array.from(document.querySelectorAll('button[data-gallery]')).filter(v=>v.dataset.gallery===b.dataset.gallery&&v.getClientRects().length);
    paint(items.indexOf(b));box.showModal();
  });
  box.querySelector('.close-view').onclick=()=>box.close();
  box.onclick=e=>{
    const r=box.getBoundingClientRect();
    if(e.target===box&&(e.clientX<r.left||e.clientY<r.top||e.clientX>r.right||e.clientY>r.bottom))box.close();
  };
  document.getElementById('prev-photo').onclick=()=>paint(pos-1);
  document.getElementById('next-photo').onclick=()=>paint(pos+1);
  box.onkeydown=e=>{if(e.key==='ArrowLeft')paint(pos-1);if(e.key==='ArrowRight')paint(pos+1)};
  let start;
  photo.addEventListener('touchstart',e=>{start=e.touches.length===1?e.touches[0].clientX:null},{passive:true});
  photo.addEventListener('touchend',e=>{if(start!=null){const dx=e.changedTouches[0].clientX-start;if(Math.abs(dx)>70)paint(pos+(dx>0?-1:1));start=null}},{passive:true});
})();
