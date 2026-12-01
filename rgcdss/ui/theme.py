"""
rgcdss/ui/theme.py
------------------
Clinical design tokens and the global stylesheet. Colours were chosen for WCAG 2.1 AA contrast of
text on its background (>= 4.5:1); status is always conveyed by icon + text, never by colour alone.
Animations are short, purposeful and disabled under `prefers-reduced-motion`.
"""

PALETTE = {
    "ink": "#0B2545",        # headings
    "text": "#1F2A37",
    "muted": "#4B5B6B",
    "line": "#D5DEE6",
    "canvas": "#F4F7F9",
    "surface": "#FFFFFF",
    "teal": "#0F766E",       # primary / brand
    "teal_deep": "#0A5650",
    "teal_soft": "#E3F2EF",
    "blue": "#1D5FA0",
    "blue_soft": "#E8F1FA",
    "green": "#146C43",
    "green_soft": "#E7F4EC",
    "amber": "#8A5A00",
    "amber_soft": "#FFF4DE",
    "red": "#B42318",
    "red_soft": "#FDECEA",
    "violet": "#5B3CC4",     # UNKNOWN (missing / unverified data)
    "violet_soft": "#EFEAFD",
    "grey": "#8492A6",
}

STATUS_COLOURS = {
    "SAFE": PALETTE["green"], "UNSAFE": PALETTE["red"], "UNKNOWN": PALETTE["violet"],
    "PRIMARY_VERIFIED": PALETTE["green"], "SUBSTITUTION_CANDIDATES": PALETTE["amber"], "CRISIS_ESCALATION": PALETTE["red"],
}

CHART_COLOURS = {
    "tier": "#0B2545", "safety": "#146C43", "fresh": "#1D5FA0",
    "ACTIONABLE": "#146C43", "ESCALATE": "#1D5FA0", "NONE": "#8492A6", "NON-ACTIONABLE": "#B42318",
}

