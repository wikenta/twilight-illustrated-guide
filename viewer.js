(function () {
  'use strict';

  var LANG = document.documentElement.lang === 'ru' ? 'ru' : 'en';
  var LABELS = LANG === 'ru'
    ? { wholeBook: 'Вся книга', noMatches: 'Ничего не найдено', prev: '← Предыдущий:', next: 'Следующий: →' }
    : { wholeBook: 'Whole book', noMatches: 'No matching items', prev: '← Previous:', next: 'Next: →' };

  var data = window.BOOK_DATA || {};
  var app = document.getElementById('app');
  var tocEl = document.getElementById('toc');
  var contentEl = document.getElementById('content');
  var crumbsEl = document.getElementById('breadcrumbs');
  var pagerEl = document.getElementById('pager');
  var searchEl = document.getElementById('toc-search');
  var overlay = document.getElementById('overlay');

  var nodes = [];
  var byId = Object.create(null);
  var root = window.BOOK_STRUCTURE;
  root.parent = null;
  root.index = -1;

  function titleOf(n) { return (n.title && (n.title[LANG] || n.title.en)) || ''; }

  function indexTree(node, parent, depth) {
    node.parent = parent;
    node.depth = depth;
    node.index = nodes.length;
    nodes.push(node);
    byId[node.id] = node;
    (node.children || []).forEach(function (c) { indexTree(c, node, depth + 1); });
  }
  (root.children || []).forEach(function (c) { indexTree(c, root, 1); });
  byId.index = root;

  var STORAGE_KEY = 'twilight-guide-expanded';
  var expanded = Object.create(null);
  try {
    var saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || 'null');
    if (saved && typeof saved === 'object') expanded = saved;
  } catch (e) { /* localStorage may be unavailable on file:// */ }
  if (!Object.keys(expanded).length) {
    nodes.forEach(function (n) { if (n.depth === 1) expanded[n.id] = true; });
  }

  function saveExpanded() {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(expanded)); } catch (e) {}
  }

  function setExpanded(id, on) {
    if (on) expanded[id] = true; else delete expanded[id];
    saveExpanded();
    var group = tocEl.querySelector('[data-children="' + id + '"]');
    var btn = tocEl.querySelector('[data-toggle="' + id + '"]');
    if (group) group.classList.toggle('collapsed', !on);
    if (btn) {
      btn.textContent = on ? '▾' : '▸';
      btn.setAttribute('aria-expanded', on ? 'true' : 'false');
    }
  }

  function buildToc() {
    function row(node) {
      var wrap = document.createElement('div');
      wrap.className = 'toc-row depth-' + node.depth;

      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'toc-toggle' + (node.children && node.children.length ? '' : ' placeholder');
      btn.style.setProperty('--indent', ((node.depth - 1) * 14) + 'px');
      btn.setAttribute('data-toggle', node.id);
      btn.setAttribute('aria-label', 'Toggle section');
      btn.textContent = expanded[node.id] ? '▾' : '▸';
      if (node.children && node.children.length) {
        btn.setAttribute('aria-expanded', expanded[node.id] ? 'true' : 'false');
        btn.addEventListener('click', function (e) {
          e.preventDefault();
          setExpanded(node.id, !expanded[node.id]);
        });
      }
      wrap.appendChild(btn);

      var link = document.createElement('a');
      link.className = 'toc-link';
      link.href = '#' + node.id;
      link.textContent = titleOf(node);
      link.setAttribute('data-id', node.id);
      wrap.appendChild(link);
      return wrap;
    }

    function branch(node) {
      var frag = document.createDocumentFragment();
      (node.children || []).forEach(function (child) {
        frag.appendChild(row(child));
        if (child.children && child.children.length) {
          var kids = document.createElement('div');
          kids.className = 'toc-children' + (expanded[child.id] ? '' : ' collapsed');
          kids.setAttribute('data-children', child.id);
          kids.appendChild(branch(child));
          frag.appendChild(kids);
        }
      });
      return frag;
    }

    tocEl.innerHTML = '';
    var whole = document.createElement('div');
    whole.className = 'toc-row depth-0';
    var ph = document.createElement('span');
    ph.className = 'toc-toggle placeholder';
    whole.appendChild(ph);
    var link = document.createElement('a');
    link.className = 'toc-link';
    link.href = '#index';
    link.textContent = LABELS.wholeBook;
    link.setAttribute('data-id', 'index');
    whole.appendChild(link);
    tocEl.appendChild(whole);
    tocEl.appendChild(branch(root));
  }

  function applyFilter(query) {
    var q = query.trim().toLowerCase();
    var matches = Object.create(null);
    var visible = Object.create(null);
    if (q) {
      nodes.forEach(function (n) {
        if (titleOf(n).toLowerCase().indexOf(q) !== -1) {
          matches[n.id] = true;
          var p = n;
          while (p && p !== root) { visible[p.id] = true; p = p.parent; }
        }
      });
    }
    var rows = tocEl.querySelectorAll('.toc-row');
    for (var i = 0; i < rows.length; i++) {
      var a = rows[i].querySelector('.toc-link');
      var id = a.getAttribute('data-id');
      rows[i].style.display = (!q || visible[id]) ? '' : 'none';
    }
    var groups = tocEl.querySelectorAll('.toc-children');
    for (var j = 0; j < groups.length; j++) {
      var gid = groups[j].getAttribute('data-children');
      groups[j].classList.toggle('collapsed', q ? !visible[gid] : !expanded[gid]);
    }
    var toggles = tocEl.querySelectorAll('.toc-toggle[data-toggle]');
    for (var k = 0; k < toggles.length; k++) {
      var tid = toggles[k].getAttribute('data-toggle');
      toggles[k].textContent = (q ? visible[tid] : expanded[tid]) ? '▾' : '▸';
    }
    var empty = tocEl.querySelector('.toc-empty');
    if (q && !Object.keys(matches).length) {
      if (!empty) {
        empty = document.createElement('div');
        empty.className = 'toc-empty';
        tocEl.appendChild(empty);
      }
      empty.textContent = LABELS.noMatches;
    } else if (empty) {
      empty.remove();
    }
  }

  function subtreeIds(node) {
    var out = [];
    function walk(n) {
      out.push(n.id);
      (n.children || []).forEach(walk);
    }
    walk(node);
    return out;
  }

  function ancestors(node) {
    var out = [];
    var p = node.parent;
    while (p && p !== root) { out.unshift(p); p = p.parent; }
    return out;
  }

  function currentId() {
    var id = decodeURIComponent((location.hash || '').replace(/^#/, ''));
    return byId[id] ? id : 'index';
  }

  function render() {
    var id = currentId();
    var node = byId[id];
    var ids = subtreeIds(node);
    var html = ids.map(function (nid) {
      var part = data[nid] || '';
      return '<section class="doc-part" data-node="' + nid + '">' + part + '</section>';
    }).join('');
    contentEl.innerHTML = html;
    document.title = (id === 'index' ? LABELS.wholeBook : titleOf(node)) + ' — ' + titleOf(root);
    var lang = document.querySelector('.lang-switch');
    if (lang) { if (!lang.dataset.base) lang.dataset.base = lang.getAttribute('href'); lang.setAttribute('href', lang.dataset.base + (id === 'index' ? '' : '#' + id)); }

    // Active row + ancestor highlight and auto-expand
    var chain = ancestors(node);
    chain.forEach(function (a) { expanded[a.id] = true; });
    saveExpanded();
    var activeRows = tocEl.querySelectorAll('.toc-link.active');
    for (var i = 0; i < activeRows.length; i++) activeRows[i].classList.remove('active');
    var activeLink = tocEl.querySelector('.toc-link[data-id="' + id + '"]');
    if (activeLink) activeLink.classList.add('active');
    chain.forEach(function (a) {
      var group = tocEl.querySelector('[data-children="' + a.id + '"]');
      var btn = tocEl.querySelector('[data-toggle="' + a.id + '"]');
      if (group) group.classList.remove('collapsed');
      if (btn) { btn.textContent = '▾'; btn.setAttribute('aria-expanded', 'true'); }
    });
    if (searchEl.value) applyFilter(searchEl.value);

    // Breadcrumbs
    crumbsEl.innerHTML = '';
    var crumbItems = [root].concat(chain, [node]);
    crumbItems.forEach(function (c, idx) {
      if (idx) {
        var sep = document.createElement('span');
        sep.className = 'sep';
        sep.textContent = '›';
        crumbsEl.appendChild(sep);
      }
      var a = document.createElement('a');
      a.href = '#' + c.id;
      a.textContent = c.id === 'index' ? LABELS.wholeBook : titleOf(c);
      if (idx === crumbItems.length - 1) {
        a.removeAttribute('href');
        a.style.color = '#3c343b';
      }
      crumbsEl.appendChild(a);
    });

    // Previous / Next in reading order
    pagerEl.innerHTML = '';
    var pos = node.index;
    var prev = pos > 0 ? nodes[pos - 1] : null;
    var next = pos < nodes.length - 1 ? nodes[pos + 1] : null;
    if (prev) {
      var aPrev = document.createElement('a');
      aPrev.href = '#' + prev.id;
      aPrev.textContent = LABELS.prev + ' ' + titleOf(prev);
      pagerEl.appendChild(aPrev);
    } else {
      pagerEl.appendChild(document.createElement('span'));
    }
    var spacer = document.createElement('span');
    spacer.className = 'spacer';
    pagerEl.appendChild(spacer);
    if (next) {
      var aNext = document.createElement('a');
      aNext.href = '#' + next.id;
      aNext.textContent = LABELS.next + ' ' + titleOf(next);
      pagerEl.appendChild(aNext);
    }
    window.scrollTo(0, 0);
  }

  function setSidebar(open) {
    app.classList.toggle('sidebar-hidden', !open);
  }

  document.getElementById('toggle-sidebar').addEventListener('click', function () {
    setSidebar(app.classList.contains('sidebar-hidden'));
  });
  document.getElementById('close-sidebar').addEventListener('click', function () { setSidebar(false); });
  overlay.addEventListener('click', function () { setSidebar(false); });

  document.getElementById('btn-expand').addEventListener('click', function () {
    nodes.forEach(function (n) { expanded[n.id] = true; });
    saveExpanded();
    buildToc();
    if (searchEl.value) applyFilter(searchEl.value);
  });
  document.getElementById('btn-collapse').addEventListener('click', function () {
    expanded = Object.create(null);
    nodes.forEach(function (n) { if (n.depth === 1) expanded[n.id] = true; });
    saveExpanded();
    buildToc();
    if (searchEl.value) applyFilter(searchEl.value);
  });

  searchEl.addEventListener('input', function () { applyFilter(searchEl.value); });
  window.addEventListener('hashchange', function () {
    render();
    if (window.innerWidth <= 700) setSidebar(false);
  });

  buildToc();
  render();
})();
