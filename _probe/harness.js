(function(){
  var out = [];
  function log(s){ out.push(String(s)); }
  var errs = [];
  window.addEventListener('error', function(e){ errs.push('ERR ' + e.message); });
  try{
    var A = window.__aura;
    if(!A){ log('NO __aura'); }
    log('FX=' + Object.keys(A.FX).length + ' -> ' + Object.keys(A.FX).join(','));
    log('DIRS=' + A.DIRS.length);

    // ---- 1. 每个效果 × 每个方向都要出合法颜色，不能 NaN / 全黑
    var bad = [];
    var stats = [];
    Object.keys(A.FX).forEach(function(type){
      var sumAll = 0;
      A.DIRS.forEach(function(d){
        var L = A.newLayer(type);
        L.params.dir = d[0];
        A.state.layers = [L];
        A.paint(0.73);
        var nan = 0, bright = 0, sum = 0;
        A.keys.forEach(function(k){
          var c = k._rgb;
          if(!c || !isFinite(c[0]) || !isFinite(c[1]) || !isFinite(c[2])){ nan++; return; }
          sum += c[0] + c[1] + c[2];
          if(c[0] + c[1] + c[2] > 40) bright++;
        });
        if(nan) bad.push(type + '/' + d[0] + ' NaN=' + nan);
        else if(bright === 0) bad.push(type + '/' + d[0] + ' 全黑');
        sumAll = Math.max(sumAll, sum);
      });
      stats.push(type + ':' + Math.round(sumAll));
    });
    log('BAD=' + (bad.length ? bad.join(' | ') : 'none'));

    // ---- 2. 方向投影是否真的分左右/内外
    function u(name, keyName){
      var k = A.keys.filter(function(x){ return x.name === keyName; })[0] ||
              A.keys[0];
      return A.dirU(k, name);
    }
    var esc = A.keys[0], rgt = A.keys[A.keys.length - 1];
    // 找最左和最右的键
    var left = A.keys.slice().sort(function(a,b){ return a.nx - b.nx; })[0];
    var right = A.keys.slice().sort(function(a,b){ return b.nx - a.nx; })[0];
    var top = A.keys.slice().sort(function(a,b){ return a.ny - b.ny; })[0];
    var bot = A.keys.slice().sort(function(a,b){ return b.ny - a.ny; })[0];
    log('lr  L=' + (!left ? '-' : A.dirU(left,'lr').toFixed(2)) + ' R=' + (!right ? '-' : A.dirU(right,'lr').toFixed(2)));
    log('outx L=' + A.dirU(left,'outx').toFixed(2) + ' 中=' + A.dirU(A.keys.filter(function(k){ return Math.abs(k.nx-0.5)<0.02; })[0] || left,'outx').toFixed(2));
    log('tb  T=' + A.dirU(top,'tb').toFixed(2) + ' B=' + A.dirU(bot,'tb').toFixed(2));
    log('in  L=' + A.dirU(left,'in').toFixed(2) + ' 中心=' + A.dirU(A.keys.filter(function(k){ return Math.abs(k.nx-0.5)<0.02 && Math.abs(k.ny-0.5)<0.1; })[0] || left,'in').toFixed(2));

    // ---- 3. 调色板：旧参数迁移
    var legacy = [{ id: 9001, type:'gradient', on:true, mask:'all', opacity:1, blend:'normal',
                    params:{ color1:'#ff0000', color2:'#0000ff', dir: 1 } }];
    A.normalize(legacy);
    log('迁移 palette=' + JSON.stringify(legacy[0].params.palette) + ' dir=' + legacy[0].params.dir);
    var legacy2 = [{ id: 9002, type:'wave', on:true, mask:'all', opacity:1, blend:'normal',
                     params:{ color1:'#ff0000', color2:'#000000', dir: -1, speed: 0.5 } }];
    A.normalize(legacy2);
    log('迁移2 palette=' + JSON.stringify(legacy2[0].params.palette) + ' dir=' + legacy2[0].params.dir +
        ' repeat=' + legacy2[0].params.repeat);
    // 新图层缺参数补齐
    var partial = [{ id: 9003, type:'meteor', on:true, mask:'all', opacity:1, blend:'normal', params:{ palette:['#ffffff'] } }];
    A.normalize(partial);
    log('补全 meteor count=' + partial[0].params.count + ' tail=' + partial[0].params.tail + ' dir=' + partial[0].params.dir);

    // ---- 4. 参数面板：配色 UI
    var G = A.newLayer('gradient');
    G.params.palette = ['#ff0000', '#00ff00', '#0000ff'];
    A.state.layers = [G];
    A.state.activeId = G.id;
    A.renderParams();
    function cnt(sel){ return document.querySelectorAll(sel).length; }
    log('UI 初始 chips=' + cnt('.pal-chip') + ' add=' + cnt('.pal-add') + ' bar=' + cnt('.pal-bar') +
        ' 预设=' + cnt('.pal-pre i') + ' dir选项=' + cnt('#params select[data-p="dir"] option'));
    // 加一个颜色
    document.querySelector('.pal-add').click();
    log('UI 加色后 chips=' + cnt('.pal-chip') + ' palette=' + G.params.palette.length);
    // 删一个颜色
    var del = document.querySelector('[data-paldel="3"]');
    if(del){ del.click(); }
    log('UI 删色后 chips=' + cnt('.pal-chip') + ' palette=' + G.params.palette.length);
    // 一键套预设（彩虹 = 6 色）
    document.querySelector('[data-palpre="5"]').click();
    log('UI 套预设 chips=' + cnt('.pal-chip') + ' palette=' + G.params.palette.join(','));
    // 最少保留 1 色
    G.params.palette = ['#123456'];
    A.renderParams();
    log('UI 单色时 有删除按钮=' + cnt('[data-paldel]'));

    // ---- 5. 六色渐变采样：应当经过中间色
    var P = ['#ff0000', '#00ff00', '#0000ff'];
    var L6 = A.newLayer('gradient'); L6.params.palette = P; L6.params.dir = 'lr';
    A.state.layers = [L6];
    A.paint(0);
    var mids = A.keys.filter(function(k){ return k.nx > 0.45 && k.nx < 0.55; });
    log('渐变中段色=' + (mids[0] ? mids[0]._rgb.join(',') : '无') +
        ' 左端=' + A.dirU(left,'lr').toFixed(2));

    // ---- 6. 各效果的明暗分布（避免整屏一个样）
    var spread = [];
    Object.keys(A.FX).forEach(function(type){
      var L = A.newLayer(type);
      A.state.layers = [L];
      A.paint(1.37);
      var vals = A.keys.map(function(k){ return k._rgb[0] + k._rgb[1] + k._rgb[2]; });
      var mn = Math.min.apply(null, vals), mx = Math.max.apply(null, vals);
      spread.push(type + ':' + Math.round(mx - mn));
    });
    log('对比度=' + spread.join(' '));
  }catch(err){
    log('EXCEPTION ' + err.message + ' @' + (err.stack || '').split('\n')[1]);
  }
  log('ERRS=' + (errs.length ? errs.join(' | ') : 'none'));
  var pre = document.createElement('pre');
  pre.id = 'RESULT';
  pre.textContent = out.join('\n');
  document.body.appendChild(pre);
})();