CSS = """
<style>
:root{
 --ink:%(ink)s;--text:%(text)s;--muted:%(muted)s;--line:%(line)s;--canvas:%(canvas)s;--surface:%(surface)s;
 --teal:%(teal)s;--teal-deep:%(teal_deep)s;--teal-soft:%(teal_soft)s;--blue:%(blue)s;--blue-soft:%(blue_soft)s;
 --green:%(green)s;--green-soft:%(green_soft)s;--amber:%(amber)s;--amber-soft:%(amber_soft)s;--red:%(red)s;--red-soft:%(red_soft)s;
 --violet:%(violet)s;--violet-soft:%(violet_soft)s;--grey:%(grey)s;
 --radius:12px;--shadow:0 1px 2px rgba(16,24,40,.05),0 1px 3px rgba(16,24,40,.06);
 --font:"Inter","Segoe UI","Helvetica Neue",Arial,system-ui,sans-serif;
}
html,body,.stApp{font-family:var(--font);}
.stApp{background:var(--canvas);color:var(--text);}
[data-testid="stHeader"]{background:rgba(244,247,249,.85);backdrop-filter:blur(6px);}
.block-container{padding-top:3.6rem;padding-bottom:3rem;max-width:1480px;}
h1,h2,h3,h4,h5{color:var(--ink);letter-spacing:-.01em;}

/* ---------------- sidebar ---------------- */
[data-testid="stSidebar"]{background:linear-gradient(185deg,var(--teal) 0%%,var(--teal-deep) 100%%);border-right:none;}
[data-testid="stSidebar"] *{color:#FFFFFF;}
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] code{background:rgba(255,255,255,.16);border-radius:4px;}
.brand{display:flex;gap:.7rem;align-items:center;margin:.1rem 0 1rem 0;}
.brand-mark{width:42px;height:42px;border-radius:12px;background:rgba(255,255,255,.16);display:flex;align-items:center;justify-content:center;}
.brand-title{font-weight:800;font-size:1.06rem;line-height:1.15;}
.brand-sub{font-size:.74rem;opacity:.88;line-height:1.25;}
.side-label{font-size:.7rem;letter-spacing:.1em;text-transform:uppercase;font-weight:800;opacity:.8;margin:.9rem 0 .35rem .1rem;}
.side-sep{height:1px;background:rgba(255,255,255,.25);margin:.9rem 0 .8rem 0;}
.side-ctx{background:rgba(255,255,255,.10);border:1px solid rgba(255,255,255,.25);border-radius:10px;padding:.55rem .7rem;font-size:.78rem;line-height:1.45;}
.side-ctx b{font-weight:750;}
.side-foot{font-size:.72rem;opacity:.85;margin-top:1rem;line-height:1.35;}
[data-testid="stSidebar"] [data-testid="stElementContainer"],[data-testid="stSidebar"] [data-testid="stButton"]{width:100%%!important;max-width:100%%!important;}
[data-testid="stSidebar"] [data-testid="stButton"] button{width:100%%!important;justify-content:flex-start;border-radius:10px;font-weight:650;
  background:transparent;border:1px solid transparent;color:#FFFFFF;padding:.6rem .9rem;min-height:2.6rem;transition:background .15s ease,border-color .15s ease,transform .15s ease;}
[data-testid="stSidebar"] [data-testid="stButton"] button p{color:inherit!important;text-align:left;width:100%%;margin:0;}
[data-testid="stSidebar"] [data-testid="stButton"] button>div{justify-content:flex-start!important;width:100%%;}
[data-testid="stSidebar"] [data-testid="stButton"] button [data-testid="stMarkdownContainer"]{width:100%%;text-align:left;}
[data-testid="stSidebar"] [data-testid="stButton"] button:hover{background:rgba(255,255,255,.14);border-color:rgba(255,255,255,.3);transform:translateX(2px);}
[data-testid="stSidebar"] [class*="st-key-nav_"]{margin-bottom:-.35rem;}
[data-testid="stSidebar"] [class*="st-key-nav_"] button[kind="primary"],
[data-testid="stSidebar"] [class*="st-key-nav_"] [data-testid="stBaseButton-primary"]{background:#FFFFFF!important;border-color:#FFFFFF!important;box-shadow:0 2px 10px rgba(0,0,0,.18);}
[data-testid="stSidebar"] [class*="st-key-nav_"] button[kind="primary"] p,
[data-testid="stSidebar"] [class*="st-key-nav_"] [data-testid="stBaseButton-primary"] p{color:var(--teal-deep)!important;font-weight:800;}
[data-testid="stSidebar"] [class*="st-key-open_settings"] button{border:1px dashed rgba(255,255,255,.65);}

/* ---------------- page header ---------------- */
.ribbon{display:flex;gap:.6rem;align-items:center;background:var(--blue-soft);border:1px solid #C8DAEC;color:#123A63;border-radius:10px;padding:.5rem .8rem;font-size:.84rem;margin-bottom:.9rem;}
.ribbon b{font-weight:750;}
.page-head{display:flex;justify-content:space-between;align-items:flex-end;gap:1rem;flex-wrap:wrap;margin:.1rem 0 .4rem 0;}
.page-title{font-size:1.75rem;font-weight:800;color:var(--ink);line-height:1.15;margin:0;}
.page-sub{color:var(--muted);font-size:.95rem;margin:.25rem 0 0 0;max-width:980px;}
.pill{display:inline-flex;align-items:center;gap:.3rem;font-size:.74rem;font-weight:750;border-radius:999px;padding:.16rem .62rem;border:1px solid var(--line);background:var(--surface);color:var(--muted);}
.pill-teal{background:var(--teal-soft);border-color:#B9DDD6;color:var(--teal-deep);}
.ctx-row{display:flex;flex-wrap:wrap;gap:.4rem;margin:.55rem 0 1rem 0;}
.chip{display:inline-flex;align-items:center;gap:.3rem;font-size:.8rem;border:1px solid var(--line);background:var(--surface);color:var(--text);border-radius:8px;padding:.18rem .55rem;}
.chip b{font-weight:700;}
.chip-warn{background:var(--amber-soft);border-color:#EED29A;color:#5E3E00;}
.chip-bad{background:var(--red-soft);border-color:#F3C3BE;color:#7A1712;}
.chip-unknown{background:var(--violet-soft);border-color:#D4C8F7;color:#3B2585;}
.chip-ok{background:var(--green-soft);border-color:#B9DEC8;color:#0E4D30;}
.chip-info{background:var(--blue-soft);border-color:#C8DAEC;color:#123A63;}

/* ---------------- cards ---------------- */
.card{background:var(--surface);border:1px solid var(--line);border-radius:var(--radius);padding:1rem 1.1rem;box-shadow:var(--shadow);margin-bottom:.8rem;}
.card h4{margin:0 0 .4rem 0;font-size:1rem;}
.muted{color:var(--muted);font-size:.86rem;}
.section-title{font-size:.78rem;letter-spacing:.09em;text-transform:uppercase;font-weight:800;color:var(--muted);margin:1.1rem 0 .5rem 0;}

.status{display:flex;gap:1rem;align-items:flex-start;border-radius:14px;padding:1.05rem 1.2rem;margin:.2rem 0 1rem 0;box-shadow:var(--shadow);animation:rise .35s ease-out both;}
.status-icon{width:46px;height:46px;border-radius:12px;display:flex;align-items:center;justify-content:center;font-size:1.5rem;flex:none;background:rgba(255,255,255,.65);}
.status-kicker{font-size:.72rem;letter-spacing:.08em;text-transform:uppercase;font-weight:800;opacity:.9;}
.status-head{font-size:1.15rem;font-weight:800;margin:.1rem 0 .2rem 0;}
.status-next{font-size:.92rem;}
.status-safe{background:var(--green-soft);border:1px solid #B9DEC8;border-left:6px solid var(--green);color:#0E4D30;}
.status-sub{background:var(--amber-soft);border:1px solid #EED29A;border-left:6px solid #B7791F;color:#5E3E00;}
.status-crisis{background:var(--red-soft);border:1px solid #F3C3BE;border-left:6px solid var(--red);color:#7A1712;}

/* decision pipeline (stepper) */
.pipe{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:.6rem;margin:.2rem 0 1rem 0;}
.pipe-step{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:.75rem .85rem;position:relative;box-shadow:var(--shadow);animation:rise .35s ease-out both;}
.pipe-step:nth-child(2){animation-delay:.05s}.pipe-step:nth-child(3){animation-delay:.1s}.pipe-step:nth-child(4){animation-delay:.15s}
.pipe-step:not(:last-child)::after{content:"›";position:absolute;right:-.55rem;top:50%%;transform:translateY(-50%%);font-size:1.3rem;color:var(--grey);z-index:2;}
.pipe-k{font-size:.72rem;letter-spacing:.07em;text-transform:uppercase;font-weight:800;color:var(--muted);}
.pipe-n{font-size:1.75rem;font-weight:800;color:var(--ink);line-height:1.1;margin:.15rem 0;}
.pipe-d{font-size:.78rem;color:var(--muted);}
.pipe-bar{height:6px;border-radius:99px;background:#EDF1F5;overflow:hidden;margin-top:.45rem;}
.pipe-bar>span{display:block;height:100%%;border-radius:99px;background:var(--teal);transform-origin:left;animation:grow .6s ease-out both;}

/* ranked option card */
.opt{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:.85rem 1rem;margin-bottom:.65rem;box-shadow:var(--shadow);animation:rise .3s ease-out both;transition:box-shadow .15s ease,transform .15s ease;}
.opt:hover{box-shadow:0 4px 14px rgba(16,24,40,.08);transform:translateY(-1px);}
.opt-head{display:flex;align-items:center;gap:.6rem;flex-wrap:wrap;}
.rank{background:var(--ink);color:#fff;border-radius:8px;padding:.12rem .55rem;font-weight:800;font-size:.9rem;}
.opt-name{font-weight:800;font-size:1.02rem;color:var(--ink);}
.opt-score{margin-left:auto;font-weight:800;color:var(--ink);font-variant-numeric:tabular-nums;}
.opt-reg{font-size:.82rem;color:var(--muted);margin:.25rem 0 .55rem 0;}
.stack{display:flex;height:12px;border-radius:99px;overflow:hidden;background:#EDF1F5;}
.stack>span{display:block;height:100%%;animation:grow .6s ease-out both;transform-origin:left;}
.legend{display:flex;gap:.8rem;flex-wrap:wrap;font-size:.76rem;color:var(--muted);margin-top:.4rem;}
.legend i{display:inline-block;width:.62rem;height:.62rem;border-radius:3px;margin-right:.3rem;vertical-align:-1px;}
.tags{margin-top:.45rem;display:flex;flex-wrap:wrap;gap:.35rem;}

/* blocked item */
.blk{border:1px solid var(--line);border-left:5px solid var(--red);background:var(--surface);border-radius:10px;padding:.6rem .8rem;margin-bottom:.55rem;animation:rise .3s ease-out both;}
.blk-unknown{border-left-color:var(--violet);}
.blk-res{border-left-color:#B7791F;}
.blk-name{font-weight:800;color:var(--ink);}
.blk ul{margin:.3rem 0 0 1.1rem;padding:0;font-size:.86rem;}
.blk code{font-size:.75rem;}

/* KPI tile */
.kpi{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:.8rem .95rem;box-shadow:var(--shadow);height:100%%;}
.kpi-k{font-size:.74rem;letter-spacing:.06em;text-transform:uppercase;font-weight:800;color:var(--muted);}
.kpi-v{font-size:1.6rem;font-weight:800;color:var(--ink);font-variant-numeric:tabular-nums;line-height:1.2;}
.kpi-d{font-size:.78rem;color:var(--muted);}

.defbox{margin-bottom:.9rem;background:var(--teal-soft);border:1px solid #B9DDD6;border-radius:10px;padding:.7rem .9rem;font-size:.86rem;color:#0B3F3B;}
.defbox b{font-weight:750;}

[data-testid="stMetric"]{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:.7rem .85rem;box-shadow:var(--shadow);}
[data-testid="stVerticalBlockBorderWrapper"]{border-color:var(--line)!important;border-radius:12px!important;}
.block-container [data-testid="stButton"] button,.block-container [data-testid="stDownloadButton"] button{border-radius:9px;font-weight:650;transition:transform .12s ease,box-shadow .12s ease;}
.block-container [data-testid="stButton"] button:active{transform:scale(.98);}
[data-testid="stTabs"] button[role="tab"][aria-selected="true"]{color:var(--ink);}
button:focus-visible,[role="tab"]:focus-visible,a:focus-visible,input:focus-visible{outline:3px solid #F5B700!important;outline-offset:2px;}

@keyframes rise{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}
@keyframes grow{from{transform:scaleX(0)}to{transform:scaleX(1)}}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important;}}
@media (max-width:1000px){.pipe{grid-template-columns:repeat(2,minmax(0,1fr));}.pipe-step::after{display:none}.page-title{font-size:1.4rem}}
@media (max-width:640px){.pipe{grid-template-columns:1fr;}.status{flex-direction:column}}
</style>
""" % PALETTE
