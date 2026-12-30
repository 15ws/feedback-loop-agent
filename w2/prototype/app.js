/* 回响 FeedbackLoop · W2 可点击原型
 * All data is demo data derived from W1. Interactions are in-memory only.
 */
(function () {
  'use strict';

  const data = window.FL_DATA;
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  const ICONS = {
    wave: '<path d="M3 9.5c2.7-4.6 4.9-4.6 7.5 0s4.8 4.6 7.5 0"/><path d="M3 14.5c2.7-4.6 4.9-4.6 7.5 0s4.8 4.6 7.5 0"/>',
    dashboard: '<rect x="3" y="3" width="7" height="7" rx="1.6"/><rect x="14" y="3" width="7" height="7" rx="1.6"/><rect x="3" y="14" width="7" height="7" rx="1.6"/><rect x="14" y="14" width="7" height="7" rx="1.6"/>',
    inbox: '<path d="M4 5h16v14H4z"/><path d="M4 13h4.5l1.8 2.7h3.4L15.5 13H20"/>',
    layers: '<path d="m12 3 9 5-9 5-9-5 9-5Z"/><path d="m3 12 9 5 9-5"/><path d="m3 16 9 5 9-5"/>',
    alert: '<path d="M10.3 3.9 2.5 17.4A1.8 1.8 0 0 0 4 20h16a1.8 1.8 0 0 0 1.5-2.6L13.7 3.9a2 2 0 0 0-3.4 0Z"/><path d="M12 9v4"/><path d="M12 16.5h.01"/>',
    sliders: '<path d="M4 6h8"/><path d="M16 6h4"/><circle cx="14" cy="6" r="2"/><path d="M4 12h3"/><path d="M11 12h9"/><circle cx="9" cy="12" r="2"/><path d="M4 18h9"/><path d="M17 18h3"/><circle cx="15" cy="18" r="2"/>',
    search: '<circle cx="11" cy="11" r="7"/><path d="m20.5 20.5-4-4"/>',
    'arrow-right': '<path d="M5 12h14"/><path d="m13 6 6 6-6 6"/>',
    'arrow-left': '<path d="M19 12H5"/><path d="m11 6-6 6 6 6"/>',
    'chevron-right': '<path d="m9 5 7 7-7 7"/>',
    'chevron-left': '<path d="m15 5-7 7 7 7"/>',
    check: '<path d="m20 6-11 11-5-5"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/>',
    info: '<circle cx="12" cy="12" r="9"/><path d="M12 10.5v6"/><path d="M12 7h.01"/>',
    shield: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Z"/><path d="m9 12 2 2 4-4"/>',
    sparkle: '<path d="m12 3 1.6 4.4L18 9l-4.4 1.6L12 15l-1.6-4.4L6 9l4.4-1.6L12 3Z"/><path d="m19 15 .8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8L19 15Z"/>',
    message: '<path d="M4 5h16v12H8l-4 3V5Z"/><path d="M8 9h8"/><path d="M8 12h5"/>',
    user: '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 3.6-6 8-6s8 2 8 6"/>',
    refresh: '<path d="M20 6v5h-5"/><path d="M4 18v-5h5"/><path d="M19 11a7 7 0 0 0-12-4L4 9"/><path d="M5 13a7 7 0 0 0 12 4l3-2"/>',
    x: '<path d="m6 6 12 12"/><path d="m18 6-12 12"/>',
    'file-text': '<path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4"/><path d="M9 12h6"/><path d="M9 16h6"/>',
    external: '<path d="M14 4h6v6"/><path d="M20 4 10 14"/><path d="M18 13v6H5V6h6"/>'
  };

  function ico(name, cls) {
    return '<svg class="' + (cls || '') + '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + (ICONS[name] || '') + '</svg>';
  }

  function esc(value) {
    return String(value == null ? '' : value).replace(/[&<>"']/g, function (c) {
      return ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c];
    });
  }

  const channelByName = {};
  data.channelMeta.forEach(function (c) { channelByName[c.name] = c; });
  const riskRank = { '高': 0, '中': 1, '低': 2 };

  const defaultFilters = () => ({ channel: '', type: '', risk: '', owner: '', status: '' });
  const state = {
    route: { page: 'dashboard', param: null },
    filters: defaultFilters(),
    search: '',
    page: 1,
    pageSize: 12,
    exceptionFilter: 'all',
    groupQuery: '',
    groupGid: null,
    groupSelected: new Set(),
    lastGroup: null,
    detailUid: null,
    detailDraft: null,
    detailReason: '',
    settings: {
      sources: { APP: true, CS: true, COM: true, SAL: true },
      schedules: { '09:30': true, '17:30': true },
      remindUnprocessed: true,
      highRiskReview: true
    },
    logs: []
  };

  // ---------- small helpers ----------
  function nowString() {
    const d = new Date();
    const p = (n) => String(n).padStart(2, '0');
    return d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate()) + ' ' + p(d.getHours()) + ':' + p(d.getMinutes());
  }

  function findGroup(id) { return data.groups.find(function (g) { return g.id === id; }); }
  function groupById(id) { return findGroup(id); }
  function activeGroups() { return data.groups.filter(function (g) { return !g.archived; }); }
  function groupItems(id) { return data.feedbacks.filter(function (f) { return f.final.group_id === id; }); }
  function sortedGroupList() {
    return activeGroups().slice().sort(function (a, b) {
      return groupItems(b.id).length - groupItems(a.id).length || a.id.localeCompare(b.id);
    });
  }
  function sortFeedbacks(list) {
    return list.slice().sort(function (a, b) {
      return (riskRank[a.final.refund_risk] - riskRank[b.final.refund_risk]) || a.uid.localeCompare(b.uid);
    });
  }
  function nextGroupId() {
    let max = 0;
    data.groups.forEach(function (g) {
      const m = /^G(\d+)$/.exec(g.id);
      if (m) max = Math.max(max, Number(m[1]));
    });
    return 'G' + String(max + 1).padStart(2, '0');
  }
  function channelMeta(name) { return channelByName[name] || { name: name, code: '—', color: '#667085', bg: '#F2F4F7', short: name }; }
  function shortChannel(name) { return channelMeta(name).short; }
  function typeLabel(type) {
    const color = data.typeColors[type] || '#98A2B3';
    return '<span class="type-label"><i style="background:' + color + '"></i>' + esc(type) + '</span>';
  }
  function riskPill(risk) {
    const cls = risk === '高' ? 'risk-high' : risk === '中' ? 'risk-mid' : 'risk-low';
    return '<span class="pill ' + cls + '">' + esc(risk) + '风险</span>';
  }
  function statusClass(status) {
    return status === '待复核' ? 'status-pending' : status === '已修改' ? 'status-edited' : 'status-confirmed';
  }
  function statusPill(status) {
    return '<span class="pill ' + statusClass(status) + '"><i class="dot"></i>' + esc(status) + '</span>';
  }
  function statusColor(status) {
    return status === '待复核' ? '#e3a126' : status === '已修改' ? '#4c7ce0' : '#1b9d79';
  }
  function selectionState() {
    const vals = Object.values(state.filters);
    return vals.some(Boolean) || state.search.trim().length > 0;
  }
  function optionList(items, current) {
    return items.map(function (v) {
      return '<option value="' + esc(v) + '"' + (v === current ? ' selected' : '') + '>' + esc(v) + '</option>';
    }).join('');
  }
  function groupOptionList(groups, current) {
    return groups.map(function (g) {
      return '<option value="' + esc(g.id) + '"' + (g.id === current ? ' selected' : '') + '>' + esc(g.id + ' · ' + g.title + (g.pending ? '（待登记）' : '')) + '</option>';
    }).join('');
  }

  function computeSummary() {
    const items = data.feedbacks;
    const pending = items.filter(function (f) { return f.status === '待复核'; }).length;
    const confirmed = items.filter(function (f) { return f.status === '已确认'; }).length;
    const edited = items.filter(function (f) { return f.status === '已修改'; }).length;
    const riskCounts = { '高': 0, '中': 0, '低': 0 };
    const typeCounts = {};
    data.typeOrder.forEach(function (t) { typeCounts[t] = 0; });
    items.forEach(function (f) {
      riskCounts[f.final.refund_risk] = (riskCounts[f.final.refund_risk] || 0) + 1;
      typeCounts[f.final.problem_type] = (typeCounts[f.final.problem_type] || 0) + 1;
    });
    const singles = activeGroups().filter(function (g) { return groupItems(g.id).length === 1; }).length;
    const exOpen = data.exceptions.filter(function (x) { return !x.resolved; }).length;
    return { total: items.length, pending: pending, confirmed: confirmed, edited: edited, riskCounts: riskCounts, typeCounts: typeCounts, groups: activeGroups().length, singles: singles, exOpen: exOpen };
  }

  // ---------- toast & modal ----------
  let toastTimer = null;
  function toast(message, kind) {
    const el = document.getElementById('toast');
    if (!el) return;
    el.textContent = message;
    el.className = 'show' + (kind === 'error' ? ' error' : '');
    window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(function () { el.className = ''; }, 3200);
  }

  function openModal(opts) {
    const root = document.getElementById('modal-root');
    root.innerHTML =
      '<div class="modal-backdrop" data-close-modal="backdrop">' +
        '<section class="modal' + (opts.wide ? ' modal-wide' : '') + '" role="dialog" aria-modal="true" aria-label="' + esc(opts.title) + '">' +
          '<div class="modal-head">' +
            '<div><div class="eyebrow">' + esc(opts.eyebrow || '原型操作') + '</div><h2>' + esc(opts.title) + '</h2></div>' +
            '<button class="icon-button" type="button" data-close-modal="button" aria-label="关闭">' + ico('x') + '</button>' +
          '</div>' +
          '<div class="modal-body">' + opts.body + '</div>' +
          (opts.footer ? '<div class="modal-foot">' + opts.footer + '</div>' : '') +
        '</section>' +
      '</div>';
    document.body.classList.add('modal-open');
    window.setTimeout(function () {
      const first = root.querySelector('input:not([type="hidden"]), select, textarea, .modal-foot .btn.primary, .modal-foot .btn');
      if (first) first.focus();
    }, 20);
  }

  function closeModal() {
    const root = document.getElementById('modal-root');
    if (!root) return;
    root.innerHTML = '';
    document.body.classList.remove('modal-open');
  }

  // ---------- sidebar / topbar ----------
  function sidebar(route) {
    const summary = computeSummary();
    const active = route.page === 'detail' ? 'inbox' : route.page;
    const links = [
      { key: 'dashboard', href: '#/dashboard', label: '工作台', icon: 'dashboard' },
      { key: 'inbox', href: '#/inbox', label: '反馈列表', icon: 'inbox', badge: summary.pending || '' },
      { key: 'groups', href: '#/groups', label: '问题组', icon: 'layers', badge: summary.groups },
      { key: 'exceptions', href: '#/exceptions', label: '异常队列', icon: 'alert', badge: summary.exOpen || '', warn: true },
      { key: 'settings', href: '#/settings', label: '自动更新', icon: 'sliders' }
    ];
    return '<aside class="sidebar" aria-label="主导航">' +
      '<div class="brand">' +
        '<div class="brand-mark">' + ico('wave') + '</div>' +
        '<div><div class="brand-name">回响 <em>FeedbackLoop</em></div><div class="brand-sub">FEEDBACK OPS</div></div>' +
      '</div>' +
      '<div class="nav-label">工作区</div>' +
      links.map(function (l) {
        return '<a class="nav-link' + (active === l.key ? ' active' : '') + '" href="' + l.href + '"' + (active === l.key ? ' aria-current="page"' : '') + '>' +
          ico(l.icon) + '<span class="nav-grow">' + l.label + '</span>' +
          (l.badge ? '<span class="nav-badge' + (l.warn ? ' warn' : '') + '">' + esc(l.badge) + '</span>' : '') +
        '</a>';
      }).join('') +
      '<div class="sidebar-spacer"></div>' +
      '<div class="side-note"><b>W2 · 可点击原型</b>AI 建议暂用 W1 gold 标注占位；交互与数字只用于演示流程，不代表模型实测。</div>' +
      '<div class="side-user"><div class="avatar">PM</div><div><div class="name">产品实习生</div><div class="role">W2 演示账号</div></div></div>' +
    '</aside>';
  }

  function crumbText(route) {
    switch (route.page) {
      case 'dashboard': return ['工作台', '总览'];
      case 'inbox': return ['反馈', '反馈列表'];
      case 'detail': return ['反馈', '反馈详情', route.param || ''];
      case 'groups': return ['问题组', route.param || '问题组工作台'];
      case 'exceptions': return ['质量守门', '异常队列'];
      case 'settings': return ['自动化', '自动更新设置'];
      default: return ['页面未找到'];
    }
  }

  function topbar(route) {
    const c = crumbText(route);
    const crumbs = c.map(function (part, i) {
      if (i === c.length - 1) return '<strong>' + esc(part) + '</strong>';
      return '<span>' + esc(part) + '</span>';
    }).join('<span class="sep">/</span>');
    return '<header class="topbar">' +
      '<div class="crumb">' + crumbs + '</div>' +
      '<div class="top-actions">' +
        '<span class="demo-chip"><i></i>演示原型 · 非实测</span>' +
        '<a class="icon-button" href="#/settings" aria-label="自动更新设置" title="自动更新设置">' + ico('sliders') + '</a>' +
        '<span class="top-divider"></span>' +
        '<span class="top-avatar">PM</span>' +
      '</div>' +
    '</header>';
  }

  // ---------- dashboard ----------
  function dashboardPage() {
    const s = computeSummary();
    const maxType = Math.max.apply(null, data.typeOrder.map(function (t) { return s.typeCounts[t] || 0; }).concat([1]));
    const pendingPct = s.total ? (s.pending / s.total) * 100 : 0;
    const pendingItems = sortFeedbacks(data.feedbacks.filter(function (f) { return f.status === '待复核'; })).slice(0, 5);
    const highFoot = '中 ' + s.riskCounts['中'] + ' · 低 ' + s.riskCounts['低'];

    const typeRows = data.typeOrder.map(function (t) {
      const count = s.typeCounts[t] || 0;
      const w = Math.max(3, Math.round(count / maxType * 100));
      return '<div class="bar-row">' +
        '<span class="bar-label"><i style="background:' + (data.typeColors[t] || '#98A2B3') + '"></i>' + esc(t) + '</span>' +
        '<div class="bar-track"><div class="bar-fill" style="width:' + w + '%;background:' + (data.typeColors[t] || '#98A2B3') + '"></div></div>' +
        '<span class="bar-count">' + count + '</span>' +
      '</div>';
    }).join('');

    const channelRows = data.channelMeta.map(function (c) {
      const n = data.channelCounts[c.name] || 0;
      const pct = s.total ? Math.round(n / s.total * 100) : 0;
      return '<div class="channel-row">' +
        '<span class="channel-name"><span class="channel-dot" style="background:' + c.color + '"></span>' + esc(c.name) + '</span>' +
        '<div class="mini-bar"><i style="width:' + pct + '%;background:' + c.color + '"></i></div>' +
        '<span class="channel-count">' + n + '<small>' + pct + '%</small></span>' +
      '</div>';
    }).join('');

    const priorityRows = pendingItems.length ? pendingItems.map(function (f) {
      const g = findGroup(f.final.group_id);
      const ch = channelMeta(f.channel);
      return '<a class="fb-row" href="#/detail/' + esc(f.uid) + '">' +
        '<div class="fb-main">' +
          '<div class="fb-top"><span class="fb-uid">' + esc(f.uid) + '</span>' + riskPill(f.final.refund_risk) + typeLabel(f.final.problem_type) + '</div>' +
          '<div class="fb-text">' + esc(f.text) + '</div>' +
          '<div class="fb-meta"><span>' + esc(ch.short) + '</span><span class="g">' + esc(f.final.group_id) + (g ? ' · ' + esc(g.title) : '') + '</span></div>' +
        '</div>' + ico('chevron-right', 'fb-arrow') +
      '</a>';
    }).join('') : '<div class="empty-state"><div class="empty-icon">' + ico('check') + '</div><b>待复核队列已清空</b>当前没有需要人工复核的反馈。</div>';

    return '' +
      '<div class="page-head">' +
        '<div>' +
          '<div class="eyebrow">工作台 · OVERVIEW</div>' +
          '<h1>把零散反馈，收成可跟进的问题。</h1>' +
          '<p class="page-sub">4 个渠道 · 120 条模拟反馈 · 31 个问题组。先看需要人工复核的风险，再进入逐条确认、归组与异常处理。</p>' +
        '</div>' +
        '<div class="head-actions">' +
          '<span class="chip">演示状态 · ' + esc(data.meta.generated) + '</span>' +
          '<a class="btn primary" href="#/inbox">开始复核 ' + ico('arrow-right') + '</a>' +
        '</div>' +
      '</div>' +
      '<div class="demo-strip">' + ico('info') + '<span><b>演示原型：</b>AI 建议暂用 W1 人工 gold 占位，不是 Dify 真实模型输出；本页数字只用于界面与流程演示，不代表模型准确率或提效结果。</span></div>' +
      '<div class="kpi-grid">' +
        '<div class="kpi" style="--kpi-halo:#dff4f1">' +
          '<div class="kpi-top"><span class="kpi-label">反馈样本</span><span class="kpi-icon tone-teal">' + ico('inbox') + '</span></div>' +
          '<div class="kpi-value">' + s.total + '<span class="kpi-unit">条</span></div>' +
          '<div class="kpi-foot">4 个渠道 · <b>' + data.meta.edgeCount + ' 条边界样本</b></div>' +
        '</div>' +
        '<div class="kpi" style="--kpi-halo:#fff0cc">' +
          '<div class="kpi-top"><span class="kpi-label">待复核</span><span class="kpi-icon tone-amber">' + ico('clock') + '</span></div>' +
          '<div class="kpi-value">' + s.pending + '<span class="kpi-unit">条</span></div>' +
          '<div class="kpi-foot">高退款风险默认进入复核</div>' +
        '</div>' +
        '<div class="kpi" style="--kpi-halo:#ffe3de">' +
          '<div class="kpi-top"><span class="kpi-label">高风险退款</span><span class="kpi-icon tone-red">' + ico('alert') + '</span></div>' +
          '<div class="kpi-value">' + s.riskCounts['高'] + '<span class="kpi-unit">条</span></div>' +
          '<div class="kpi-foot">' + highFoot + '</div>' +
        '</div>' +
        '<div class="kpi" style="--kpi-halo:#ece3ff">' +
          '<div class="kpi-top"><span class="kpi-label">问题组</span><span class="kpi-icon tone-purple">' + ico('layers') + '</span></div>' +
          '<div class="kpi-value">' + s.groups + '<span class="kpi-unit">个</span></div>' +
          '<div class="kpi-foot">' + s.singles + ' 个单条长尾组</div>' +
        '</div>' +
      '</div>' +
      '<div class="grid cols-main">' +
        '<section class="card">' +
          '<div class="card-head"><div><h2 class="card-title"><span class="title-mark"></span>问题类型分布</h2><div class="card-sub">当前终值 · 共 ' + s.total + ' 条</div></div><a class="link" href="#/inbox">查看全部反馈 ' + ico('arrow-right') + '</a></div>' +
          '<div class="card-body"><div class="bar-list">' + typeRows + '</div></div>' +
        '</section>' +
        '<section class="card">' +
          '<div class="card-head"><div><h2 class="card-title"><span class="title-mark"></span>渠道来源</h2><div class="card-sub">4 个渠道均衡采样 · 每个 30 条</div></div><span class="chip">W1 模拟数据集</span></div>' +
          '<div class="card-body"><div class="channel-list">' + channelRows + '</div>' +
            '<div class="dashboard-note">' + ico('info') + '<span>渠道只作来源标识，不直接决定责任团队。<br>派单按分类口径与主责分工判断。</span></div>' +
          '</div>' +
        '</section>' +
      '</div>' +
      '<div class="grid cols-main">' +
        '<section class="card">' +
          '<div class="card-head"><div><h2 class="card-title"><span class="title-mark"></span>优先处理</h2><div class="card-sub">待复核 · 按风险从高到低</div></div><a class="link" href="#/inbox" data-preset="status:待复核">进入列表 ' + ico('arrow-right') + '</a></div>' +
          '<div class="card-body">' + priorityRows + '</div>' +
        '</section>' +
        '<section class="card">' +
          '<div class="card-head"><div><h2 class="card-title"><span class="title-mark"></span>复核进度</h2><div class="card-sub">演示状态 · 当前会话</div></div><a class="link" href="#/inbox" data-preset="status:待复核">处理待复核 ' + ico('arrow-right') + '</a></div>' +
          '<div class="card-body">' +
            '<div class="progress-layout">' +
              '<div class="donut" style="--p:' + pendingPct.toFixed(1) + '"><div class="donut-center"><strong>' + pendingPct.toFixed(1) + '%</strong><span>待复核占比</span></div></div>' +
              '<div class="progress-legend">' +
                '<div class="legend-row"><span class="legend-key"><i style="background:#efb24d"></i>待复核</span><span class="legend-value">' + s.pending + ' 条</span></div>' +
                '<div class="legend-row"><span class="legend-key"><i style="background:#16a39a"></i>已确认</span><span class="legend-value">' + s.confirmed + ' 条</span></div>' +
                '<div class="legend-row"><span class="legend-key"><i style="background:#4c7ce0"></i>已修改</span><span class="legend-value">' + s.edited + ' 条</span></div>' +
              '</div>' +
            '</div>' +
            '<div class="progress-foot"><span>复核人：产品实习生（演示）</span><span>数据源：W1 · 120 条</span></div>' +
            '<div class="dashboard-note">' + ico('alert') + '<span>' + s.exOpen + ' 条异常等待处理 · <a class="link" href="#/exceptions">查看异常队列 →</a></span></div>' +
          '</div>' +
        '</section>' +
      '</div>';
  }

  // ---------- inbox ----------
  function getFilteredInbox() {
    const q = state.search.trim().toLowerCase();
    const f = state.filters;
    return sortFeedbacks(data.feedbacks.filter(function (item) {
      if (f.channel && item.channel !== f.channel) return false;
      if (f.type && item.final.problem_type !== f.type) return false;
      if (f.risk && item.final.refund_risk !== f.risk) return false;
      if (f.owner && item.final.owner_team !== f.owner) return false;
      if (f.status && item.status !== f.status) return false;
      if (q) {
        const g = findGroup(item.final.group_id);
        const hay = (item.uid + ' ' + item.text + ' ' + item.final.group_id + ' ' + (g ? g.title : '')).toLowerCase();
        if (hay.indexOf(q) === -1) return false;
      }
      return true;
    }));
  }
  function inboxTotalPages() { return Math.max(1, Math.ceil(getFilteredInbox().length / state.pageSize)); }

  function inboxResultsHtml() {
    const list = getFilteredInbox();
    const pages = Math.max(1, Math.ceil(list.length / state.pageSize));
    if (state.page > pages) state.page = pages;
    if (!list.length) {
      return '<div class="empty-state"><div class="empty-icon">' + ico('search') + '</div><b>没有符合条件的反馈</b>试试放宽筛选或清空搜索关键词。</div>';
    }
    const start = (state.page - 1) * state.pageSize;
    const rows = list.slice(start, start + state.pageSize).map(function (f) {
      const g = findGroup(f.final.group_id);
      const ch = channelMeta(f.channel);
      return '<tr data-uid="' + esc(f.uid) + '" tabindex="0" role="link" aria-label="查看 ' + esc(f.uid) + ' 反馈详情">' +
        '<td><div class="fb-cell"><div class="id">' + esc(f.uid) + (f.isEdge ? ' · 边界样本' : '') + '</div><div class="txt">' + esc(f.text) + '</div></div></td>' +
        '<td><span class="ch-cell"><span class="channel-dot" style="background:' + ch.color + '"></span>' + esc(ch.short) + '</span></td>' +
        '<td>' + typeLabel(f.final.problem_type) + '</td>' +
        '<td>' + riskPill(f.final.refund_risk) + '</td>' +
        '<td><span class="small">' + esc(f.final.owner_team) + '</span></td>' +
        '<td><div class="group-cell"><span class="code">' + esc(f.final.group_id) + '</span><span class="name" title="' + esc(g ? g.title : '') + '">' + esc(g ? g.title : '—') + '</span></div></td>' +
        '<td>' + statusPill(f.status) + '</td>' +
        '<td class="td-go">' + ico('chevron-right') + '</td>' +
      '</tr>';
    }).join('');
    const pager = '<div class="pager"><span>每页 ' + state.pageSize + ' 条 · 共 ' + list.length + ' 条</span>' +
      '<div class="pager-controls">' +
        '<button class="btn ghost sm" type="button" data-action="prev-page"' + (state.page <= 1 ? ' disabled' : '') + '>' + ico('chevron-left') + '上一页</button>' +
        '<span class="pager-page">' + state.page + ' / ' + pages + '</span>' +
        '<button class="btn ghost sm" type="button" data-action="next-page"' + (state.page >= pages ? ' disabled' : '') + '>下一页' + ico('chevron-right') + '</button>' +
      '</div></div>';
    return '<div class="table-scroll"><table class="feedback-table"><colgroup>' +
      '<col class="th-fb"><col class="th-ch"><col class="th-type"><col class="th-risk"><col class="th-owner"><col class="th-group"><col class="th-status"><col class="th-go">' +
      '</colgroup><thead><tr><th>反馈</th><th>渠道</th><th>问题类型</th><th>退款风险</th><th>责任团队</th><th>问题组</th><th>状态</th><th></th></tr></thead>' +
      '<tbody>' + rows + '</tbody></table></div>' + pager;
  }

  function inboxPage() {
    const f = state.filters;
    const sel = (a, b) => a === b ? ' selected' : '';
    const channelOpts = data.channelMeta.map(function (c) { return '<option value="' + esc(c.name) + '"' + sel(c.name, f.channel) + '>' + esc(c.name) + '</option>'; }).join('');
    const typeOpts = data.typeOrder.map(function (t) { return '<option value="' + esc(t) + '"' + sel(t, f.type) + '>' + esc(t) + '</option>'; }).join('');
    const riskOpts = data.riskOrder.map(function (r) { return '<option value="' + esc(r) + '"' + sel(r, f.risk) + '>' + esc(r) + '风险</option>'; }).join('');
    const ownerOpts = data.ownerOrder.map(function (o) { return '<option value="' + esc(o) + '"' + sel(o, f.owner) + '>' + esc(o) + '</option>'; }).join('');
    const statusOpts = ['待复核', '已确认', '已修改'].map(function (s) { return '<option value="' + s + '"' + sel(s, f.status) + '>' + s + '</option>'; }).join('');
    const count = getFilteredInbox().length;
    return '<div class="page-head">' +
        '<div><div class="eyebrow">反馈 · INBOX</div><h1>反馈列表</h1><p class="page-sub">4 个渠道的模拟反馈都在这里。搜索或筛选，点击任意一行进入复核。</p></div>' +
        '<div class="head-actions"><span class="chip">总 ' + data.feedbacks.length + ' 条</span><span class="chip">每页 ' + state.pageSize + ' 条</span></div>' +
      '</div>' +
      '<section class="card filter-card">' +
        '<div class="filters">' +
          '<div class="search-box">' + ico('search') + '<input id="inbox-search" type="search" value="' + esc(state.search) + '" placeholder="搜索反馈原文 / UID / 组号 / 组标题…" aria-label="搜索反馈"></div>' +
          '<select class="control" data-filter="channel" aria-label="渠道"><option value="">全部渠道</option>' + channelOpts + '</select>' +
          '<select class="control" data-filter="type" aria-label="问题类型"><option value="">全部类型</option>' + typeOpts + '</select>' +
          '<select class="control" data-filter="risk" aria-label="退款风险"><option value="">全部风险</option>' + riskOpts + '</select>' +
          '<select class="control" data-filter="owner" aria-label="责任团队"><option value="">全部团队</option>' + ownerOpts + '</select>' +
          '<select class="control" data-filter="status" aria-label="复核状态"><option value="">全部状态</option>' + statusOpts + '</select>' +
          '<button class="reset" type="button" data-action="reset-filters">↺ 重置</button>' +
        '</div>' +
        '<div class="filter-foot"><span>找到 <strong id="inbox-count">' + count + '</strong> 条 · 默认按高风险优先排序</span><span>演示数据：AI 建议暂用 W1 gold 占位，非模型实测结果</span></div>' +
      '</section>' +
      '<div class="card" id="inbox-results">' + inboxResultsHtml() + '</div>';
  }

  function refreshInboxCount() {
    const el = document.getElementById('inbox-count');
    if (el) el.textContent = String(getFilteredInbox().length);
  }
  function renderInboxRows() {
    const root = document.getElementById('inbox-results');
    if (!root) return;
    root.innerHTML = inboxResultsHtml();
    refreshInboxCount();
  }

  // ---------- detail ----------
  function detailItem() {
    if (!state.detailUid) return null;
    return data.feedbacks.find(function (f) { return f.uid === state.detailUid; }) || null;
  }
  function isDetailDirty() {
    const item = detailItem();
    if (!item || !state.detailDraft) return false;
    return ['problem_type', 'refund_risk', 'owner_team', 'group_id'].some(function (k) { return state.detailDraft[k] !== item.final[k]; });
  }
  function updateDetailDirty() {
    const item = detailItem();
    if (!item || !state.detailDraft) return;
    const d = state.detailDraft;
    const fields = ['problem_type', 'refund_risk', 'owner_team', 'group_id'];
    fields.forEach(function (k) {
      const wrap = document.querySelector('.field[data-field="' + k + '"]');
      if (wrap) wrap.classList.toggle('is-changed', d[k] !== item.ai[k]);
    });
    const group = findGroup(d.group_id);
    const help = document.getElementById('detail-group-help');
    const mismatch = document.getElementById('detail-mismatch');
    if (help && group) help.textContent = '主口径：' + group.type + ' · ' + group.owner + (group.pending ? ' · 待登记' : '');
    if (mismatch) {
      const bad = !group || group.type !== d.problem_type || group.owner !== d.owner_team;
      mismatch.classList.toggle('show', bad);
      mismatch.textContent = '当前问题类型 / 责任团队与所选组主口径不一致，请确认。';
    }
    const dirty = isDetailDirty();
    const btn = document.getElementById('detail-save-btn');
    const label = document.getElementById('detail-save-label');
    if (label) {
      if (dirty) label.textContent = '保存修改';
      else if (item.status === '待复核') label.textContent = '确认无修改';
      else if (item.status === '已修改') label.textContent = '已保存 ✓';
      else label.textContent = '已确认 ✓';
    }
    if (btn) btn.disabled = !dirty && item.status !== '待复核';
    const reason = document.getElementById('detail-reason');
    if (reason) {
      reason.placeholder = dirty ? '必填：说明为什么修改 AI 建议（如：原文明确提到退款）' : '可选：补充复核备注';
      reason.required = dirty;
      reason.classList.remove('invalid');
    }
  }

  function detailAuditEntries(uid) {
    return data.initialLogs.concat(state.logs.filter(function (l) {
      return l.uid === uid || (Array.isArray(l.uids) && l.uids.indexOf(uid) !== -1);
    })).slice().sort(function (a, b) { return String(b.ts).localeCompare(String(a.ts)); });
  }

  function detailPage(uid) {
    const item = data.feedbacks.find(function (f) { return f.uid === uid; });
    if (!item) return notFoundPage('这条反馈', '没有找到 ' + uid + '。可能链接有误，或该样本不在 W1 评测集里。');
    if (state.detailUid !== uid) {
      state.detailUid = uid;
      state.detailDraft = Object.assign({}, item.final);
      state.detailReason = '';
    }
    const d = state.detailDraft;
    const ch = channelMeta(item.channel);
    const currentGroup = findGroup(d.group_id);
    const allGroups = data.groups.filter(function (g) { return !g.archived; }).slice().sort(function (a, b) { return a.id.localeCompare(b.id); });
    const siblings = sortFeedbacks(groupItems(d.group_id).filter(function (f) { return f.uid !== item.uid; })).slice(0, 4);
    const gaudit = detailAuditEntries(uid);
    const fields = [
      ['problem_type', '问题类型', item.ai.problem_type],
      ['refund_risk', '退款风险', item.ai.refund_risk],
      ['owner_team', '责任团队', item.ai.owner_team],
      ['group_id', '问题组', item.ai.group_id + (findGroup(item.ai.group_id) ? ' · ' + findGroup(item.ai.group_id).title : '')]
    ];
    const orig = {};
    fields.forEach(function (x) { orig[x[0]] = x[2]; });

    const riskOptions = data.riskOrder.map(function (r) {
      return '<label class="seg-option"><input type="radio" name="detail-risk" value="' + r + '"' + (d.refund_risk === r ? ' checked' : '') + '><span data-risk="' + r + '">' + r + '风险</span></label>';
    }).join('');

    const fieldType = '<div class="field" data-field="problem_type"><div class="field-head"><span class="field-label">问题类型</span><span><span class="field-orig">AI 原始值：<b>' + esc(orig.problem_type) + '</b></span><span class="changed-tag">已修改</span></span></div>' +
      '<select class="control" id="detail-type" aria-label="问题类型">' + optionList(data.typeOrder, d.problem_type) + '</select>' +
      '<div class="field-help">按「问题是什么」分类，不按渠道。</div></div>';
    const fieldRisk = '<div class="field" data-field="refund_risk"><div class="field-head"><span class="field-label">退款风险</span><span><span class="field-orig">AI 原始值：<b>' + esc(orig.refund_risk) + '</b></span><span class="changed-tag">已修改</span></span></div>' +
      '<div class="segmented" role="group" aria-label="退款风险">' + riskOptions + '</div>' +
      '<div class="field-help">高：已明确退款/资金损失或投诉威胁；中：金额/质量争议但未明确退款；低：无信号。</div></div>';
    const fieldOwner = '<div class="field" data-field="owner_team"><div class="field-head"><span class="field-label">责任团队</span><span><span class="field-orig">AI 原始值：<b>' + esc(orig.owner_team) + '</b></span><span class="changed-tag">已修改</span></span></div>' +
      '<select class="control" id="detail-owner" aria-label="责任团队">' + optionList(data.ownerOrder, d.owner_team) + '</select>' +
      '<div class="field-help">按分类口径 + 主责分工；信息不足→待确认。</div></div>';
    const fieldGroup = '<div class="field" data-field="group_id"><div class="field-head"><span class="field-label">问题组</span><span><span class="field-orig">AI 原始值：<b>' + esc(orig.group_id) + '</b></span><span class="changed-tag">已修改</span></span></div>' +
      '<select class="control" id="detail-group" aria-label="问题组">' + groupOptionList(allGroups, d.group_id) + '</select>' +
      '<div class="field-help" id="detail-group-help">' + (currentGroup ? '主口径：' + esc(currentGroup.type) + ' · ' + esc(currentGroup.owner) + (currentGroup.pending ? ' · 待登记' : '') : '') + '</div>' +
      '<div class="field-help warn" id="detail-mismatch">当前问题类型 / 责任团队与所选组主口径不一致，请确认。</div></div>';
    const fieldReason = '<div class="field wide" data-field="reason"><div class="field-head"><span class="field-label">修改原因 <span class="muted" style="font-weight:400;font-size:10.5px">（改动字段时必填）</span></span></div>' +
      '<textarea class="control" id="detail-reason" maxlength="200" placeholder="可选：补充复核备注">' + esc(state.detailReason) + '</textarea>' +
      '<div class="field-help">原因与字段变化会一起写入审计轨迹；AI 原始值始终保持不变。</div></div>';

    const riskNow = d.refund_risk;
    const riskBanner = riskNow === '高'
      ? '<div class="risk-banner high">' + ico('alert') + '<div><b>高退款风险 · 默认人工复核</b>出现明确退款/资金损失或投诉威胁信号；该类反馈先进入复核队列，不自动视为完成。</div></div>'
      : riskNow === '中'
        ? '<div class="risk-banner normal">' + ico('info') + '<div><b>中风险 · 建议抽查</b>存在金额或质量争议，但未出现明确退款诉求。</div></div>'
        : '<div class="risk-banner normal">' + ico('check') + '<div><b>低风险 · 可常规复核</b>未出现退款或金额信号。</div></div>';

    const siblingRows = siblings.length ? siblings.map(function (f) {
      const g = findGroup(f.final.group_id);
      return '<a class="fb-row sibling" href="#/detail/' + esc(f.uid) + '">' +
        '<div class="fb-main"><div class="fb-top"><span class="fb-uid">' + esc(f.uid) + '</span>' + riskPill(f.final.refund_risk) + '</div><div class="fb-text">' + esc(f.text) + '</div></div>' + ico('chevron-right', 'fb-arrow') + '</a>';
    }).join('') : '<div class="audit-empty">这个组里暂时没有其他反馈。</div>';

    const auditHtml = gaudit.map(function (l) {
      return '<div class="tl-item"><div class="tl-top"><span class="tl-action">' + esc(l.action) + '</span><span class="tl-time">' + esc(String(l.ts).slice(5)) + '</span></div>' +
        '<div class="tl-detail">' + esc(l.detail) + '</div><div class="tl-meta">' + esc(l.actor) + '</div></div>';
    }).join('');

    const status = item.status;
    const canConfirmOrSave = !(status !== '待复核' && !isDetailDirty());
    const saveLabel = isDetailDirty() ? '保存修改' : status === '待复核' ? '确认无修改' : status === '已修改' ? '已保存 ✓' : '已确认 ✓';

    return '<a class="back-link" href="#/inbox">' + ico('arrow-left') + '返回反馈列表</a>' +
      '<div class="page-head">' +
        '<div><div class="eyebrow">反馈详情 · FEEDBACK REVIEW</div><h1>反馈复核</h1><p class="page-sub">保留原文与 AI 原始判定，由人确认或修正终值。修改任一字段需要填写原因。</p>' +
          '<div class="page-meta"><span class="chip code">' + esc(item.uid) + '</span><span class="chip">' + esc(ch.name) + '</span><span class="chip">' + esc(item.collectedAt) + '</span>' + statusPill(status) + (item.isEdge ? '<span class="pill amber">边界样本</span>' : '') + '</div>' +
        '</div>' +
        '<div class="head-actions"><a class="btn ghost sm" href="#/groups/' + esc(d.group_id) + '">' + ico('layers') + '打开问题组 ' + esc(d.group_id) + '</a></div>' +
      '</div>' +
      '<div class="detail-grid">' +
        '<div class="detail-stack">' +
          '<section class="card quote-card">' +
            '<div class="quote-label">' + ico('message') + '原始反馈 · 不改写</div>' +
            '<div class="quote-text">“' + esc(item.text) + '”</div>' +
            '<div class="quote-meta"><span>' + esc(ch.name) + '</span><span class="sep">·</span><span>' + esc(item.collectedAt) + '</span><span class="sep">·</span><span class="mono">' + esc(item.uid) + '</span></div>' +
            (item.isEdge ? '<div class="quote-note"><b>边界标注提示 · </b>' + esc(item.note) + '</div>' : '') +
          '</section>' +
          '<section class="card">' +
            '<div class="card-head"><div><h2 class="card-title"><span class="title-mark"></span>人工复核</h2><div class="card-sub">修改后变为「已修改」；确认无修改后变为「已确认」。</div></div><span class="pill teal">AI = W1 gold 占位</span></div>' +
            '<div class="card-body review-form">' +
              '<div class="form-grid">' + fieldType + fieldRisk + fieldOwner + fieldGroup + fieldReason + '</div>' +
              '<div class="form-foot">' +
                '<div class="form-foot-note">' + ico('shield') + '校验必填 / 枚举 / 组号；修改保留 AI 原值与原因。</div>' +
                '<div class="form-actions"><a class="btn ghost sm" href="#/inbox">取消</a><button class="btn primary" type="button" id="detail-save-btn" data-action="save-detail"' + (!canConfirmOrSave ? ' disabled' : '') + '><span id="detail-save-label">' + esc(saveLabel) + '</span></button></div>' +
              '</div>' +
              '<div class="why-box">' + ico('info') + '<span>AI 推理占位：接入 Dify 工作流后，这里展示 <span class="mono">confidence</span>、<span class="mono">review_reasons</span> 与 <span class="mono">evidence_quote</span>；原型不伪造置信度。</span></div>' +
            '</div>' +
          '</section>' +
        '</div>' +
        '<aside class="detail-stack detail-side">' +
          '<section class="card side-card">' +
            '<div class="card-head"><div><h2 class="card-title"><span class="title-mark"></span>当前判定</h2><div class="card-sub">已保存的当前值 · 修改后保存再生效</div></div>' + statusPill(status) + '</div>' +
            '<div class="card-body">' + riskBanner +
              '<div class="meta-list">' +
                '<div class="meta-row"><span>问题类型</span><span>' + typeLabel(d.problem_type) + '</span></div>' +
                '<div class="meta-row"><span>问题组</span><span><span class="mono">' + esc(d.group_id) + '</span>' + (currentGroup ? ' · ' + esc(currentGroup.title) : '') + '</span></div>' +
                '<div class="meta-row"><span>责任团队</span><span>' + esc(d.owner_team) + '</span></div>' +
                '<div class="meta-row"><span>边界样本</span><span>' + (item.isEdge ? '是 · 已记录标注提示' : '否') + '</span></div>' +
                '<div class="meta-row"><span>采集时间</span><span>' + esc(item.collectedAt) + '</span></div>' +
                '<div class="meta-row"><span>来源渠道</span><span>' + esc(ch.name) + '</span></div>' +
              '</div>' +
            '</div>' +
          '</section>' +
          '<section class="card side-card">' +
            '<div class="card-head"><div><h2 class="card-title"><span class="title-mark"></span>同组反馈</h2><div class="card-sub">同一个问题主题可一起看</div></div><a class="link" href="#/groups/' + esc(d.group_id) + '">整组 ' + groupItems(d.group_id).length + ' 条 ' + ico('arrow-right') + '</a></div>' +
            '<div class="card-body siblings">' + siblingRows + '</div>' +
          '</section>' +
          '<section class="card side-card">' +
            '<div class="card-head"><div><h2 class="card-title"><span class="title-mark"></span>操作审计</h2><div class="card-sub">演示日志 + 本次会话操作</div></div><span class="chip">' + gaudit.length + ' 条</span></div>' +
            '<div class="card-body"><div class="timeline">' + auditHtml + '</div><div class="side-footnote">仅作用于浏览器内存；刷新页面会回到初始演示状态。真实写入与日志存储将在 W3 接入。</div></div>' +
          '</section>' +
        '</aside>' +
      '</div>';
  }

  // ---------- groups ----------
  function groupListHtml() {
    const q = state.groupQuery.trim().toLowerCase();
    const list = sortedGroupList().filter(function (g) {
      return !q || (g.id + ' ' + g.title).toLowerCase().indexOf(q) !== -1;
    });
    if (!list.length) return '<div class="group-empty">没有匹配「' + esc(state.groupQuery) + '」的问题组</div>';
    return list.map(function (g) {
      const n = groupItems(g.id).length;
      return '<a class="group-row' + (g.id === state.groupGid ? ' active' : '') + '" href="#/groups/' + esc(g.id) + '">' +
        '<span class="g-code">' + esc(g.id) + '</span>' +
        '<span class="g-main"><span class="g-title" title="' + esc(g.title) + '">' + esc(g.title) + '</span>' +
          '<span class="g-sub"><i style="background:' + (data.typeColors[g.type] || '#98A2B3') + '"></i>' + esc(g.type) + ' · ' + esc(g.owner) + (g.pending ? '<span class="g-pending">待登记</span>' : '') + '</span></span>' +
        '<span class="g-count">' + n + '</span>' +
      '</a>';
    }).join('');
  }
  function renderGroupList() {
    const root = document.getElementById('group-list');
    if (root) root.innerHTML = groupListHtml();
  }

  function groupAuditEntries(gid) {
    const g = findGroup(gid);
    const init = { ts: '2026-12-18 09:30', actor: '系统', action: '演示批次归组', detail: 'W1 评测集载入：' + gid + '《' + (g ? g.title : '') + '》的反馈已就位（界面演示）。' };
    return [init].concat(state.logs.filter(function (l) { return l.gid === gid || l.fromGid === gid; })).slice().sort(function (a, b) { return String(b.ts).localeCompare(String(a.ts)); });
  }

  function groupsPage(param) {
    let gid = param;
    if (!gid) gid = (findGroup('G02') && !findGroup('G02').archived) ? 'G02' : (sortedGroupList()[0] || {}).id;
    const g = findGroup(gid);
    if (!g) return notFoundPage('这个问题组', '没有找到 ' + gid + '。可以回到问题组工作台选择其他组。', '#/groups');
    if (g.archived) {
      return '<div class="page-head"><div><div class="eyebrow">问题组 · 已停用</div><h1>' + esc(g.id) + ' 已合并</h1><p class="page-sub">该组保留历史，不再接受新的反馈；所有组员已迁移到目标组。</p></div></div>' +
        '<div class="archived-banner"><span>' + esc(g.id) + ' 已合并到 <b>' + esc(g.mergedInto || '—') + '</b> · 原 group_id 历史保留在审计中。</span><a class="btn sm primary" href="#/groups/' + esc(g.mergedInto) + '">打开 ' + esc(g.mergedInto) + ' ' + ico('arrow-right') + '</a></div>';
    }
    if (state.lastGroup !== gid) {
      state.lastGroup = gid;
      state.groupGid = gid;
      state.groupSelected.clear();
    } else {
      state.groupGid = gid;
    }
    const members = sortFeedbacks(groupItems(gid));
    const sel = state.groupSelected;
    const selCount = Array.from(sel).filter(function (uid) { return members.some(function (f) { return f.uid === uid; }); }).length;
    const allSel = members.length > 0 && selCount === members.length;
    const gaudit = groupAuditEntries(gid);
    const auditHtml = gaudit.map(function (l) {
      return '<div class="tl-item"><div class="tl-top"><span class="tl-action">' + esc(l.action) + '</span><span class="tl-time">' + esc(String(l.ts).slice(5)) + '</span></div>' +
        '<div class="tl-detail">' + esc(l.detail) + '</div><div class="tl-meta">' + esc(l.actor) + '</div></div>';
    }).join('');
    const rows = members.length ? members.map(function (f) {
      const ch = channelMeta(f.channel);
      return '<div class="member-row">' +
        '<input type="checkbox" data-group-check="' + esc(f.uid) + '"' + (sel.has(f.uid) ? ' checked' : '') + ' aria-label="选择 ' + esc(f.uid) + '">' +
        '<a class="member-main" href="#/detail/' + esc(f.uid) + '" title="查看 ' + esc(f.uid) + ' 反馈详情"><span class="member-top"><span class="member-uid">' + esc(f.uid) + '</span>' + riskPill(f.final.refund_risk) + (f.isEdge ? '<span class="pill amber">边界</span>' : '') + '</span>' +
        '<span class="member-text">' + esc(f.text) + '</span></a>' +
        '<span class="member-side"><span class="channel-dot" style="background:' + ch.color + '" title="' + esc(ch.name) + '"></span><span class="status-dot" style="background:' + statusColor(f.status) + '" title="' + esc(f.status) + '"></span></span>' +
      '</div>';
    }).join('') : '<div class="member-empty">这个组里还没有反馈。</div>';

    const selHint = selCount ? '已选 ' + selCount + ' 条' : '先在下方勾选反馈';
    const pendingBanner = g.pending ? '<div class="pending-banner"><span>新组号 <b>' + esc(g.id) + '</b> 尚未登记：v1 校验只接受已登记组号。确认登记后才进入有效字典。</span><button class="btn xs amber-soft" type="button" data-action="register-group">确认登记（演示）</button></div>' : '';

    return '<div class="page-head">' +
        '<div><div class="eyebrow">问题组 · GROUP WORKSPACE</div><h1>问题组工作台</h1><p class="page-sub">把指向同一个问题主题的症状收成一组；调组、合并、拆分都留下痕迹。</p></div>' +
        '<div class="head-actions"><span class="chip">' + activeGroups().length + ' 个有效组</span><span class="chip">按条数排序</span><a class="btn ghost sm" href="#/inbox">' + ico('inbox') + '反馈列表</a></div>' +
      '</div>' +
      '<div class="groups-layout">' +
        '<section class="card group-list-card">' +
          '<div class="card-head"><div><h2 class="card-title"><span class="title-mark"></span>组目录</h2><div class="card-sub">' + activeGroups().length + ' 组 · ' + data.feedbacks.length + ' 条反馈</div></div></div>' +
          '<div class="card-body"><div class="search-box">' + ico('search') + '<input id="group-search" type="search" value="' + esc(state.groupQuery) + '" placeholder="搜索组号 / 标题" aria-label="搜索问题组"></div><div class="group-list" id="group-list">' + groupListHtml() + '</div></div>' +
        '</section>' +
        '<div class="group-center">' +
          '<section class="card group-overview">' +
            '<div class="group-overline"><span class="group-big-code">' + esc(g.id) + '</span>' + (g.pending ? '<span class="pill amber"><i class="dot"></i>待登记</span>' : '<span class="pill teal"><i class="dot"></i>启用中</span>') + '<span class="pill neutral">主类型 ' + esc(g.type) + '</span><span class="pill neutral">主团队 ' + esc(g.owner) + '</span></div>' +
            '<h2>' + esc(g.title) + '</h2>' +
            '<p class="group-desc">' + esc(g.desc) + '</p>' +
            pendingBanner +
            '<div class="group-actions">' +
              '<button class="btn sm soft" type="button" data-action="open-move">' + ico('arrow-right') + '移组</button>' +
              '<button class="btn sm ghost" type="button" data-action="open-split">' + ico('layers') + '拆分为新组</button>' +
              '<button class="btn sm danger-soft" type="button" data-action="open-merge">合并到…</button>' +
              '<span class="hint" id="group-select-hint">' + esc(selHint) + '</span>' +
            '</div>' +
          '</section>' +
          '<section class="card members-card">' +
            '<div class="card-head"><div><h2 class="card-title"><span class="title-mark"></span>组内反馈 <span class="chip">' + members.length + ' 条</span></h2><div class="card-sub">勾选后可移组 / 拆分；点击反馈文字查看详情</div></div></div>' +
            '<div class="member-toolbar"><label><input type="checkbox" data-group-select-all' + (allSel ? ' checked' : '') + '> 全选本组</label><span>已选 ' + selCount + ' 条</span><span class="muted" style="margin-left:auto">' + esc(g.id) + ' · ' + esc(g.type) + '</span></div>' +
            '<div class="member-list">' + rows + '</div>' +
          '</section>' +
        '</div>' +
        '<aside class="groups-side">' +
          '<section class="card audit-card"><div class="card-head"><div><h2 class="card-title"><span class="title-mark"></span>变更记录</h2><div class="card-sub">每次操作留痕 · 当前 ' + gaudit.length + ' 条</div></div></div><div class="card-body"><div class="timeline">' + auditHtml + '</div>' + (gaudit.length === 1 ? '<div class="audit-empty">尚无人工变更。移组、合并、拆分会显示在这里。</div>' : '') + '</div></section>' +
          '<section class="card rules-card"><div class="card-head"><div><h2 class="card-title"><span class="title-mark"></span>操作口径</h2></div></div><div class="card-body"><ul class="rule-list">' +
            '<li><b>移组</b>：只移动勾选的反馈，并同步目标组的主类型 / 主团队。</li>' +
            '<li><b>合并</b>：原组停用，历史 group_id 保留；组员全部迁入目标组。</li>' +
            '<li><b>拆分</b>：生成新组号并标记「待登记」，确认登记后才算正式字典。</li>' +
            '<li><b>留痕</b>：记录操作人、时间、原因与变更前后值。</li>' +
          '</ul></div></section>' +
        '</aside>' +
      '</div>';
  }

  // ---------- exceptions ----------
  function exceptionJsonHtml(obj) {
    const entries = Object.entries(obj).filter(function (kv) { return kv[0] !== '_missing'; }).map(function (kv) {
      const key = kv[0];
      const value = kv[1];
      return '  <span class="key">"' + esc(key) + '"</span>: <span class="' + (key === 'group_id' && value === 'G99' ? 'miss' : 'str') + '">' + esc(JSON.stringify(value)) + '</span>';
    });
    if (obj._missing) entries.push('  <span class="miss">// 缺少字段：' + esc(obj._missing) + '</span>');
    return '<pre class="ex-json">{' + entries.join(',\n') + '\n}</pre>';
  }

  function exceptionsPage() {
    const cats = [
      { key: 'all', label: '全部' },
      { key: 'invalid_group', label: '无效组号' },
      { key: 'unassigned', label: '未分配' },
      { key: 'schema_error', label: '模型格式' },
      { key: 'writeback_failed', label: '写回失败' }
    ];
    const tabs = cats.map(function (c) {
      const n = c.key === 'all' ? data.exceptions.length : data.exceptions.filter(function (x) { return x.category === c.key; }).length;
      return '<button class="tab' + (state.exceptionFilter === c.key ? ' active' : '') + '" type="button" data-action="ex-cat" data-cat="' + c.key + '">' + c.label + '<span class="count">' + n + '</span></button>';
    }).join('');
    const list = data.exceptions.filter(function (x) { return state.exceptionFilter === 'all' || x.category === state.exceptionFilter; });
    const cards = list.length ? list.map(function (x) {
      return '<article class="card exception-card' + (x.resolved ? ' is-resolved' : '') + '">' +
        '<div class="ex-top"><div><div class="ex-code">' + esc(x.code) + ' · ' + esc(x.id) + '</div><h2 class="ex-title">' + esc(x.title) + '</h2></div><div class="ex-icon ' + esc(x.severity) + '">' + ico('alert') + '</div></div>' +
        '<div class="ex-body">' +
          '<div class="ex-quote"><small>模拟反馈 · ' + esc(x.uid) + ' · ' + esc(x.channel) + ' · ' + esc(x.occurredAt) + '</small>“' + esc(x.text) + '”</div>' +
          '<p class="ex-detail"><b>哪里错了：</b>' + esc(x.errorDetail) + '</p>' +
          '<p class="ex-detail"><b>系统怎么处理：</b>' + esc(x.systemAction) + '</p>' +
          exceptionJsonHtml(x.aiOutput) +
          '<div class="ex-foot"><span class="ex-state' + (x.resolved ? ' ok' : '') + '">' + (x.resolved ? '✓ 已标记处理（演示）' : '待处理 · 未写入飞书') + '</span>' +
            '<span style="display:flex;gap:6px;flex-wrap:wrap"><button class="btn ghost xs" type="button" data-action="ex-detail" data-id="' + esc(x.id) + '">查看详情</button><button class="btn primary xs" type="button" data-action="ex-handle" data-id="' + esc(x.id) + '"' + (x.resolved ? ' disabled' : '') + '>' + (x.resolved ? '已处理' : esc(x.actionLabel)) + '</button></span>' +
          '</div>' +
        '</div>' +
      '</article>';
    }).join('') : '<div class="card" style="grid-column:1/-1"><div class="empty-state"><div class="empty-icon">' + ico('check') + '</div><b>这个分类暂无异常</b>切换其他筛选看看。</div></div>';

    return '<div class="page-head">' +
        '<div><div class="eyebrow">质量守门 · EXCEPTION QUEUE</div><h1>异常队列</h1><p class="page-sub">没通过校验的反馈不会裸写飞书：先隔离、给出可操作的错误原因，再人工确认或重试。</p></div>' +
        '<div class="head-actions"><span class="chip">W3 接入后生效</span><span class="chip">4 类演示异常</span></div>' +
      '</div>' +
      '<div class="demo-strip">' + ico('info') + '<span><b>演示说明：</b>本页是异常处理界面的样例，异常记录并不属于 W1 的 120 条评测集；「去处理 / 查看详情」只演示交互，不会调用飞书或 Dify。</span></div>' +
      '<div class="tabs" role="tablist" aria-label="异常分类">' + tabs + '</div>' +
      '<div class="exception-grid">' + cards + '</div>' +
      '<div class="explainer-grid">' +
        '<div class="mini-info"><b>1 · 校验先于写回</b><span>必填、枚举、组号字典、责任人四项过了才落表。</span></div>' +
        '<div class="mini-info"><b>2 · 不丢数据</b><span>失败时保留原文与 AI 输出，进入异常队列可回查。</span></div>' +
        '<div class="mini-info"><b>3 · 重试有上限</b><span>模型重试最多 2 次；写回失败可重试，不无限循环。</span></div>' +
        '<div class="mini-info"><b>4 · 人工决策可追溯</b><span>修正值与原因一起入审计，AI 原始值不被覆盖。</span></div>' +
      '</div>';
  }

  function openExceptionModal(id) {
    const x = data.exceptions.find(function (y) { return y.id === id; });
    if (!x) return;
    const kv = '<div class="kv-list">' +
      '<div class="kv-line"><span>异常 ID</span><span class="mono">' + esc(x.id) + '</span></div>' +
      '<div class="kv-line"><span>来源样本</span><span class="mono">' + esc(x.uid) + ' · ' + esc(x.channel) + '</span></div>' +
      '<div class="kv-line"><span>发生时间</span><span>' + esc(x.occurredAt) + '</span></div>' +
      '<div class="kv-line"><span>当前状态</span><span>' + (x.resolved ? '已标记处理（演示）' : '待处理') + '</span></div>' +
      '</div>';
    openModal({
      eyebrow: '异常处理 · EXCEPTION',
      title: x.title,
      wide: true,
      body: '<p>' + esc(x.errorDetail) + '</p>' +
        '<div class="ex-quote"><small>模拟反馈 · ' + esc(x.uid) + '</small>“' + esc(x.text) + '”</div>' +
        kv +
        '<p style="margin-top:10px"><b>建议：</b>' + esc(x.suggestion) + '</p>' +
        exceptionJsonHtml(x.aiOutput) +
        '<div class="modal-note warn" style="margin-top:10px">原型操作只会把这条异常标记为已处理（浏览器内存），不会调用 Dify / 飞书，也不会修改 W1 文件。</div>',
      footer: '<button class="btn ghost" type="button" data-close-modal="button">关闭</button>' + (x.resolved ? '' : '<button class="btn primary" type="button" data-confirm="exception" data-id="' + esc(x.id) + '">' + esc(x.actionLabel) + '（演示）</button>')
    });
  }

  // ---------- settings ----------
  function settingsPage() {
    const st = state.settings;
    const srcRows = data.channelMeta.map(function (c) {
      return '<div class="setting-row">' +
        '<div class="setting-main"><span class="source-mark" style="background:' + c.bg + ';color:' + c.color + '">' + esc(c.code) + '</span><div><div class="setting-name">' + esc(c.name) + '</div><div class="setting-desc">W1 模拟集 ' + data.channelCounts[c.name] + ' 条 · 上次同步 2026-12-18 09:30（演示）</div></div></div>' +
        '<label class="switch"><input type="checkbox" data-setting="source" data-key="' + c.code + '"' + (st.sources[c.code] ? ' checked' : '') + ' aria-label="启用' + esc(c.name) + '"><span class="slider"></span></label>' +
      '</div>';
    }).join('');
    const sw = function (kind, key, checked, label) {
      return '<label class="switch"><input type="checkbox" data-setting="' + kind + '" data-key="' + key + '"' + (checked ? ' checked' : '') + ' aria-label="' + esc(label) + '"><span class="slider"></span></label>';
    };
    return '<div class="page-head">' +
        '<div><div class="eyebrow">自动化 · SCHEDULE &amp; RULES</div><h1>自动更新设置</h1><p class="page-sub">定义哪些渠道要同步、什么时候提醒、什么必须人工复核。配置预览将在 W3 接入飞书与调度后生效。</p></div>' +
        '<div class="head-actions"><button class="btn ghost sm" type="button" data-action="test-notify">发送测试消息</button><button class="btn primary" type="button" data-action="save-settings">保存设置</button></div>' +
      '</div>' +
      '<div class="demo-strip">' + ico('info') + '<span><b>配置预览：</b>当前是 W2 界面演示，开关只保存在浏览器内存；W3 才把设置落成真实流程与定时任务。</span></div>' +
      '<div class="settings-grid">' +
        '<div class="settings-stack">' +
          '<section class="card"><div class="card-head"><div><h2 class="card-title"><span class="title-mark"></span>数据源</h2><div class="card-sub">4 个渠道 · 每个渠道 30 条模拟反馈</div></div><span class="pill teal">4 个已启用</span></div><div class="card-body">' + srcRows + '</div></section>' +
          '<section class="card"><div class="card-head"><div><h2 class="card-title"><span class="title-mark"></span>更新与提醒</h2><div class="card-sub">每日 2 个批次 · 只提醒还没处理完的反馈</div></div><span class="chip">Asia/Shanghai</span></div><div class="card-body">' +
            '<div class="time-grid">' +
              '<div class="time-card' + (st.schedules['09:30'] ? '' : ' off') + '"><div><div class="time-value">09:30</div><div class="time-label">早间批次</div><div class="time-help">每天 · 群机器人提醒</div></div>' + sw('schedule', '09:30', st.schedules['09:30'], '启用 09:30 早间批次') + '</div>' +
              '<div class="time-card' + (st.schedules['17:30'] ? '' : ' off') + '"><div><div class="time-value">17:30</div><div class="time-label">晚间批次</div><div class="time-help">每天 · 群机器人提醒</div></div>' + sw('schedule', '17:30', st.schedules['17:30'], '启用 17:30 晚间批次') + '</div>' +
            '</div>' +
            '<div class="schedule-note">' + ico('clock') + '每天 09:30 与 17:30（Asia/Shanghai）· 提醒范围：process_status = 待处理 / 处理中</div>' +
            '<div class="divider"></div>' +
            '<div class="setting-row"><div><div class="setting-name">只提醒未处理反馈</div><div class="setting-desc">已处理的反馈不再重复提醒；记录 last_reminded_at。</div></div>' + sw('flag', 'remindUnprocessed', st.remindUnprocessed, '只提醒未处理反馈') + '</div>' +
            '<div class="setting-row"><div><div class="setting-name">高退款风险必须人工复核</div><div class="setting-desc">needs_human_review 强制为 true，人工确认前不视为完成。</div></div>' + sw('flag', 'highRiskReview', st.highRiskReview, '高退款风险必须人工复核') + '</div>' +
          '</div></section>' +
        '</div>' +
        '<div class="settings-stack">' +
          '<section class="card"><div class="card-head"><div><h2 class="card-title"><span class="title-mark"></span>协作规则</h2><div class="card-sub">无论开关怎么配，这四条始终生效</div></div><span class="pill neutral">系统强制</span></div><div class="card-body">' +
            '<div class="static-rule">' + ico('shield') + '<span><b>先校验再写回</b>：必填 / 枚举 / 组号字典 / 责任人全部通过才落表。</span></div>' +
            '<div class="static-rule">' + ico('shield') + '<span><b>AI 原始值不可改</b>：人工只改 final_*，并保留 AI 原值和修改原因。</span></div>' +
            '<div class="static-rule">' + ico('refresh') + '<span><b>feedback_uid 幂等</b>：重跑 upsert，不新增重复行；新 run_id 写审计。</span></div>' +
            '<div class="static-rule">' + ico('alert') + '<span><b>失败进异常队列</b>：解析/校验/写回失败都留痕，不裸写飞书。</span></div>' +
            '<div class="notify-box"><div class="notify-target"><span class="avatar">群</span><span><b>反馈运营小组</b> · 飞书群机器人 <span class="pill amber" style="margin-left:4px">W3 接入</span></span></div><div class="setting-desc">提醒内容只含摘要与链接，不贴原始敏感信息。</div></div>' +
          '</div></section>' +
          '<section class="card"><div class="card-head"><div><h2 class="card-title"><span class="title-mark"></span>演示运行记录</h2><div class="card-sub">静态示例 · 非真实运行日志</div></div></div><div class="card-body"><div class="run-list">' +
            '<div class="run-row"><span class="run-check">' + ico('check') + '</span><span class="run-main"><span class="run-title">自动更新 · 演示成功</span><span class="run-sub">120 条反馈 · 31 个问题组</span></span><span class="run-time">今天 09:30</span></div>' +
            '<div class="run-row"><span class="run-check">' + ico('check') + '</span><span class="run-main"><span class="run-title">自动更新 · 演示成功</span><span class="run-sub">120 条反馈 · 31 个问题组</span></span><span class="run-time">昨天 17:30</span></div>' +
          '</div></div></section>' +
        '</div>' +
      '</div>';
  }

  // ---------- not found ----------
  function notFoundPage(what, detail, href) {
    return '<div class="card" style="margin-top:18px"><div class="not-found"><h2>没有找到' + esc(what) + '</h2><p>' + esc(detail || '请检查链接后重试。') + '</p><a class="btn primary" href="' + esc(href || '#/dashboard') + '">返回工作台</a></div></div>';
  }

  // ---------- routing / render ----------
  function parseHash() {
    let raw = location.hash.replace(/^#\/?/, '');
    if (!raw) raw = 'dashboard';
    const parts = raw.split('?')[0].split('/').filter(Boolean).map(function (s) {
      try { return decodeURIComponent(s); } catch (e) { return s; }
    });
    return { page: parts[0] || 'dashboard', param: parts[1] || null };
  }

  function render() {
    const route = parseHash();
    state.route = route;
    if (route.page !== 'groups') {
      state.lastGroup = null;
      state.groupGid = null;
      state.groupQuery = '';
      state.groupSelected.clear();
    }
    if (route.page !== 'detail') {
      state.detailUid = null;
      state.detailDraft = null;
      state.detailReason = '';
    }
    let content;
    let docTitle = '回响 FeedbackLoop · 多渠道反馈工作台（演示原型）';
    switch (route.page) {
      case 'dashboard':
        content = dashboardPage(); docTitle = '工作台 · 回响 FeedbackLoop（演示原型）'; break;
      case 'inbox':
        content = inboxPage(); docTitle = '反馈列表 · 回响 FeedbackLoop（演示原型）'; break;
      case 'detail':
        content = detailPage(route.param || ''); docTitle = '反馈复核 · ' + (route.param || '') + ' · 回响'; break;
      case 'groups':
        content = groupsPage(route.param); docTitle = '问题组 · 回响 FeedbackLoop（演示原型）'; break;
      case 'exceptions':
        content = exceptionsPage(); docTitle = '异常队列 · 回响 FeedbackLoop（演示原型）'; break;
      case 'settings':
        content = settingsPage(); docTitle = '自动更新设置 · 回响 FeedbackLoop（演示原型）'; break;
      default:
        content = notFoundPage('这个页面', '路径：' + route.page + '。可以回到工作台继续浏览。');
    }
    document.title = docTitle;
    document.getElementById('app').innerHTML = sidebar(route) + '<div class="main">' + topbar(route) + '<main id="view-root" class="view-root" tabindex="-1">' + content + '</main></div>';
    if (route.page === 'detail') {
      // initialise dirty-state UI safely (fields are already rendered from the draft)
      const btn = document.getElementById('detail-save-btn');
      if (btn && btn.disabled) btn.setAttribute('aria-disabled', 'true');
    }
  }

  // ---------- actions ----------
  function saveDetail() {
    const item = detailItem();
    if (!item || !state.detailDraft) return;
    const dirty = isDetailDirty();
    if (!dirty) {
      if (item.status !== '待复核') {
        toast('当前没有需要保存的修改。', 'error'); return;
      }
      item.status = '已确认';
      state.logs.unshift({ ts: nowString(), actor: '产品实习生', uid: item.uid, action: '确认无修改', detail: '确认 AI 建议：' + item.final.problem_type + ' / ' + item.final.refund_risk + '风险 / ' + item.final.owner_team + ' / ' + item.final.group_id });
      toast('已确认无修改，复核状态更新为「已确认」（原型内存）。');
      render();
      return;
    }
    const reasonEl = document.getElementById('detail-reason');
    const reason = (reasonEl ? reasonEl.value : state.detailReason).trim();
    if (!reason) {
      if (reasonEl) { reasonEl.classList.add('invalid'); reasonEl.focus(); }
      toast('修改了 AI 建议，请填写修改原因（必填）。', 'error');
      return;
    }
    const d = state.detailDraft;
    if (data.typeOrder.indexOf(d.problem_type) === -1 || data.riskOrder.indexOf(d.refund_risk) === -1 || data.ownerOrder.indexOf(d.owner_team) === -1) {
      toast('字段值不在允许的枚举范围内，请检查。', 'error'); return;
    }
    const g = findGroup(d.group_id);
    if (!g) { toast('问题组号不在当前有效字典中，请选择有效组。', 'error'); return; }
    if (g.archived) { toast('该问题组已停用，请选择其他有效组。', 'error'); return; }
    const labels = { problem_type: '问题类型', refund_risk: '退款风险', owner_team: '责任团队', group_id: '问题组' };
    const changes = [];
    ['problem_type', 'refund_risk', 'owner_team', 'group_id'].forEach(function (k) {
      if (d[k] !== item.final[k]) changes.push(labels[k] + '：' + item.final[k] + ' → ' + d[k]);
    });
    item.final = Object.assign({}, d);
    item.status = '已修改';
    state.logs.unshift({ ts: nowString(), actor: '产品实习生', uid: item.uid, action: '人工修改并保存', detail: changes.join('；') + '。原因：' + reason });
    state.detailReason = '';
    toast('复核已保存：状态更新为「已修改」，AI 原始值已保留（原型内存）。');
    render();
  }

  function openMoveModal() {
    const cur = findGroup(state.groupGid);
    if (!cur) return;
    const selected = Array.from(state.groupSelected).filter(function (uid) { return groupItems(cur.id).some(function (f) { return f.uid === uid; }); });
    if (!selected.length) { toast('请先在组内反馈列表中勾选要移动的反馈。', 'error'); return; }
    const targets = activeGroups().filter(function (g) { return g.id !== cur.id && !g.pending; }).sort(function (a, b) { return a.id.localeCompare(b.id); });
    if (!targets.length) { toast('没有其他可用的有效问题组。', 'error'); return; }
    const opts = targets.map(function (g) {
      return '<option value="' + esc(g.id) + '">' + esc(g.id + ' · ' + g.title + '（' + g.type + ' / ' + g.owner + '）') + '</option>';
    }).join('');
    openModal({
      eyebrow: '移组 · MOVE FEEDBACK',
      title: '移动 ' + selected.length + ' 条反馈',
      body: '<div class="modal-note">从 <b>' + esc(cur.id) + '</b> 移出：<span class="mono">' + esc(selected.join('、')) + '</span>。保存后会同步目标组的主类型 / 主团队。</div>' +
        '<label class="modal-field"><span>目标问题组</span><select id="modal-move-target" class="control">' + opts + '</select></label>' +
        '<label class="modal-field"><span>修改原因（必填）</span><textarea id="modal-move-reason" class="control" rows="3" placeholder="例：这几条实际都在报重复扣款，应归 G02"></textarea></label>',
      footer: '<button class="btn ghost" type="button" data-close-modal="button">取消</button><button class="btn primary" type="button" data-confirm="move">确认移组</button>'
    });
  }

  function confirmMove() {
    const cur = findGroup(state.groupGid);
    const targetEl = document.getElementById('modal-move-target');
    const reasonEl = document.getElementById('modal-move-reason');
    if (!cur || !targetEl) return;
    const tg = findGroup(targetEl.value);
    const reason = reasonEl.value.trim();
    if (!reason) { reasonEl.classList.add('invalid'); reasonEl.focus(); toast('请填写修改原因（必填）。', 'error'); return; }
    if (!tg || tg.archived) { toast('目标问题组不可用，请重新选择。', 'error'); return; }
    const selected = Array.from(state.groupSelected).filter(function (uid) { return groupItems(cur.id).some(function (f) { return f.uid === uid; }); });
    if (!selected.length) { toast('没有选中要移动的反馈。', 'error'); return; }
    let moved = 0;
    data.feedbacks.forEach(function (f) {
      if (selected.indexOf(f.uid) !== -1) {
        f.final.problem_type = tg.type;
        f.final.owner_team = tg.owner;
        f.final.group_id = tg.id;
        f.status = '已修改';
        moved += 1;
      }
    });
    state.logs.unshift({ ts: nowString(), actor: '产品实习生', scope: 'group', gid: tg.id, fromGid: cur.id, uids: selected.slice(), action: '移组', detail: '将 ' + moved + ' 条反馈从 ' + cur.id + ' 移至 ' + tg.id + '（同步主类型 ' + tg.type + ' / 主团队 ' + tg.owner + '）。UID：' + selected.join('、') + '。原因：' + reason });
    state.groupSelected.clear();
    closeModal();
    toast('已移动 ' + moved + ' 条反馈到 ' + tg.id + '（原型内存）。');
    render();
  }

  function openMergeModal() {
    const cur = findGroup(state.groupGid);
    if (!cur) return;
    const count = groupItems(cur.id).length;
    if (!count) { toast('这个组里没有可以合并的反馈。', 'error'); return; }
    const targets = activeGroups().filter(function (g) { return g.id !== cur.id && !g.pending; }).sort(function (a, b) { return a.id.localeCompare(b.id); });
    if (!targets.length) { toast('没有其他可用的有效问题组。', 'error'); return; }
    const opts = targets.map(function (g) {
      return '<option value="' + esc(g.id) + '">' + esc(g.id + ' · ' + g.title + '（' + g.type + ' / ' + g.owner + '）') + '</option>';
    }).join('');
    openModal({
      eyebrow: '合并 · MERGE GROUP',
      title: '将 ' + cur.id + ' 合并到另一个组',
      wide: true,
      body: '<div class="modal-note warn">将把 <b>' + esc(cur.id) + '《' + esc(cur.title) + '》</b>的 <b>' + count + ' 条</b>反馈全部迁入目标组；原组停用但保留历史 group_id，操作写入变更记录（原型内不可撤销）。</div>' +
        '<label class="modal-field"><span>目标问题组</span><select id="modal-merge-target" class="control">' + opts + '</select></label>' +
        '<label class="modal-field"><span>合并原因（必填）</span><textarea id="modal-merge-reason" class="control" rows="3" placeholder="例：两条组都在描述重复扣款，症状与处理动作相同"></textarea></label>',
      footer: '<button class="btn ghost" type="button" data-close-modal="button">取消</button><button class="btn primary" type="button" data-confirm="merge">确认合并</button>'
    });
  }

  function confirmMerge() {
    const cur = findGroup(state.groupGid);
    const targetEl = document.getElementById('modal-merge-target');
    const reasonEl = document.getElementById('modal-merge-reason');
    if (!cur || !targetEl) return;
    const tg = findGroup(targetEl.value);
    const reason = reasonEl.value.trim();
    if (!reason) { reasonEl.classList.add('invalid'); reasonEl.focus(); toast('请填写合并原因（必填）。', 'error'); return; }
    if (!tg || tg.archived) { toast('目标问题组不可用，请重新选择。', 'error'); return; }
    const affected = groupItems(cur.id);
    affected.forEach(function (f) {
      f.final.problem_type = tg.type;
      f.final.owner_team = tg.owner;
      f.final.group_id = tg.id;
      f.status = '已修改';
    });
    cur.archived = true;
    cur.mergedInto = tg.id;
    state.logs.unshift({ ts: nowString(), actor: '产品实习生', scope: 'group', gid: tg.id, fromGid: cur.id, uids: affected.map(function (f) { return f.uid; }), action: '合并问题组', detail: cur.id + '《' + cur.title + '》合并到 ' + tg.id + '《' + tg.title + '》：' + affected.length + ' 条反馈迁移，原组停用并保留历史。原因：' + reason });
    state.groupSelected.clear();
    state.lastGroup = null;
    closeModal();
    toast('已将 ' + cur.id + ' 合并到 ' + tg.id + '（原型内存）。');
    const hash = '#/groups/' + tg.id;
    if (location.hash === hash) render(); else location.hash = hash;
  }

  function openSplitModal() {
    const cur = findGroup(state.groupGid);
    if (!cur) return;
    const selected = Array.from(state.groupSelected).filter(function (uid) { return groupItems(cur.id).some(function (f) { return f.uid === uid; }); });
    if (!selected.length) { toast('请先在组内反馈列表中勾选要拆分的反馈。', 'error'); return; }
    const newId = nextGroupId();
    openModal({
      eyebrow: '拆分 · SPLIT NEW GROUP',
      title: '拆分为新组',
      wide: true,
      body: '<div class="modal-note">从 <b>' + esc(cur.id) + '</b> 拆出 <b>' + selected.length + ' 条</b>：<span class="mono">' + esc(selected.join('、')) + '</span>。新组号自动分配为 <b>' + esc(newId) + '</b>，先标记「待登记」。</div>' +
        '<label class="modal-field"><span>新组标题（必填，≤20 字）</span><input id="modal-split-title" class="control" maxlength="20" placeholder="用「对象/场景 + 现象」描述，例：重复扣款 / 支付状态异常"></label>' +
        '<div style="display:grid;grid-template-columns:1fr 1fr;gap:12px">' +
          '<label class="modal-field"><span>主类型</span><select id="modal-split-type" class="control">' + optionList(data.typeOrder, cur.type) + '</select></label>' +
          '<label class="modal-field"><span>主团队</span><select id="modal-split-owner" class="control">' + optionList(data.ownerOrder, cur.owner) + '</select></label>' +
        '</div>' +
        '<label class="modal-field"><span>拆分原因（必填）</span><textarea id="modal-split-reason" class="control" rows="3" placeholder="例：这几条实际是另一个独立症状，不应与主组混在一起"></textarea></label>',
      footer: '<button class="btn ghost" type="button" data-close-modal="button">取消</button><button class="btn primary" type="button" data-confirm="split">创建待登记组</button>'
    });
  }

  function confirmSplit() {
    const cur = findGroup(state.groupGid);
    const titleEl = document.getElementById('modal-split-title');
    const typeEl = document.getElementById('modal-split-type');
    const ownerEl = document.getElementById('modal-split-owner');
    const reasonEl = document.getElementById('modal-split-reason');
    if (!cur) return;
    const title = titleEl.value.trim();
    const reason = reasonEl.value.trim();
    if (!title) { titleEl.classList.add('invalid'); titleEl.focus(); toast('请填写新组标题。', 'error'); return; }
    if (title.length > 20) { titleEl.classList.add('invalid'); titleEl.focus(); toast('新组标题请控制在 20 字以内。', 'error'); return; }
    if (!reason) { reasonEl.classList.add('invalid'); reasonEl.focus(); toast('请填写拆分原因（必填）。', 'error'); return; }
    const selected = Array.from(state.groupSelected).filter(function (uid) { return groupItems(cur.id).some(function (f) { return f.uid === uid; }); });
    if (!selected.length) { toast('没有选中要拆分的反馈。', 'error'); return; }
    const newId = nextGroupId();
    const ng = { id: newId, title: title, type: typeEl.value, owner: ownerEl.value, desc: '由 ' + cur.id + ' 拆分的新组（待登记，原型演示）。', pending: true };
    data.groups.push(ng);
    selected.forEach(function (uid) {
      const f = data.feedbacks.find(function (x) { return x.uid === uid; });
      if (f) {
        f.final.problem_type = ng.type;
        f.final.owner_team = ng.owner;
        f.final.group_id = newId;
        f.status = '已修改';
      }
    });
    state.logs.unshift({ ts: nowString(), actor: '产品实习生', scope: 'group', gid: newId, fromGid: cur.id, uids: selected.slice(), action: '拆分新组', detail: '从 ' + cur.id + '《' + cur.title + '》拆出 ' + selected.length + ' 条（' + selected.join('、') + '），创建 ' + newId + '《' + title + '》（' + ng.type + ' / ' + ng.owner + '，待登记）。原因：' + reason });
    state.groupSelected.clear();
    state.lastGroup = null;
    closeModal();
    toast('已创建 ' + newId + '（待登记）并迁入 ' + selected.length + ' 条反馈（原型内存）。');
    const hash = '#/groups/' + newId;
    if (location.hash === hash) render(); else location.hash = hash;
  }

  function registerCurrentGroup() {
    const g = findGroup(state.groupGid);
    if (!g || !g.pending) return;
    g.pending = false;
    state.logs.unshift({ ts: nowString(), actor: '产品实习生', scope: 'group', gid: g.id, action: '确认新组登记', detail: g.id + '《' + g.title + '》通过登记，进入有效组字典。' });
    toast(g.id + ' 已登记为有效问题组（原型内存）。');
    render();
  }

  function handleAction(action, el) {
    switch (action) {
      case 'reset-filters':
        state.filters = defaultFilters(); state.search = ''; state.page = 1; render(); break;
      case 'prev-page':
        state.page = Math.max(1, state.page - 1); render(); break;
      case 'next-page':
        state.page = Math.min(inboxTotalPages(), state.page + 1); render(); break;
      case 'save-detail': saveDetail(); break;
      case 'open-move': openMoveModal(); break;
      case 'open-merge': openMergeModal(); break;
      case 'open-split': openSplitModal(); break;
      case 'register-group': registerCurrentGroup(); break;
      case 'save-settings':
        toast('设置已保存（仅保存到浏览器内存；W3 接入后生效）。'); break;
      case 'test-notify':
        toast('演示模式：尚未连接飞书；W3 接入后可发送测试消息。'); break;
      case 'ex-cat':
        state.exceptionFilter = el.dataset.cat || 'all'; render(); break;
      case 'ex-detail':
        openExceptionModal(el.dataset.id); break;
      case 'ex-handle':
        openExceptionModal(el.dataset.id); break;
      default: break;
    }
  }

  function handleConfirm(kind, el) {
    if (kind === 'move') confirmMove();
    else if (kind === 'merge') confirmMerge();
    else if (kind === 'split') confirmSplit();
    else if (kind === 'exception') {
      const x = data.exceptions.find(function (y) { return y.id === el.dataset.id; });
      if (!x) return;
      x.resolved = true;
      state.logs.unshift({ ts: nowString(), actor: '产品实习生', scope: 'exception', action: '处理异常（演示）', detail: x.id + '：' + x.title + ' → 按建议处置「' + x.actionLabel + '」（原型内存）。' });
      closeModal();
      toast('已按建议处理该异常（原型演示，不调用真实服务）。');
      render();
    }
  }

  // ---------- event delegation ----------
  document.addEventListener('click', function (e) {
    if (e.target.classList && e.target.classList.contains('modal-backdrop')) { closeModal(); return; }
    const closer = e.target.closest('[data-close-modal="button"]');
    if (closer) { closeModal(); return; }
    const confirmEl = e.target.closest('[data-confirm]');
    if (confirmEl) { handleConfirm(confirmEl.dataset.confirm, confirmEl); return; }
    const skip = e.target.closest('.skip-link');
    if (skip) { e.preventDefault(); const m = document.getElementById('view-root'); if (m) m.focus(); return; }
    const actEl = e.target.closest('[data-action]');
    if (actEl) {
      if (actEl.tagName === 'A' && actEl.getAttribute('href') && actEl.dataset.action === '') { /* noop */ }
      handleAction(actEl.dataset.action, actEl);
      return;
    }
    const preset = e.target.closest('[data-preset]');
    if (preset) {
      const val = preset.dataset.preset;
      const idx = val.indexOf(':');
      const k = idx === -1 ? val : val.slice(0, idx);
      const v = idx === -1 ? '' : val.slice(idx + 1);
      state.filters = defaultFilters();
      state.search = '';
      if (k === 'status' || k === 'risk' || k === 'type' || k === 'channel' || k === 'owner') state.filters[k] = v;
      state.page = 1;
      if (location.hash === '#/inbox' || location.hash === '#/inbox/') { e.preventDefault(); render(); }
      return;
    }
    const tr = e.target.closest('tr[data-uid]');
    if (tr) { location.hash = '#/detail/' + encodeURIComponent(tr.dataset.uid); return; }
  });

  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') { closeModal(); return; }
    if ((e.key === 'Enter' || e.key === ' ') && e.target && e.target.matches && e.target.matches('tr[data-uid]')) {
      e.preventDefault();
      location.hash = '#/detail/' + encodeURIComponent(e.target.dataset.uid);
    }
  });

  document.addEventListener('input', function (e) {
    const t = e.target;
    if (t.id === 'inbox-search') {
      state.search = t.value; state.page = 1; renderInboxRows();
    } else if (t.id === 'group-search') {
      state.groupQuery = t.value; renderGroupList();
    } else if (t.id === 'detail-reason') {
      state.detailReason = t.value;
      t.classList.remove('invalid');
    }
  });

  document.addEventListener('change', function (e) {
    const t = e.target;
    if (t.matches('[data-filter]')) {
      state.filters[t.dataset.filter] = t.value;
      state.page = 1;
      renderInboxRows();
      return;
    }
    if (t.matches('input[data-setting]')) {
      const kind = t.dataset.setting;
      const key = t.dataset.key;
      if (kind === 'source') state.settings.sources[key] = t.checked;
      else if (kind === 'schedule') {
        state.settings.schedules[key] = t.checked;
        const card = t.closest('.time-card');
        if (card) card.classList.toggle('off', !t.checked);
      } else if (kind === 'flag') state.settings[key] = t.checked;
      return;
    }
    if (t.matches('[data-group-check]')) {
      const uid = t.dataset.groupCheck;
      if (t.checked) state.groupSelected.add(uid); else state.groupSelected.delete(uid);
      render();
      return;
    }
    if (t.matches('[data-group-select-all]')) {
      const g = findGroup(state.groupGid);
      if (!g) return;
      if (t.checked) groupItems(g.id).forEach(function (f) { state.groupSelected.add(f.uid); });
      else state.groupSelected.clear();
      render();
      return;
    }
    if (t.matches('input[name="detail-risk"]')) {
      if (state.detailDraft) {
        state.detailDraft.refund_risk = t.value;
        updateDetailDirty();
      }
      return;
    }
    if (t.id === 'detail-type' || t.id === 'detail-owner' || t.id === 'detail-group') {
      if (!state.detailDraft) return;
      const map = { 'detail-type': 'problem_type', 'detail-owner': 'owner_team', 'detail-group': 'group_id' };
      const key = map[t.id];
      state.detailDraft[key] = t.value;
      if (t.id === 'detail-group') {
        const g = findGroup(t.value);
        if (g) {
          state.detailDraft.problem_type = g.type;
          state.detailDraft.owner_team = g.owner;
          const typeEl = document.getElementById('detail-type');
          const ownerEl = document.getElementById('detail-owner');
          if (typeEl) typeEl.value = g.type;
          if (ownerEl) ownerEl.value = g.owner;
          toast('已按 ' + g.id + ' 的主口径同步问题类型与责任团队。');
        }
      }
      updateDetailDirty();
      return;
    }
  });

  window.addEventListener('hashchange', function () {
    closeModal();
    render();
    window.scrollTo({ top: 0, behavior: 'instant' in document.documentElement.style ? 'instant' : 'auto' });
  });

  render();
})();
