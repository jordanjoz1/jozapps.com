(function(){
  function fmt(n){
    if(!Number.isFinite(n)) return '—';
    var a=Math.abs(n);
    var d=a>=1000?2:a>=10?3:a>=0.1?4:6;
    return Number(n.toFixed(d)).toLocaleString(undefined,{maximumFractionDigits:d});
  }
  function wireLinearCalc(){
    var root=document.querySelector('[data-calc="linear"]');
    if(!root) return;
    var src=root.querySelector('[data-role="src"]');
    var dst=root.querySelector('[data-role="dst"]');
    var factor=parseFloat(root.dataset.factor||'1');
    var mode=root.dataset.mode||'mul';
    function toDst(v){
      if(mode==='c2f') return v*9/5+32;
      if(mode==='f2c') return (v-32)*5/9;
      return v*factor;
    }
    function toSrc(v){
      if(mode==='c2f') return (v-32)*5/9;
      if(mode==='f2c') return v*9/5+32;
      return v/factor;
    }
    if(src&&dst){
      src.addEventListener('input',function(){ var v=parseFloat(src.value); dst.value=Number.isFinite(v)?fmt(toDst(v)).replace(/,/g,''):''; });
      dst.addEventListener('input',function(){ var v=parseFloat(dst.value); src.value=Number.isFinite(v)?fmt(toSrc(v)).replace(/,/g,''):''; });
    }
  }
  function wireBakingCalc(){
    var root=document.querySelector('[data-calc="baking"]');
    if(!root) return;
    var gramsEl=root.querySelector('[data-role="grams"]');
    var cupsEl=root.querySelector('[data-role="cups"]');
    var gPerCup=parseFloat(root.dataset.gpercup||'120');
    if(!gramsEl||!cupsEl) return;
    gramsEl.addEventListener('input',function(){ var g=parseFloat(gramsEl.value); cupsEl.value=Number.isFinite(g)?fmt(g/gPerCup).replace(/,/g,''):''; });
    cupsEl.addEventListener('input',function(){ var c=parseFloat(cupsEl.value); gramsEl.value=Number.isFinite(c)?fmt(c*gPerCup).replace(/,/g,''):''; });
  }
  function wireTravelFx(){
    var root=document.querySelector('[data-calc="travel"]');
    if(!root) return;
    var from=root.dataset.from, to=root.dataset.to;
    var rateEl=root.querySelector('[data-role="live-rate"]');
    var src=root.querySelector('[data-role="src"]');
    var dst=root.querySelector('[data-role="dst"]');
    var curRate=parseFloat(root.dataset.rate||'1');
    function applyRate(r,label){
      curRate=r;
      if(rateEl&&label) rateEl.textContent='1 '+from+' = '+fmt(r)+' '+to+' ('+label+')';
      root.querySelectorAll('[data-denom]').forEach(function(cell){
        var amt=parseFloat(cell.dataset.denom);
        cell.textContent=fmt(amt*r)+' '+to;
      });
      if(src&&dst){
        var v=parseFloat(src.value);
        if(Number.isFinite(v)) dst.value=fmt(v*r).replace(/,/g,'');
      }
    }
    if(src&&dst){
      src.addEventListener('input',function(){ var v=parseFloat(src.value); dst.value=Number.isFinite(v)?fmt(v*curRate).replace(/,/g,''):''; });
      dst.addEventListener('input',function(){ var v=parseFloat(dst.value); src.value=Number.isFinite(v)?fmt(v/curRate).replace(/,/g,''):''; });
    }
    fetch('/v1/latest').then(function(res){return res.ok?res.json():null;}).then(function(data){
      if(!data||!data.rates) return;
      var rf=from==='EUR'?1:data.rates[from];
      var rt=to==='EUR'?1:data.rates[to];
      if(rf&&rt){ applyRate(rt/rf,'Live Fixer '+data.date); }
    }).catch(function(){});
  }
  function wireCopy(){
    document.querySelectorAll('[data-copy]').forEach(function(btn){
      btn.addEventListener('click',function(){
        var text=btn.getAttribute('data-copy');
        if(navigator.clipboard&&text){
          navigator.clipboard.writeText(text).then(function(){
            var prev=btn.textContent;
            btn.textContent='Copied';
            setTimeout(function(){btn.textContent=prev;},1400);
          }).catch(function(){});
        }
      });
    });
  }
  wireLinearCalc(); wireBakingCalc(); wireTravelFx(); wireCopy();
})();
