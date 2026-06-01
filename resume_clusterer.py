import os
import io
import zipfile
import pandas as pd
import streamlit as st
import plotly.express as px
from PyPDF2 import PdfReader
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.cluster import DBSCAN
from sklearn.decomposition import TruncatedSVD

from utils import calculate_slop_score

st.set_page_config(page_title="DriftGuard | Resume Clusterer", page_icon="📄", layout="wide")

# Dark theme styling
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
div[data-testid="stMetricValue"]{font-size:26px!important;font-weight:700!important;color:#fff!important;}
div[data-testid="stMetricLabel"]{font-family:'Space Mono',monospace!important;font-size:10px!important;text-transform:uppercase!important;letter-spacing:1.5px!important;color:#949494!important;}

/* Buttons */
.stButton button{background:#3cffd0!important;color:#000!important;border:none!important;border-radius:24px!important;font-family:'Space Mono',monospace!important;font-size:11px!important;font-weight:700!important;letter-spacing:1.5px!important;text-transform:uppercase!important;padding:10px 24px!important;transition:all 180ms ease!important;}
.stButton button:hover{background:rgba(255,255,255,0.15)!important;color:#fff!important;box-shadow:0 0 0 1px #c2c2c2!important;}

/* File uploader */
[data-testid="stFileUploaderDropzone"]{background:#1a1a1a!important;border:1px dashed #ffffff30!important;border-radius:20px!important;}

/* Inputs */
.stSelectbox select{background:#1a1a1a!important;color:#fff!important;border:1px solid #ffffff30!important;border-radius:4px!important;}

/* Headings */
h1{font-size:72px!important;font-weight:700!important;letter-spacing:-2px!important;color:#fff!important;line-height:0.9!important;}
h2{font-size:28px!important;font-weight:700!important;letter-spacing:-0.5px!important;color:#fff!important;}
p,span,li{color:#e9e9e9;}

/* Dividers */
hr{border:none!important;border-top:1px solid #ffffff15!important;margin:32px 0!important;}

/* Table */
[data-testid="stDataFrame"]{border:1px solid #ffffff20!important;border-radius:20px!important;overflow:hidden!important;}

/* Custom styles */
.eye{font-family:'Space Mono',monospace;font-size:10px;font-weight:700;letter-spacing:1.8px;text-transform:uppercase;color:#3cffd0;margin-bottom:8px;display:block;}
.tile{background:#1a1a1a;border:1px solid #ffffff20;border-radius:20px;padding:24px;margin-bottom:12px;}
.tile:hover{border-color:#3cffd0;}
</style>
""", unsafe_allow_html=True)

# ── Header ────────────────────────────────────────────────────────────────────
st.markdown("<span class='eye'>ATS Template Clusterer</span>", unsafe_allow_html=True)
st.title("Resume Clusterer")
st.markdown("<p style='color:#949494;font-size:16px;line-height:1.6;max-width:600px;margin-top:-16px'>Detect mass-generated AI resumes sharing identical structural layouts and transition phrasing patterns.</p>", unsafe_allow_html=True)
st.markdown("---")

# Mock Demo Dataset
DEMO_RESUMES = {
    "resume_alex_dev.pdf": (
        "Highly motivated software engineer with a proven track record of success. "
        "Furthermore, I spearheaded the deployment of scalable applications in a dynamic environment. "
        "Consequently, I demonstrated exceptional leadership and leveraged cutting-edge tech."
    ),
    "resume_sarah_eng.pdf": (
        "Passionate full stack developer. Furthermore, I spearheaded the deployment of scalable applications "
        "in a dynamic environment. Consequently, I demonstrated exceptional leadership and leveraged cutting-edge tech."
    ),
    "resume_james_coder.pdf": (
        "Dedicated system builder. Furthermore, I spearheaded the deployment of scalable applications "
        "in a dynamic environment. Consequently, I demonstrated exceptional leadership and leveraged cutting-edge tech."
    ),
    "resume_emily_fullstack.pdf": (
        "Detail-oriented web developer. Furthermore, I spearheaded the deployment of scalable applications "
        "in a dynamic environment. Consequently, I demonstrated exceptional leadership and leveraged cutting-edge tech."
    ),
    "resume_john_classic.pdf": (
        "C++ programmer with deep systems experience. Designed low-latency network drivers, debugged kernels, "
        "and optimized memory layouts. Enjoys sailing, writing compiler backends, and reading old history books."
    ),
    "resume_lisa_ui.pdf": (
        "Figma designer turned frontend coder. Love playing with colors, typography, micro-animations, "
        "and CSS grid. Created several custom interactive dashboards and atomic design components."
    ),
    "resume_robert_data.pdf": (
        "Data analyst specialized in pandas, SQL, and database tuning. Wrote ETL tasks for logistics companies, "
        "cleaned multi-million row datasets, and built Tableau dashboards for business executives."
    ),
    "resume_clara_infra.pdf": (
        "SRE focused on Kubernetes clusters, Prometheus metrics, and Terraform scripting. "
        "Maintained high uptime for e-commerce platforms, tuned PostgreSQL replication, and configured Cloudflare CDN."
    ),
}

# Structural word vocabulary for clustering
STRUCTURAL_VOCAB = [
    "furthermore", "consequently", "spearheaded", "deployment", "scalable", 
    "applications", "dynamic", "environment", "exceptional", "leadership", 
    "leveraged", "cutting-edge", "proven", "track", "record", "specialized",
    "designed", "optimized", "implemented", "collaborated"
]

def extract_text_from_pdf(pdf_bytes):
    try:
        reader = PdfReader(io.BytesIO(pdf_bytes))
        text = ""
        for page in reader.pages:
            text += page.extract_text() or ""
        return text.strip()
    except Exception as e:
        return f"Error extracting PDF text: {e}"

def perform_clustering(documents):
    if len(documents) < 2:
        return None
        
    filenames = list(documents.keys())
    texts = list(documents.values())
    
    # Vectorization focusing on structural layout words
    vectorizer = TfidfVectorizer(vocabulary=STRUCTURAL_VOCAB, lowercase=True)
    tfidf_matrix = vectorizer.fit_transform(texts)
    
    # Run DBSCAN Clustering (dense template grouping)
    db = DBSCAN(eps=0.5, min_samples=2, metric="cosine")
    db.fit(tfidf_matrix)
    labels = db.labels_
    
    # Reduce dimensions to 2D for visualization
    svd = TruncatedSVD(n_components=2, random_state=42)
    coords = svd.fit_transform(tfidf_matrix)
    
    res_list = []
    for i in range(len(filenames)):
        label = labels[i]
        verdict = "🚨 TEMPLATE CLUSTER" if label >= 0 else "✅ UNIQUE SUBMISSION"
        grp = f"Cluster {label}" if label >= 0 else "Unique Outliers"
        snippet = texts[i][:120] + "..." if len(texts[i]) > 120 else texts[i]
        res_list.append({
            "Filename": filenames[i],
            "Snippet": snippet,
            "Cluster ID": int(label),
            "Verdict": verdict,
            "Group": grp,
            "X": coords[i, 0],
            "Y": coords[i, 1]
        })
        
    return pd.DataFrame(res_list)

# ── Main Layout ────────────────────────────────────────────────────────────────
c_up, c_demo = st.columns([2, 1])

uploaded_zip = None
with c_up:
    uploaded_file = st.file_uploader("Upload ZIP of PDF resumes", type=["zip"])
    if uploaded_file:
        uploaded_zip = uploaded_file

use_demo = False
with c_demo:
    st.markdown("<p style='margin-top:20px'></p>", unsafe_allow_html=True)
    if st.button("📥 LOAD DEMO DATASET"):
        use_demo = True

documents = {}

if uploaded_zip:
    with st.spinner("Extracting resumes from ZIP..."):
        try:
            with zipfile.ZipFile(uploaded_zip) as z:
                for name in z.namelist():
                    if name.endswith(".pdf") and not name.startswith("__MACOSX"):
                        pdf_bytes = z.read(name)
                        text = extract_text_from_pdf(pdf_bytes)
                        if text:
                            documents[os.path.basename(name)] = text
            if documents:
                st.success(f"Successfully extracted {len(documents)} PDF resumes.")
            else:
                st.warning("No valid PDF files found in ZIP.")
        except Exception as e:
            st.error(f"Failed to read ZIP file: {e}")

elif use_demo:
    documents = DEMO_RESUMES
    st.success("Loaded 8 mock candidate resumes for demonstration.")

if documents:
    df_res = perform_clustering(documents)
    if df_res is not None:
        total = len(df_res)
        clustered = len(df_res[df_res["Cluster ID"] >= 0])
        unique = total - clustered
        
        st.markdown("---")
        st.markdown("<span class='eye'>Clustering Output</span>", unsafe_allow_html=True)
        
        m1, m2, m3 = st.columns(3)
        m1.metric("TOTAL RESUMES", str(total))
        m2.metric("TEMPLATED (SLOP)", str(clustered), delta=f"{clustered} flagged" if clustered else None, delta_color="inverse")
        m3.metric("UNIQUE CANDIDATES", str(unique))
        
        st.markdown("---")
        
        chart_col, table_col = st.columns([1, 1])
        
        with chart_col:
            st.markdown("<span class='eye'>Template Space Visualizer</span>", unsafe_allow_html=True)
            PBG = dict(plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)", font=dict(color="#949494",family="Space Mono"), margin=dict(l=24,r=16,t=40,b=24))
            
            fig = px.scatter(df_res, x="X", y="Y", color="Group", hover_data=["Filename"],
                             color_discrete_map={"Cluster 0": "#5200ff", "Cluster 1": "#a06bff", "Unique Outliers": "#3cffd0"},
                             title="DOCUMENT CLUSTERS (TF-IDF + DBSCAN)")
            fig.update_layout(**PBG, height=350)
            fig.update_traces(marker=dict(size=12, line=dict(width=1, color="white")))
            st.plotly_chart(fig, use_container_width=True)
            
        with table_col:
            st.markdown("<span class='eye'>Candidate Audit Log</span>", unsafe_allow_html=True)
            def style_verdict(val):
                if "TEMPLATE" in val:
                    return "color:#a06bff;font-family:Space Mono,monospace;font-weight:700;"
                return "color:#3cffd0;font-family:Space Mono,monospace;font-weight:700;"
                
            st.dataframe(df_res[["Filename", "Verdict", "Group", "Snippet"]].style.map(style_verdict, subset=["Verdict"]),
                         use_container_width=True, hide_index=True)
    else:
        st.warning("Need at least 2 resumes to run clustering analysis.")
else:
    st.info("Upload a ZIP of resumes or click the Load Demo Dataset button to see the template clusterer in action.")
