"""DriftGuard — Streamlit dashboard for real-time semantic drift monitoring."""

import json
import os

import httpx
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from utils import HISTORY_FILE, BASE_DIR

st.set_page_config(page_title="DriftGuard", page_icon="🛡️", layout="wide", initial_sidebar_state="expanded")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@300;400;500;700&family=Space+Mono:wght@400;700&display=swap');
*{font-family:'Space Grotesk',sans-serif;box-sizing:border-box;}
.mono{font-family:'Space Mono',monospace!important;}

/* Canvas */
html,body,.stApp,[data-testid="stAppViewContainer"],[data-testid="stMain"]{background:#131313!important;}
[data-testid="stHeader"]{background:#131313!important;border-bottom:1px solid #ffffff20;}
section[data-testid="stSidebar"]{background:#0d0d0d!important;border-right:1px solid #ffffff20!important;}
section[data-testid="stSidebar"] *{color:#949494!important;}
section[data-testid="stSidebar"] h2{color:#fff!important;font-size:11px!important;letter-spacing:1.8px!important;text-transform:uppercase!important;font-family:'Space Mono',monospace!important;}

/* Metrics */
div[data-testid="stMetric"]{background:#1a1a1a;border:1px solid #ffffff20;border-radius:20px;padding:20px!important;}
div[data-testid="stMetric"]:hover{border-color:#3cffd0;}
div[data-testid="stMetricValue"]{font-size:26px!important;font-weight:700!important;color:#fff!important;letter-spacing:-0.5px!important;}
div[data-testid="stMetricLabel"]{font-family:'Space Mono',monospace!important;font-size:10px!important;text-transform:uppercase!important;letter-spacing:1.5px!important;color:#949494!important;}

/* Buttons */
.stButton button{background:#3cffd0!important;color:#000!important;border:none!important;border-radius:24px!important;font-family:'Space Mono',monospace!important;font-size:11px!important;font-weight:700!important;letter-spacing:1.5px!important;text-transform:uppercase!important;padding:10px 24px!important;transition:all 180ms ease!important;}
.stButton button:hover{background:rgba(255,255,255,0.15)!important;color:#fff!important;box-shadow:0 0 0 1px #c2c2c2!important;}

/* Inputs */
.stTextInput input,.stSelectbox select{background:#1a1a1a!important;color:#fff!important;border:1px solid #ffffff30!important;border-radius:4px!important;font-size:14px!important;}
.stTextInput input:focus{border-color:#3cffd0!important;box-shadow:none!important;}
.stTextInput label,.stSelectbox label{font-family:'Space Mono',monospace!important;font-size:10px!important;text-transform:uppercase!important;letter-spacing:1.5px!important;color:#949494!important;}
.stSelectbox>div>div{background:#1a1a1a!important;border:1px solid #ffffff30!important;border-radius:4px!important;color:#fff!important;}

/* Textarea */
.stTextArea textarea{background:#1a1a1a!important;color:#e9e9e9!important;border:1px solid #ffffff30!important;border-radius:12px!important;font-size:13px!important;font-family:'Space Mono',monospace!important;}
.stTextArea label{font-family:'Space Mono',monospace!important;font-size:10px!important;text-transform:uppercase!important;letter-spacing:1.5px!important;color:#949494!important;}

/* Expander */
details{background:#1a1a1a!important;border:1px solid #ffffff20!important;border-radius:20px!important;}
summary{color:#949494!important;font-family:'Space Mono',monospace!important;font-size:11px!important;text-transform:uppercase!important;letter-spacing:1.5px!important;}

/* Alerts */
[data-testid="stAlert"]{border-radius:20px!important;border:1px solid!important;}

/* Headings */
h1{font-size:72px!important;font-weight:700!important;letter-spacing:-2px!important;color:#fff!important;line-height:0.9!important;}
h2{font-size:28px!important;font-weight:700!important;letter-spacing:-0.5px!important;color:#fff!important;}
h3{font-size:18px!important;font-weight:500!important;color:#fff!important;}
p,span,li{color:#e9e9e9;}

/* Dividers */
hr{border:none!important;border-top:1px solid #ffffff15!important;margin:32px 0!important;}

/* Dataframe */
[data-testid="stDataFrame"]{border:1px solid #ffffff20!important;border-radius:20px!important;overflow:hidden!important;}

/* Verdict */
.vd{border-radius:20px;padding:20px 28px;margin:16px 0;font-family:'Space Mono',monospace;font-size:14px;font-weight:700;letter-spacing:1.5px;text-transform:uppercase;border:1px solid;}
.vd-drift{background:rgba(82,0,255,0.12);border-color:#5200ff;color:#a06bff;}
.vd-clean{background:rgba(60,255,208,0.08);border-color:#3cffd0;color:#3cffd0;}

/* Eyebrow */
.eye{font-family:'Space Mono',monospace;font-size:10px;font-weight:700;letter-spacing:1.8px;text-transform:uppercase;color:#3cffd0;margin-bottom:8px;display:block;}

/* Tile */
.tile{background:#1a1a1a;border:1px solid #ffffff20;border-radius:20px;padding:24px;margin-bottom:12px;}
.tile:hover{border-color:#3cffd0;}

/* Timeline rail */
.rail-item{border-left:1px solid #3d00bf;padding-left:20px;margin-bottom:12px;}
.ts{font-family:'Space Mono',monospace;font-size:10px;color:#949494;letter-spacing:1.1px;text-transform:uppercase;}
</style>
""", unsafe_allow_html=True)

BACKEND = "http://127.0.0.1:8000"
DRIFT_PAT = "DRIFT"

def style_status(val):
    v = str(val)
    if "DRIFT" in v:
        return "color:#a06bff;font-family:Space Mono,monospace;font-size:11px;text-transform:uppercase;letter-spacing:1px;"
    if "AUTHENTIC" in v:
        return "color:#3cffd0;font-family:Space Mono,monospace;font-size:11px;text-transform:uppercase;letter-spacing:1px;"
    return ""

@st.cache_data(ttl=2)
def load_data():
    cols = ["track","timestamp","repo","pr_number","author","entropy","lines_added","structural_elements","status"]
    if not os.path.exists(HISTORY_FILE):
        return pd.DataFrame(columns=cols)
    try:
        with open(HISTORY_FILE) as f:
            data = json.load(f)
        df = pd.DataFrame(data)
        if df.empty:
            return pd.DataFrame(columns=cols)
        for col in cols:
            if col not in df.columns:
                df[col] = ("unknown_dev" if col=="author" else "code_review" if col=="track" else None)
        df["track"] = df["track"].fillna("code_review").replace("","code_review")
        df["status"] = df["status"].fillna("✅ AUTHENTIC")
        df["author"] = df["author"].fillna("unknown_dev").replace("","unknown_dev")
        for c in ["lines_added","structural_elements","entropy"]:
            df[c] = pd.to_numeric(df[c],errors="coerce").fillna(0)
        return df
    except Exception as e:
        st.error(f"Error: {e}")
        return pd.DataFrame(columns=cols)

TRACK_MAP = {"Code Review (GitHub)":"code_review","Comms (Slack)":"comms","Docs & KBs (Markdown)":"docs_kb"}

# ── Sidebar ───────────────────────────────────────────────────────────────────
st.sidebar.markdown("<h2>DriftGuard</h2>", unsafe_allow_html=True)
if st.sidebar.button("↺ REFRESH"):
    st.cache_data.clear(); st.rerun()
st.sidebar.markdown("---")
track_filter = st.sidebar.selectbox("Filter Track", ["All Tracks","Code Review (GitHub)","Comms (Slack)","Docs & KBs (Markdown)"])
st.sidebar.markdown("---")
st.sidebar.markdown("<span style='font-family:Space Mono,monospace;font-size:10px;letter-spacing:1.5px;text-transform:uppercase;color:#3cffd0'>Backend :8000 · Dashboard :8501</span>", unsafe_allow_html=True)

# ── Hero ──────────────────────────────────────────────────────────────────────
st.markdown("<span class='eye'>Semantic Drift Detection Engine</span>", unsafe_allow_html=True)
st.title("DriftGuard")
st.markdown("<p style='color:#949494;font-size:16px;line-height:1.6;max-width:600px;margin-top:-16px'>5-Factor slop detection across GitHub PRs, Slack comms, and Markdown docs — powered by entropy, compression, TTR, and filler analysis.</p>", unsafe_allow_html=True)
st.markdown("---")

# ═══════════════════════════════════════════════════════════════════════════════
# §1  LIVE GITHUB AUDITOR  (Smart URL — unified REPO / PR flow)
# ═══════════════════════════════════════════════════════════════════════════════
st.markdown("<span class='eye'>Live Scan</span>", unsafe_allow_html=True)
st.markdown("## 🔍 Live GitHub Auditor")

# ── session state init ──────────────────────────────────────────────────────
for key, default in (
    ("gh_prs", []),
    ("gh_metrics", None),
    ("gh_result_type", None),
):
    if key not in st.session_state:
        st.session_state[key] = default

# ── URL input ───────────────────────────────────────────────────────────────
gh_url = st.text_input(
    "GitHub URL",
    value="https://github.com/tiangolo/fastapi",
    placeholder="https://github.com/owner/repo  or  …/owner/repo/pull/123",
    key="gh_url",
)

analyze_clicked = st.button("🔍 ANALYZE")

if analyze_clicked:
    st.session_state.gh_prs = []
    st.session_state.gh_metrics = None
    st.session_state.gh_result_type = None

    if not gh_url.strip():
        st.warning("Enter a GitHub URL.")
    else:
        with st.spinner("Contacting GitHub API…"):
            try:
                resp = httpx.post(
                    f"{BACKEND}/fetch-github-data",
                    json={"url": gh_url},
                    timeout=15.0,
                )
                if resp.status_code == 200:
                    data = resp.json()
                    if data["type"] == "repo_list":
                        st.session_state.gh_result_type = "repo_list"
                        st.session_state.gh_prs = data["prs"]
                        if not data["prs"]:
                            st.info("No open pull requests found.")
                        else:
                            st.success(
                                f"Found {len(data['prs'])} open PR(s). "
                                "Select one below."
                            )
                    else:
                        st.session_state.gh_result_type = "direct_analysis"
                        st.session_state.gh_metrics = data
                else:
                    detail = resp.json().get("detail", resp.text)
                    st.error(f"Backend error: {detail}")
            except httpx.RequestError:
                st.error(
                    "❌ Backend unreachable — is `main.py` running on :8000?"
                )

# ── REPO_LIST branch: dropdown + Audit button ───────────────────────────────
if (
    st.session_state.gh_result_type == "repo_list"
    and st.session_state.gh_prs
):
    opts = [
        f"#{pr['number']} — {pr['title']} (by @{pr['author']})"
        for pr in st.session_state.gh_prs
    ]
    idx = st.selectbox(
        "Select Pull Request",
        range(len(opts)),
        format_func=lambda i: opts[i],
    )
    sel = st.session_state.gh_prs[idx]

    with st.expander("📄 PR DESCRIPTION PREVIEW"):
        st.markdown(sel["body"].strip() or "*No description provided.*")

    if st.button("🔬 AUDIT SELECTED PR"):
        with st.spinner("Running 5-Factor Slop Engine…"):
            try:
                resp = httpx.post(
                    f"{BACKEND}/analyze-text",
                    json={"text": sel["body"]},
                    timeout=10.0,
                )
                if resp.status_code == 200:
                    st.session_state.gh_metrics = resp.json()
                    st.session_state.gh_metrics["pr_number"] = sel["number"]
                    st.session_state.gh_metrics["title"] = sel["title"]
                    st.session_state.gh_metrics["author"] = sel["author"]
                else:
                    st.error(f"Analysis failed: {resp.text}")
            except httpx.RequestError:
                st.error("❌ Backend unreachable.")

# ── Shared metrics display (both branches) ──────────────────────────────────
if st.session_state.gh_metrics:
    m = st.session_state.gh_metrics
    is_slop = m.get("is_slop", False)

    vl = "🚨 DRIFT DETECTED" if is_slop else "✅ AUTHENTIC"
    vc = "vd-drift" if is_slop else "vd-clean"
    st.markdown(f"<div class='vd {vc}'>{vl}</div>", unsafe_allow_html=True)

    mc1, mc2, mc3, mc4, mc5 = st.columns(5)
    mc1.metric("COMPRESSION", f"{m.get('compression', 0):.4f}")
    mc2.metric("CHAR ENTROPY", f"{m.get('char_entropy', 0):.4f}")
    mc3.metric("WORD ENTROPY", f"{m.get('word_entropy', 0):.4f}")
    mc4.metric("TYPE-TOKEN", f"{m.get('type_token_ratio', 0):.4f}")
    mc5.metric("AI FILLERS", str(m.get("filler_count", 0)))

st.markdown("---")

# ═══════════════════════════════════════════════════════════════════════════════
# §1b  PASTE-ANY-TEXT ANALYZER
# ═══════════════════════════════════════════════════════════════════════════════
st.markdown("<span class='eye'>Free-Text Scanner</span>", unsafe_allow_html=True)
st.markdown("## ✍️ Paste Any Text")
st.markdown("<p style='color:#949494;font-size:13px;margin-top:-12px'>Paste any PR description, Slack message, documentation paragraph, or email to run the 5-factor engine instantly.</p>", unsafe_allow_html=True)

free_text = st.text_area(
    "Text to Analyze",
    height=120,
    placeholder="Paste text here — PR descriptions, Slack messages, docs paragraphs, emails…",
    key="free_text_input",
)

if st.button("⚡ RUN ANALYSIS", key="free_text_btn"):
    if not free_text or len(free_text.strip()) < 20:
        st.warning("Enter at least 20 characters of text.")
    else:
        with st.spinner("Running 5-Factor Slop Engine…"):
            try:
                resp = httpx.post(
                    f"{BACKEND}/analyze-text",
                    json={"text": free_text},
                    timeout=10.0,
                )
                if resp.status_code == 200:
                    ft = resp.json()
                    is_slop = ft.get("is_slop", False)
                    vl = "🚨 DRIFT DETECTED" if is_slop else "✅ AUTHENTIC"
                    vc = "vd-drift" if is_slop else "vd-clean"
                    st.markdown(f"<div class='vd {vc}'>{vl}</div>", unsafe_allow_html=True)

                    fc1, fc2, fc3, fc4, fc5 = st.columns(5)
                    fc1.metric("COMPRESSION", f"{ft.get('compression', 0):.4f}")
                    fc2.metric("CHAR ENTROPY", f"{ft.get('char_entropy', 0):.4f}")
                    fc3.metric("WORD ENTROPY", f"{ft.get('word_entropy', 0):.4f}")
                    fc4.metric("TYPE-TOKEN", f"{ft.get('type_token_ratio', 0):.4f}")
                    fc5.metric("AI FILLERS", str(ft.get("filler_count", 0)))
                else:
                    st.error(f"Analysis failed: {resp.text}")
            except httpx.RequestError:
                st.error("❌ Backend unreachable — is `main.py` running on :8000?")

st.markdown("---")

# ═══════════════════════════════════════════════════════════════════════════════
# §2  HISTORICAL DASHBOARD
# ═══════════════════════════════════════════════════════════════════════════════
df = load_data()
filtered_df = df[df["track"]==TRACK_MAP[track_filter]].copy() if track_filter!="All Tracks" else df.copy()

total   = len(filtered_df)
slops   = len(filtered_df[filtered_df["status"].str.contains(DRIFT_PAT,na=False)]) if total>0 else 0
avg_ent = round(filtered_df["entropy"].mean(),4) if total>0 else 0.0
clean   = round((1-slops/total)*100,1) if total else 100.0

st.markdown("<span class='eye'>System Overview</span>", unsafe_allow_html=True)
m1,m2,m3,m4 = st.columns(4)
m1.metric("TOTAL EVENTS",   f"{total:,}")
m2.metric("SLOP DETECTED",  f"{slops:,}",  delta=f"{slops} flagged" if slops else None, delta_color="inverse")
m3.metric("AVG ENTROPY",    f"{avg_ent:.4f}")
m4.metric("CLEAN RATE",     f"{clean}%")

st.markdown("---")

PBG = dict(plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)", font=dict(color="#949494",family="Space Mono"), margin=dict(l=24,r=16,t=40,b=24))
CM = {"🚨 DRIFT DETECTED":"#a06bff","✅ AUTHENTIC":"#3cffd0"}

gc,sc = st.columns([1,2])
with gc:
    st.markdown("<span class='eye'>Entropy Gauge</span>", unsafe_allow_html=True)
    fig_g = go.Figure(go.Indicator(
        mode="gauge+number", value=avg_ent,
        title={"text":"SYSTEM ENTROPY","font":{"size":11,"color":"#949494","family":"Space Mono"}},
        number={"font":{"color":"#fff","size":32}},
        gauge={
            "axis":{"range":[0,6],"tickcolor":"rgba(255,255,255,0.08)","tickfont":{"color":"#949494","family":"Space Mono","size":9}},
            "bar":{"color":"#3cffd0" if avg_ent>=4.0 else "#5200ff"},
            "bgcolor":"#1a1a1a","bordercolor":"rgba(255,255,255,0.13)",
            "steps":[{"range":[0,3],"color":"rgba(82,0,255,0.10)"},{"range":[3,4],"color":"rgba(255,165,0,0.08)"},{"range":[4,6],"color":"rgba(60,255,208,0.08)"}],
            "threshold":{"line":{"color":"#3cffd0","width":2},"thickness":0.75,"value":4.0},
        }
    ))
    fig_g.update_layout(**PBG, height=260)
    st.plotly_chart(fig_g, width="stretch")

with sc:
    st.markdown("<span class='eye'>Semantic Profile Matrix</span>", unsafe_allow_html=True)
    if not filtered_df.empty:
        fig_s = px.scatter(filtered_df, x="lines_added", y="entropy", color="status",
            color_discrete_map=CM, hover_data=["repo","pr_number","author","timestamp"],
            labels={"lines_added":"Lines / Word Count","entropy":"Entropy","status":"Verdict"},
            template="plotly_dark")
        fig_s.update_layout(**PBG, height=260,
            xaxis=dict(showgrid=True,gridcolor="rgba(255,255,255,0.06)",tickfont=dict(family="Space Mono",size=9)),
            yaxis=dict(showgrid=True,gridcolor="rgba(255,255,255,0.06)",tickfont=dict(family="Space Mono",size=9)))
        mx = max(50,float(filtered_df["lines_added"].max())+50)
        fig_s.add_shape(type="line",x0=50,y0=0,x1=50,y1=8,line=dict(color="#5200ff",width=1,dash="dot"))
        fig_s.add_shape(type="line",x0=0,y0=4.0,x1=mx,y1=4.0,line=dict(color="#3cffd0",width=1,dash="dot"))
        st.plotly_chart(fig_s, width="stretch")
    else:
        st.info("No events match the selected filter.")

st.markdown("---")

pc,ac = st.columns([1,2])
with pc:
    st.markdown("<span class='eye'>Slop by Track</span>", unsafe_allow_html=True)
    s_df = df[df["status"].str.contains(DRIFT_PAT,na=False)].copy()
    if not s_df.empty:
        s_df["track_name"] = s_df["track"].map({"code_review":"Code Review","comms":"Comms (Slack)","docs_kb":"Docs & KBs"}).fillna(s_df["track"])
        fp = px.pie(s_df, names="track_name", color="track_name",
            color_discrete_map={"Code Review":"#5200ff","Comms (Slack)":"#a06bff","Docs & KBs":"#3cffd0"},
            template="plotly_dark")
        fp.update_layout(**PBG, height=280, legend=dict(orientation="h",yanchor="bottom",y=-0.25))
        fp.update_traces(textfont=dict(family="Space Mono",size=10),marker=dict(line=dict(color="#131313",width=2)))
        st.plotly_chart(fp, width="stretch")
    else:
        st.info("No slop detected yet.")

with ac:
    st.markdown("<span class='eye'>Behavior Risk Audit</span>", unsafe_allow_html=True)
    dd = filtered_df[filtered_df["status"].str.contains(DRIFT_PAT,na=False)]
    if not dd.empty:
        lb = (dd.groupby("author").size().reset_index(name="flags")
              .sort_values("flags",ascending=False).reset_index(drop=True)
              .rename(columns={"author":"Developer","flags":"Flags"}))
        fb = px.bar(lb, x="Developer", y="Flags", color="Flags",
            color_continuous_scale=["#3cffd0","#5200ff"], template="plotly_dark")
        fb.update_layout(**PBG, height=280, showlegend=False,
            xaxis=dict(tickfont=dict(family="Space Mono",size=10)),
            yaxis=dict(tickfont=dict(family="Space Mono",size=10)))
        st.plotly_chart(fb, width="stretch")
    else:
        st.markdown("<div class='tile'><span class='ts'>STATUS</span><p style='color:#3cffd0;font-size:14px;margin:8px 0 0;font-family:Space Mono,monospace;letter-spacing:1px'>✅ ALL DEVELOPERS VERIFIED — NO FLAGS DETECTED</p></div>", unsafe_allow_html=True)

st.markdown("---")

# Scan History — StoryStream style
st.markdown("<span class='eye'>Scan History Log</span>", unsafe_allow_html=True)
if not filtered_df.empty:
    df_d = filtered_df.sort_values("timestamp",ascending=False).copy()
    st.dataframe(
        df_d.style.map(style_status, subset=["status"]),
        width="stretch", hide_index=True,
        column_config={
            "track":               st.column_config.TextColumn("TRACK",    width="small"),
            "timestamp":           st.column_config.DatetimeColumn("TIME", width="medium"),
            "repo":                st.column_config.TextColumn("REPO",     width="medium"),
            "pr_number":           st.column_config.NumberColumn("PR #",   width="small"),
            "author":              st.column_config.TextColumn("AUTHOR",   width="small"),
            "entropy":             st.column_config.NumberColumn("ENTROPY",format="%.4f",width="small"),
            "lines_added":         st.column_config.NumberColumn("LINES",  width="small"),
            "structural_elements": st.column_config.NumberColumn("STRUCT", width="small"),
            "status":              st.column_config.TextColumn("VERDICT",  width="medium"),
        }
    )
else:
    st.info("No events to display.")

st.markdown("---")

# Model Performance
st.markdown("<span class='eye'>Evaluation</span>", unsafe_allow_html=True)
st.markdown("## 🧪 Model Performance")
EF = os.path.join(BASE_DIR,"evaluation_results.json")
if not os.path.exists(EF):
    st.markdown("<div class='tile'><span class='ts'>Status</span><p style='color:#949494;font-size:14px;margin:8px 0 0;font-family:Space Mono,monospace'>Run <code>python evaluate.py</code> to populate validation metrics.</p></div>", unsafe_allow_html=True)
else:
    try:
        with open(EF) as f: ed = json.load(f)
        mac = ed.get("macro_metrics",{})
        tp=mac.get("true_positives",0); fp_=mac.get("false_positives",0)
        tn=mac.get("true_negatives",0); fn=mac.get("false_negatives",0)
        acc=mac.get("accuracy",0.0); pre=mac.get("precision",0.0); rec=mac.get("recall",0.0)
        fpr_= fp_/(fp_+tn) if (fp_+tn)>0 else 0.0
        e1,e2,e3,e4 = st.columns(4)
        e1.metric("ACCURACY",         f"{acc*100:.1f}%")
        e2.metric("PRECISION",        f"{pre*100:.1f}%")
        e3.metric("RECALL",           f"{rec*100:.1f}%")
        e4.metric("FALSE-POS RATE",   f"{fpr_*100:.1f}%", delta_color="inverse")
        st.markdown("#### CONFUSION MATRIX")
        cm = pd.DataFrame([[f"TP: {tp}",f"FN: {fn}"],[f"FP: {fp_}",f"TN: {tn}"]],
            columns=["PREDICTED SLOP","PREDICTED AUTHENTIC"], index=["ACTUAL SLOP","ACTUAL AUTHENTIC"])
        st.dataframe(cm.style.set_properties(**{
            "background-color":"#1a1a1a","color":"#fff","font-weight":"600",
            "text-align":"center","font-family":"Space Mono, monospace","border":"1px solid #ffffff20"
        }), width="stretch", hide_index=False)
    except Exception as e:
        st.error(f"Error: {e}")
