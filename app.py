import io
import os
from datetime import datetime
from typing import TypedDict

import requests
import streamlit as st
import streamlit.components.v1 as components
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import PromptTemplate
from langchain_core.runnables import RunnableBranch, RunnableParallel
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq
from langchain_huggingface import ChatHuggingFace, HuggingFaceEndpoint
from langchain_openai import ChatOpenAI
from pydantic import BaseModel
from pypdf import PdfReader

st.set_page_config(
    page_title="AI Research & Learning Assistant",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

load_dotenv()
parser = StrOutputParser()

# Custom CSS for sleek AI Chatbot 3D glassmorphism theme
st.markdown(
    """
    <style>
    @keyframes glowPulse {
        0%, 100% { box-shadow: 0 6px 20px rgba(16, 185, 129, 0.16); }
        50% { box-shadow: 0 10px 28px rgba(6, 182, 212, 0.28); }
    }
    .metric-card {
        background: linear-gradient(145deg, rgba(16, 185, 129, 0.10), rgba(6, 182, 212, 0.08));
        backdrop-filter: blur(12px);
        border: 1px solid rgba(16, 185, 129, 0.30);
        border-radius: 14px;
        padding: 0.95rem 1rem;
        text-align: center;
        transform-style: preserve-3d;
        transition: transform 0.35s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.35s ease, border-color 0.35s ease;
        animation: glowPulse 4s ease-in-out infinite;
    }
    .metric-card:hover {
        transform: perspective(900px) rotateX(6deg) rotateY(-4deg) translateY(-5px) scale(1.02);
        border-color: rgba(34, 211, 238, 0.7);
        box-shadow: 0 16px 32px rgba(16, 185, 129, 0.28);
    }
    .metric-label {
        font-size: 0.74rem;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        color: #9CA3AF;
        margin-bottom: 0.25rem;
    }
    .metric-value {
        font-size: 1.08rem;
        font-weight: 700;
        color: #ECFDF5;
    }
    div.stButton > button[kind="primary"] {
        background: linear-gradient(135deg, #059669 0%, #10B981 50%, #06B6D4 100%);
        color: #ffffff;
        border: none;
        border-radius: 12px;
        font-weight: 700;
        letter-spacing: 0.02em;
        transition: transform 0.25s ease, box-shadow 0.25s ease;
        box-shadow: 0 8px 20px rgba(16, 185, 129, 0.32);
    }
    div.stButton > button[kind="primary"]:hover {
        transform: perspective(600px) translateY(-2px) scale(1.01);
        box-shadow: 0 12px 26px rgba(6, 182, 212, 0.42);
    }
    /* 3D Animated Chat Bubbles */
    [data-testid="stChatMessage"] {
        background: rgba(17, 24, 39, 0.78);
        border: 1px solid rgba(16, 185, 129, 0.28);
        border-radius: 14px;
        padding: 0.85rem 1.1rem;
        margin-bottom: 0.65rem;
        transform-style: preserve-3d;
        transition: transform 0.3s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.3s ease, border-color 0.3s ease;
    }
    [data-testid="stChatMessage"]:hover {
        transform: perspective(900px) translateZ(8px) rotateX(1.5deg);
        border-color: rgba(34, 211, 238, 0.6);
        box-shadow: 0 12px 26px rgba(16, 185, 129, 0.2);
    }
    /* Make Streamlit main containers transparent/glass so full-page 3D canvas shines through */
    [data-testid="stAppViewContainer"] {
        background: transparent !important;
    }
    [data-testid="stHeader"] {
        background: rgba(11, 15, 25, 0.45) !important;
        backdrop-filter: blur(8px);
    }
    [data-testid="stMain"] {
        position: relative;
        z-index: 1;
    }
    [data-testid="stSidebar"] {
        background: rgba(17, 24, 39, 0.78) !important;
        backdrop-filter: blur(14px);
        border-right: 1px solid rgba(16, 185, 129, 0.22);
        z-index: 2;
    }
    /* 3D Tab Hover Lift */
    button[data-baseweb="tab"] {
        transition: transform 0.25s ease, color 0.25s ease;
    }
    button[data-baseweb="tab"]:hover {
        transform: perspective(500px) translateY(-2px) translateZ(6px);
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def get_secret(key: str, fallback_key: str | None = None) -> str | None:
    try:
        if key in st.secrets:
            return st.secrets[key]
        if fallback_key and fallback_key in st.secrets:
            return st.secrets[fallback_key]
    except Exception:
        pass
    return os.getenv(key) or (os.getenv(fallback_key) if fallback_key else None)


class Learn(BaseModel):
    summary: str
    key_concept: list[str]
    flashcard: list[str]
    quiz_question: list[str]
    roadmap: list[str]
    project_ideas: list[str]
    difficulty_choice: str


class TopicInput(TypedDict):
    topic: str
    selected_model: str


def scrape_topic(topic: str) -> str:
    url = "https://en.wikipedia.org/wiki/" + topic.replace(" ", "_")
    headers = {"User-Agent": "AI-Research-Learning-Assistant/1.0"}
    try:
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
    except requests.RequestException:
        return ""
    soup = BeautifulSoup(response.text, "html.parser")
    paragraphs = soup.find_all("p")
    lines = [p.get_text().strip() for p in paragraphs if p.get_text().strip()]
    return "\n".join(lines)[:4000]


def extract_file_text(uploaded_file) -> tuple[str, str]:
    """Extract text from an uploaded PDF, TXT, or Markdown file."""
    filename = uploaded_file.name
    lower_name = filename.lower()
    if lower_name.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(uploaded_file.read()))
        pages_text = [page.extract_text() or "" for page in reader.pages]
        text = "\n".join(pages_text).strip()
        return text[:10000], f"PDF ({len(reader.pages)} pages): {filename}"
    raw_bytes = uploaded_file.read()
    text = raw_bytes.decode("utf-8", errors="ignore").strip()
    return text[:10000], f"File: {filename}"


summary_prompt = (
    "You are an expert educator.\n"
    "Summarize the following topic/material: \n{topic}\n"
    "User Focus (if any): {focus}\n"
    "Reference Content:\n{context}\n"
    "Include:\n- Clear Executive Summary\n- Important Concepts\n- Key Takeaways"
)
key_concept_prompt = (
    "You are an expert educator.\n"
    "List the key concepts for:\n{topic}\n"
    "Include:\n- Concept Name\n- Brief Explanation"
)
quiz_prompt_base = (
    "You are an expert educator.\n"
    "Generate {num} quiz questions for:\n{topic}\n"
    "Include multiple choice options and correct answers."
)
flashcard_prompt = (
    "You are an expert educator.\n"
    "Create 5 flashcards for:\n{topic}\n"
    "Each with Front: Term and Back: Definition."
)
roadmap_prompt = (
    "You are an expert educator.\n"
    "Generate a learning roadmap for:\n{topic}\n"
    "Include step-by-step learning path."
)
project_prompt = (
    "You are an expert educator.\n"
    "Suggest 5 project ideas for:\n{topic}\n"
    "Each with title, description and key skills."
)


# Session state initialization
if "history" not in st.session_state:
    st.session_state.history = []
if "active_report" not in st.session_state:
    st.session_state.active_report = None
if "chat_messages" not in st.session_state:
    st.session_state.chat_messages = []


# Sidebar controls
st.sidebar.markdown("## ⚙️ Studio Settings")
model_choice = st.sidebar.selectbox(
    "Select AI Model",
    ["Groq (Free)", "Google Gemini", "Hugging Face", "OpenAI"],
    index=0,
)
difficulty_choice = st.sidebar.selectbox("Quiz Difficulty", ["Easy", "Medium", "Hard"])

st.sidebar.markdown("---")
st.sidebar.subheader("🔑 API Keys (Optional)")
user_hf_token = st.sidebar.text_input(
    "Hugging Face Token",
    type="password",
    help="Optional: paste your own Hugging Face token.",
)
user_openai_key = st.sidebar.text_input(
    "OpenAI API Key",
    type="password",
    help="Optional: paste your own OpenAI API key.",
)

st.sidebar.markdown("---")
st.sidebar.info(
    f"🕒 **Saved Sessions:** {len(st.session_state.history)}\n\n"
    "Switch to the **Recent Chats** tab anytime to revisit previous reports and Q&A."
)


def get_model(choice: str):
    if choice == "Groq (Free)":
        api_key = get_secret("GROQ_API_KEY")
        if not api_key:
            st.error("Groq API key is missing. Set GROQ_API_KEY in Streamlit Secrets.")
            st.stop()
        return ChatGroq(model="openai/gpt-oss-20b", api_key=api_key)

    if choice == "Google Gemini":
        gemini_key = get_secret("GOOGLE_API_KEY", "GEMINI_API_KEY")
        if not gemini_key:
            st.error("Google Gemini API key is not configured. Set GOOGLE_API_KEY in Streamlit Secrets.")
            st.stop()
        return ChatGoogleGenerativeAI(model="gemini-3.8-flash", google_api_key=gemini_key)

    if choice == "OpenAI":
        api_key = user_openai_key.strip() or get_secret("OPENAI_API_KEY")
        if not api_key:
            st.error("OpenAI API key is missing. Paste your key in the sidebar or set OPENAI_API_KEY in secrets.")
            st.stop()
        return ChatOpenAI(model="gpt-5.4-nano-2026-03-17", api_key=api_key)

    hf_token = user_hf_token.strip() or get_secret("HUGGINGFACEHUB_API_TOKEN", "HUGGINGFACEHUB_API_KEY")
    if not hf_token:
        st.error("Hugging Face token is missing. Paste your token in the sidebar or set HUGGINGFACEHUB_API_TOKEN in secrets.")
        st.stop()
    return ChatHuggingFace(
        llm=HuggingFaceEndpoint(
            repo_id="Qwen/Qwen3.5-9B",
            task="text-generation",
            huggingfacehub_api_token=hf_token,
        )
    )


def build_markdown_export(report: dict) -> str:
    sections = [
        f"# Research & Learning Report: {report['topic']}",
        f"- **Generated:** {report['timestamp']}",
        f"- **Source:** {report['source']}",
        f"- **Model:** {report['model']}",
        f"- **Quiz Difficulty:** {report['difficulty']}\n",
        f"## Basic Info & Summary\n{report['summary']}\n",
    ]
    optional_labels = [
        ("key_concepts", "Key Concepts"),
        ("flashcards", "Flashcards"),
        ("quiz", "Quiz Questions"),
        ("roadmap", "Learning Roadmap"),
        ("projects", "Project Ideas"),
    ]
    for key, title in optional_labels:
        if report.get(key):
            sections.append(f"## {title}\n{report[key]}\n")
    return "\n".join(sections)


def render_report(report: dict, key_prefix: str = "active") -> None:
    """Render metrics, dynamic tabbed learning sections, visual chart, and markdown download."""
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(
            f"<div class='metric-card'><div class='metric-label'>Topic</div>"
            f"<div class='metric-value'>{report['topic'][:28]}</div></div>",
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            f"<div class='metric-card'><div class='metric-label'>Source</div>"
            f"<div class='metric-value'>{report['source'][:26]}</div></div>",
            unsafe_allow_html=True,
        )
    with c3:
        st.markdown(
            f"<div class='metric-card'><div class='metric-label'>Model</div>"
            f"<div class='metric-value'>{report['model']}</div></div>",
            unsafe_allow_html=True,
        )
    with c4:
        st.markdown(
            f"<div class='metric-card'><div class='metric-label'>Quiz Level</div>"
            f"<div class='metric-value'>{report['difficulty']}</div></div>",
            unsafe_allow_html=True,
        )

    st.write("")
    section_defs = [
        ("summary", "📄 Basic Info"),
        ("key_concepts", "🧠 Key Concepts"),
        ("flashcards", "🃏 Flashcards"),
        ("quiz", "📝 Quiz"),
        ("roadmap", "🗺️ Roadmap"),
        ("projects", "💡 Project Ideas"),
    ]
    available = [(k, label) for k, label in section_defs if report.get(k)]
    tab_labels = [label for _, label in available]
    has_extras = len(available) > 1
    if has_extras:
        tab_labels.append("📊 Visual Overview")

    tabs = st.tabs(tab_labels)
    for idx, (key, _) in enumerate(available):
        with tabs[idx]:
            st.markdown(report[key])

    if has_extras:
        with tabs[-1]:
            st.subheader("Study Content Breakdown (Word Count per Section)")
            word_counts = {
                label.split(" ", 1)[1]: len(report[key].split())
                for key, label in available
            }
            st.bar_chart(word_counts)
            total_words = sum(word_counts.values())
            est_minutes = max(1, round(total_words / 180))
            st.caption(f"Total generated study material: **{total_words} words** (~{est_minutes} min read).")

            st.subheader("🌌 3D Interactive Knowledge Galaxy")
            st.caption("Drag or move your cursor to explore your generated study modules orbiting in 3D.")
            legend_html = "".join(
                f"<span class='leg-item'>✨ {name} ({count}w)</span>"
                for name, count in word_counts.items()
            )
            components.html(
                f"""
                <!DOCTYPE html>
                <html>
                <head>
                  <style>
                    body {{ margin: 0; overflow: hidden; background: transparent; font-family: sans-serif; }}
                    #galaxy-wrap {{
                      position: relative;
                      width: 100%;
                      height: 300px;
                      border-radius: 16px;
                      overflow: hidden;
                      background: radial-gradient(circle at center, #064e3b 0%, #0b0f19 75%);
                      border: 1px solid rgba(16, 185, 129, 0.35);
                    }}
                    #galaxy-canvas {{ width: 100%; height: 100%; display: block; }}
                    .legend {{
                      position: absolute;
                      bottom: 10px;
                      left: 14px;
                      right: 14px;
                      display: flex;
                      flex-wrap: wrap;
                      gap: 10px;
                      font-size: 12px;
                      color: #e2e8f0;
                      pointer-events: none;
                    }}
                    .leg-item {{
                      background: rgba(11, 15, 25, 0.72);
                      padding: 3px 9px;
                      border-radius: 999px;
                      border: 1px solid rgba(255,255,255,0.12);
                    }}
                  </style>
                </head>
                <body>
                  <div id="galaxy-wrap">
                    <canvas id="galaxy-canvas"></canvas>
                    <div class="legend">{legend_html}</div>
                  </div>
                  <script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>
                  <script>
                    (function () {{
                      if (typeof THREE === "undefined") return;
                      const wrap = document.getElementById("galaxy-wrap");
                      const canvas = document.getElementById("galaxy-canvas");
                      const w = wrap.clientWidth || 760;
                      const h = wrap.clientHeight || 300;
                      const scene = new THREE.Scene();
                      const camera = new THREE.PerspectiveCamera(50, w / h, 0.1, 100);
                      camera.position.set(0, 2.2, 6.2);
                      camera.lookAt(0, 0, 0);

                      const renderer = new THREE.WebGLRenderer({{ canvas: canvas, alpha: true, antialias: true }});
                      renderer.setSize(w, h);
                      renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));

                      const core = new THREE.Mesh(
                        new THREE.IcosahedronGeometry(0.65, 1),
                        new THREE.MeshBasicMaterial({{ color: 0x10b981, wireframe: true }})
                      );
                      scene.add(core);

                      const specs = [
                        {{ r: 1.5, speed: 0.015, color: 0x10b981, size: 0.22 }},
                        {{ r: 2.0, speed: 0.012, color: 0x22d3ee, size: 0.20 }},
                        {{ r: 2.5, speed: 0.010, color: 0xa78bfa, size: 0.18 }},
                        {{ r: 3.0, speed: 0.008, color: 0xfbbf24, size: 0.20 }},
                        {{ r: 3.5, speed: 0.006, color: 0xfb923c, size: 0.18 }},
                        {{ r: 4.0, speed: 0.005, color: 0xf472b6, size: 0.19 }},
                      ].slice(0, {len(available)});

                      const planets = specs.map((s, idx) => {{
                        const ring = new THREE.Mesh(
                          new THREE.RingGeometry(s.r - 0.01, s.r + 0.01, 64),
                          new THREE.MeshBasicMaterial({{ color: s.color, side: THREE.DoubleSide, transparent: true, opacity: 0.25 }})
                        );
                        ring.rotation.x = Math.PI / 2;
                        scene.add(ring);

                        const mesh = new THREE.Mesh(
                          new THREE.SphereGeometry(s.size, 16, 16),
                          new THREE.MeshBasicMaterial({{ color: s.color, wireframe: true }})
                        );
                        scene.add(mesh);
                        return {{ mesh, r: s.r, speed: s.speed, angle: idx * 1.1 }};
                      }});

                      let mx = 0, my = 0;
                      wrap.addEventListener("mousemove", (e) => {{
                        const rect = wrap.getBoundingClientRect();
                        mx = ((e.clientX - rect.left) / rect.width - 0.5) * 2.5;
                        my = ((e.clientY - rect.top) / rect.height - 0.5) * 1.5;
                      }});

                      function animate() {{
                        requestAnimationFrame(animate);
                        core.rotation.y += 0.01;
                        core.rotation.x += 0.006;
                        planets.forEach((p) => {{
                          p.angle += p.speed;
                          p.mesh.position.x = Math.cos(p.angle) * p.r;
                          p.mesh.position.z = Math.sin(p.angle) * p.r;
                          p.mesh.rotation.y += 0.02;
                        }});
                        camera.position.x += (mx - camera.position.x) * 0.05;
                        camera.position.y += (2.2 - my - camera.position.y) * 0.05;
                        camera.lookAt(0, 0, 0);
                        renderer.render(scene, camera);
                      }}
                      animate();
                    }})();
                  </script>
                </body>
                </html>
                """,
                height=310,
            )

    st.download_button(
        label="⬇️ Download Report (.md)",
        data=build_markdown_export(report),
        file_name=f"{report['topic'].lower().replace(' ', '_')}_report.md",
        mime="text/markdown",
        key=f"download_{key_prefix}",
    )


# Inject full-page Three.js 3D animated background into parent document
components.html(
    """
    <script>
      (function () {
        try {
          const parentWin = window.parent;
          const parentDoc = parentWin.document;
          if (parentDoc.getElementById("fullpage-3d-bg")) return;

          // Ensure dark base behind canvas
          parentDoc.body.style.background = "radial-gradient(circle at 20% 20%, #064e3b 0%, #0b0f19 55%, #050811 100%)";

          const canvas = parentDoc.createElement("canvas");
          canvas.id = "fullpage-3d-bg";
          canvas.style.position = "fixed";
          canvas.style.top = "0";
          canvas.style.left = "0";
          canvas.style.width = "100vw";
          canvas.style.height = "100vh";
          canvas.style.zIndex = "0";
          canvas.style.pointerEvents = "none";
          parentDoc.body.prepend(canvas);

          function startThree() {
            const THREE = parentWin.THREE;
            if (!THREE) return;

            const scene = new THREE.Scene();
            const camera = new THREE.PerspectiveCamera(55, parentWin.innerWidth / parentWin.innerHeight, 0.1, 120);
            camera.position.z = 12;

            const renderer = new THREE.WebGLRenderer({ canvas: canvas, alpha: true, antialias: true });
            renderer.setSize(parentWin.innerWidth, parentWin.innerHeight);
            renderer.setPixelRatio(Math.min(parentWin.devicePixelRatio || 1, 2));

            // Full-page 3D particle starfield
            const count = 380;
            const pos = new Float32Array(count * 3);
            for (let i = 0; i < count * 3; i++) {
              pos[i] = (Math.random() - 0.5) * 32;
            }
            const partGeo = new THREE.BufferGeometry();
            partGeo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
            const partMat = new THREE.PointsMaterial({ size: 0.06, color: 0x6ee7b7, transparent: true, opacity: 0.65 });
            const particles = new THREE.Points(partGeo, partMat);
            scene.add(particles);

            // Floating 3D geometric cores across the whole viewport
            const shapes = [];
            const specs = [
              { geo: new THREE.IcosahedronGeometry(1.4, 1), color: 0x10b981, x: 5.5, y: 2.2, z: -2 },
              { geo: new THREE.OctahedronGeometry(1.0, 0), color: 0x22d3ee, x: -5.5, y: -1.8, z: -3 },
              { geo: new THREE.TorusGeometry(1.6, 0.04, 16, 80), color: 0x34d399, x: 4.8, y: -3.2, z: -4 },
              { geo: new THREE.TorusGeometry(1.2, 0.03, 16, 80), color: 0x06b6d4, x: -4.5, y: 3.0, z: -5 },
            ];
            specs.forEach((s) => {
              const mesh = new THREE.Mesh(
                s.geo,
                new THREE.MeshBasicMaterial({ color: s.color, wireframe: true, transparent: true, opacity: 0.28 })
              );
              mesh.position.set(s.x, s.y, s.z);
              scene.add(mesh);
              shapes.push(mesh);
            });

            // Full-page 3D wave grid floor
            const gridGeo = new THREE.PlaneGeometry(40, 22, 36, 20);
            const gridMat = new THREE.MeshBasicMaterial({ color: 0x10b981, wireframe: true, transparent: true, opacity: 0.10 });
            const gridMesh = new THREE.Mesh(gridGeo, gridMat);
            gridMesh.rotation.x = -Math.PI / 2.2;
            gridMesh.position.y = -5.2;
            scene.add(gridMesh);

            let mx = 0, my = 0;
            parentWin.addEventListener("mousemove", (e) => {
              mx = (e.clientX / parentWin.innerWidth - 0.5) * 1.6;
              my = (e.clientY / parentWin.innerHeight - 0.5) * 1.0;
            });

            parentWin.addEventListener("resize", () => {
              camera.aspect = parentWin.innerWidth / parentWin.innerHeight;
              camera.updateProjectionMatrix();
              renderer.setSize(parentWin.innerWidth, parentWin.innerHeight);
            });

            let t = 0;
            function animate() {
              requestAnimationFrame(animate);
              t += 0.02;
              particles.rotation.y += 0.0008;
              particles.rotation.x += 0.0003;

              shapes.forEach((m, idx) => {
                m.rotation.x += 0.004 + idx * 0.001;
                m.rotation.y += 0.006 - idx * 0.001;
              });

              const gPos = gridGeo.attributes.position;
              for (let i = 0; i < gPos.count; i++) {
                const x = gPos.getX(i);
                const y = gPos.getY(i);
                gPos.setZ(i, Math.sin(x * 0.35 + t) * 0.35 + Math.cos(y * 0.35 + t) * 0.35);
              }
              gPos.needsUpdate = true;

              camera.position.x += (mx - camera.position.x) * 0.04;
              camera.position.y += (-my - camera.position.y) * 0.04;
              camera.lookAt(0, 0, 0);
              renderer.render(scene, camera);
            }
            animate();
          }

          if (parentWin.THREE) {
            startThree();
          } else {
            const script = parentDoc.createElement("script");
            script.src = "https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js";
            script.onload = startThree;
            parentDoc.head.appendChild(script);
          }
        } catch (err) {
          console.warn("Fullpage 3D background skipped:", err);
        }
      })();
    </script>
    """,
    height=0,
)

# Interactive 3D Three.js Hero Banner
components.html(
    """
    <!DOCTYPE html>
    <html>
    <head>
      <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body {
          overflow: hidden;
          font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
          background: transparent;
        }
        .hero-wrap {
          position: relative;
          width: 100%;
          height: 235px;
          border-radius: 18px;
          overflow: hidden;
          background: radial-gradient(circle at 22% 25%, #064e3b 0%, #0f172a 52%, #070b14 100%);
          border: 1px solid rgba(16, 185, 129, 0.38);
          box-shadow: 0 16px 40px rgba(0, 0, 0, 0.5);
        }
        #three-canvas {
          position: absolute;
          inset: 0;
          width: 100%;
          height: 100%;
          display: block;
        }
        .hero-overlay {
          position: relative;
          z-index: 2;
          height: 100%;
          display: flex;
          flex-direction: column;
          justify-content: center;
          padding: 1.8rem 2.3rem;
          background: linear-gradient(90deg, rgba(7, 11, 20, 0.88) 0%, rgba(7, 11, 20, 0.52) 58%, rgba(7, 11, 20, 0.12) 100%);
          color: #ffffff;
          pointer-events: none;
        }
        .status-pill {
          display: inline-flex;
          align-items: center;
          gap: 0.45rem;
          width: fit-content;
          background: rgba(16, 185, 129, 0.16);
          border: 1px solid rgba(16, 185, 129, 0.45);
          color: #6ee7b7;
          font-size: 0.76rem;
          font-weight: 600;
          padding: 0.22rem 0.7rem;
          border-radius: 999px;
          margin-bottom: 0.65rem;
        }
        .dot {
          width: 8px;
          height: 8px;
          border-radius: 50%;
          background: #10b981;
          box-shadow: 0 0 8px #10b981;
        }
        .hero-title {
          font-size: 2.05rem;
          font-weight: 800;
          letter-spacing: -0.02em;
          background: linear-gradient(90deg, #ffffff 0%, #6ee7b7 55%, #22d3ee 100%);
          -webkit-background-clip: text;
          -webkit-text-fill-color: transparent;
          margin-bottom: 0.4rem;
        }
        .hero-sub {
          font-size: 0.98rem;
          color: #cbd5e1;
          max-width: 640px;
          line-height: 1.45;
        }
        .badges {
          display: flex;
          flex-wrap: wrap;
          gap: 0.5rem;
          margin-top: 0.9rem;
        }
        .badge {
          background: rgba(6, 182, 212, 0.14);
          border: 1px solid rgba(34, 211, 238, 0.35);
          backdrop-filter: blur(8px);
          padding: 0.28rem 0.78rem;
          border-radius: 999px;
          font-size: 0.78rem;
          font-weight: 600;
          color: #e2e8f0;
        }
      </style>
    </head>
    <body>
      <div class="hero-wrap" id="hero-wrap">
        <canvas id="three-canvas"></canvas>
        <div class="hero-overlay">
          <div class="status-pill"><span class="dot"></span> AI Assistant Online • Ready to Chat</div>
          <div class="hero-title">🤖 AI Research &amp; Learning Chatbot</div>
          <div class="hero-sub">
            Ask anything, upload a PDF or document to summarize, generate interactive study kits, and continue multi-turn Q&amp;A.
          </div>
          <div class="badges">
            <span class="badge">💬 Multi-Turn AI Chat</span>
            <span class="badge">📄 Chat with PDFs &amp; Docs</span>
            <span class="badge">⚡ Flashcards &amp; Quizzes</span>
            <span class="badge">🕒 Recent Chats</span>
          </div>
        </div>
      </div>

      <script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>
      <script>
        (function () {
          if (typeof THREE === "undefined") return;
          const container = document.getElementById("hero-wrap");
          const canvas = document.getElementById("three-canvas");
          const width = container.clientWidth || 900;
          const height = container.clientHeight || 235;

          const scene = new THREE.Scene();
          const camera = new THREE.PerspectiveCamera(50, width / height, 0.1, 100);
          camera.position.z = 5.5;

          const renderer = new THREE.WebGLRenderer({ canvas: canvas, alpha: true, antialias: true });
          renderer.setSize(width, height);
          renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));

          // Central 3D AI Neural Core (emerald + cyan)
          const group = new THREE.Group();
          group.position.x = 2.15;

          const icoGeo = new THREE.IcosahedronGeometry(1.3, 1);
          const icoMat = new THREE.MeshBasicMaterial({
            color: 0x10b981,
            wireframe: true,
            transparent: true,
            opacity: 0.78,
          });
          const icoMesh = new THREE.Mesh(icoGeo, icoMat);
          group.add(icoMesh);

          const coreGeo = new THREE.OctahedronGeometry(0.65, 0);
          const coreMat = new THREE.MeshBasicMaterial({
            color: 0x22d3ee,
            wireframe: true,
            transparent: true,
            opacity: 0.92,
          });
          const coreMesh = new THREE.Mesh(coreGeo, coreMat);
          group.add(coreMesh);

          const ringGeo = new THREE.TorusGeometry(1.85, 0.02, 16, 100);
          const ring1 = new THREE.Mesh(ringGeo, new THREE.MeshBasicMaterial({ color: 0x34d399, transparent: true, opacity: 0.55 }));
          ring1.rotation.x = Math.PI / 3;
          group.add(ring1);

          const ring2 = new THREE.Mesh(ringGeo, new THREE.MeshBasicMaterial({ color: 0x06b6d4, transparent: true, opacity: 0.45 }));
          ring2.rotation.y = Math.PI / 3;
          group.add(ring2);

          // Orbiting 3D neural satellite nodes
          const satGroup = new THREE.Group();
          const satGeo = new THREE.SphereGeometry(0.08, 12, 12);
          const satMat = new THREE.MeshBasicMaterial({ color: 0x6ee7b7 });
          for (let i = 0; i < 6; i++) {
            const sat = new THREE.Mesh(satGeo, satMat);
            const angle = (i / 6) * Math.PI * 2;
            sat.position.set(Math.cos(angle) * 1.85, Math.sin(angle) * 0.6, Math.sin(angle) * 1.85);
            satGroup.add(sat);
          }
          group.add(satGroup);

          scene.add(group);

          // Animated 3D wave grid floor
          const gridGeo = new THREE.PlaneGeometry(16, 8, 24, 12);
          const gridMat = new THREE.MeshBasicMaterial({ color: 0x10b981, wireframe: true, transparent: true, opacity: 0.14 });
          const gridMesh = new THREE.Mesh(gridGeo, gridMat);
          gridMesh.rotation.x = -Math.PI / 2.3;
          gridMesh.position.y = -1.75;
          scene.add(gridMesh);

          const particleCount = 150;
          const posArray = new Float32Array(particleCount * 3);
          for (let i = 0; i < particleCount * 3; i++) {
            posArray[i] = (Math.random() - 0.5) * 12;
          }
          const partGeo = new THREE.BufferGeometry();
          partGeo.setAttribute("position", new THREE.BufferAttribute(posArray, 3));
          const partMat = new THREE.PointsMaterial({ size: 0.045, color: 0xa7f3d0, transparent: true, opacity: 0.75 });
          const particles = new THREE.Points(partGeo, partMat);
          scene.add(particles);

          let mouseX = 0, mouseY = 0;
          container.addEventListener("mousemove", (e) => {
            const rect = container.getBoundingClientRect();
            mouseX = ((e.clientX - rect.left) / rect.width - 0.5) * 0.8;
            mouseY = ((e.clientY - rect.top) / rect.height - 0.5) * 0.8;
          });

          window.addEventListener("resize", () => {
            const w = container.clientWidth;
            const h = container.clientHeight;
            if (!w || !h) return;
            camera.aspect = w / h;
            camera.updateProjectionMatrix();
            renderer.setSize(w, h);
          });

          let tick = 0;
          function animate() {
            requestAnimationFrame(animate);
            tick += 0.03;
            icoMesh.rotation.x += 0.005;
            icoMesh.rotation.y += 0.008;
            coreMesh.rotation.x -= 0.01;
            coreMesh.rotation.y -= 0.008;
            ring1.rotation.z += 0.006;
            ring2.rotation.z -= 0.005;
            satGroup.rotation.y += 0.012;
            satGroup.rotation.x += 0.004;
            particles.rotation.y += 0.0012;

            // Animate 3D wave grid vertices
            const pos = gridGeo.attributes.position;
            for (let i = 0; i < pos.count; i++) {
              const x = pos.getX(i);
              const y = pos.getY(i);
              pos.setZ(i, Math.sin(x * 0.6 + tick) * 0.18 + Math.cos(y * 0.6 + tick) * 0.18);
            }
            pos.needsUpdate = true;

            group.rotation.y += (mouseX - group.rotation.y) * 0.05;
            group.rotation.x += (mouseY - group.rotation.x) * 0.05;
            renderer.render(scene, camera);
          }
          animate();
        })();
      </script>
    </body>
    </html>
    """,
    height=248,
)

studio_tab, history_tab = st.tabs(["💬 AI Chat & Studio", f"🕒 Chat History ({len(st.session_state.history)})"])

with studio_tab:
    col_left, col_right = st.columns([2, 1])
    with col_left:
        topic = st.text_input(
            "Enter a Research Topic",
            placeholder="e.g., Quantum Computing, Transformer Architecture, Neural Networks...",
        )
        custom_focus = st.text_input(
            "Custom Instruction / Focus (Optional)",
            placeholder="e.g., Summarize for a beginner, focus on practical applications, highlight formulas...",
        )
    with col_right:
        uploaded_file = st.file_uploader(
            "Upload PDF, TXT, or MD (Optional)",
            type=["pdf", "txt", "md"],
            help="Upload a document to summarize and build a study kit from its contents.",
        )

    if st.button("✨ Get Basic Info", type="primary", use_container_width=True):
        if not topic and not uploaded_file:
            st.warning("Please enter a topic or upload a PDF/text file first.")
        else:
            active_model = get_model(model_choice)

            try:
                with st.status("Generating basic info...", expanded=True) as status:
                    if uploaded_file is not None:
                        st.write("📄 Extracting text from uploaded file...")
                        context_text, source_label = extract_file_text(uploaded_file)
                        effective_topic = topic.strip() or uploaded_file.name.rsplit(".", 1)[0]
                        if not context_text:
                            st.warning("Could not extract readable text from the uploaded file. Using topic name instead.")
                    else:
                        st.write("🌐 Fetching Wikipedia reference...")
                        effective_topic = topic.strip()
                        context_text = scrape_topic(effective_topic)
                        source_label = "Wikipedia" if context_text else "AI Knowledge"

                    effective_focus = custom_focus.strip() or "General comprehensive overview"

                    st.write("📝 Writing basic info & summary...")
                    summary = (PromptTemplate.from_template(summary_prompt) | active_model | parser).invoke(
                        {
                            "topic": effective_topic,
                            "focus": effective_focus,
                            "context": context_text,
                        }
                    )

                    new_report = {
                        "id": datetime.now().strftime("%Y%m%d%H%M%S%f"),
                        "timestamp": datetime.now().strftime("%b %d, %Y %I:%M %p"),
                        "topic": effective_topic,
                        "focus": effective_focus,
                        "source": source_label,
                        "context": context_text[:4000],
                        "model": model_choice,
                        "difficulty": difficulty_choice,
                        "summary": summary,
                        "key_concepts": None,
                        "flashcards": None,
                        "quiz": None,
                        "roadmap": None,
                        "projects": None,
                        "extras_declined": False,
                        "chat": [],
                    }
                    st.session_state.active_report = new_report
                    st.session_state.chat_messages = []
                    st.session_state.history.insert(0, new_report)
                    status.update(label="✅ Basic Info Ready!", state="complete", expanded=False)
            except Exception as exc:
                err_msg = str(exc)
                if "RESOURCE_EXHAUSTED" in err_msg or "429" in err_msg:
                    st.error(
                        "API quota exhausted for the selected model. "
                        "Try switching to **Groq (Free)** in the sidebar."
                    )
                elif "402" in err_msg or "Payment Required" in err_msg:
                    st.error(
                        "Free inference credits are exhausted. "
                        "Try switching to **Groq (Free)** in the sidebar."
                    )
                else:
                    st.error(f"Failed to generate basic info: {err_msg}")
                st.stop()

    # Display active report, optional extras prompt, & follow-up chat
    if st.session_state.active_report is not None:
        active_rep = st.session_state.active_report
        st.markdown("---")
        render_report(active_rep, key_prefix="active")

        missing_extras = [
            (k, label)
            for k, label in [
                ("key_concepts", "🧠 Key Concepts"),
                ("flashcards", "🃏 Flashcards"),
                ("quiz", "📝 Quiz Questions"),
                ("roadmap", "🗺️ Learning Roadmap"),
                ("projects", "💡 Project Ideas"),
            ]
            if not active_rep.get(k)
        ]

        if missing_extras and not active_rep.get("extras_declined"):
            st.markdown("---")
            st.info("🤖 **Would you like me to generate additional study materials for this topic?**")
            selected_extras = st.multiselect(
                "Select what you need (or click 'No, Basic Info is Enough'):",
                options=[label for _, label in missing_extras],
                default=[],
                key=f"extras_select_{active_rep['id']}",
            )
            b1, b2 = st.columns([1, 1])
            with b1:
                if st.button("✅ Yes, Create Selected", type="primary", use_container_width=True):
                    if not selected_extras:
                        st.warning("Please select at least one item above, or click 'No, Basic Info is Enough'.")
                    else:
                        active_model = get_model(model_choice)
                        label_to_key = {label: k for k, label in missing_extras}
                        chosen_keys = [label_to_key[lbl] for lbl in selected_extras]

                        easy_chain = PromptTemplate.from_template(quiz_prompt_base.replace("{num}", "5")) | active_model | parser
                        medium_chain = PromptTemplate.from_template(quiz_prompt_base.replace("{num}", "10")) | active_model | parser
                        hard_chain = PromptTemplate.from_template(quiz_prompt_base.replace("{num}", "15")) | active_model | parser
                        quiz_branch = RunnableBranch(
                            (lambda x: x["difficulty"] == "Hard", hard_chain),
                            (lambda x: x["difficulty"] == "Medium", medium_chain),
                            easy_chain,
                        )

                        chain_map = {}
                        if "key_concepts" in chosen_keys:
                            chain_map["key_concepts"] = PromptTemplate.from_template(key_concept_prompt) | active_model | parser
                        if "flashcards" in chosen_keys:
                            chain_map["flashcards"] = PromptTemplate.from_template(flashcard_prompt) | active_model | parser
                        if "quiz" in chosen_keys:
                            chain_map["quiz"] = quiz_branch
                        if "roadmap" in chosen_keys:
                            chain_map["roadmap"] = PromptTemplate.from_template(roadmap_prompt) | active_model | parser
                        if "projects" in chosen_keys:
                            chain_map["projects"] = PromptTemplate.from_template(project_prompt) | active_model | parser

                        try:
                            with st.spinner("Creating your selected study materials..."):
                                extra_results = RunnableParallel(**chain_map).invoke(
                                    {
                                        "topic": active_rep["topic"],
                                        "difficulty": active_rep["difficulty"],
                                    }
                                )
                            for k, val in extra_results.items():
                                active_rep[k] = val
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Failed to generate selected items: {exc}")
            with b2:
                if st.button("❌ No, Basic Info is Enough", use_container_width=True):
                    active_rep["extras_declined"] = True
                    st.rerun()

        st.markdown("---")
        st.subheader("💬 Ask Follow-up Questions about this Topic / Document")
        for msg in st.session_state.chat_messages:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

        follow_up = st.chat_input("Ask a question about the summary, PDF, or concepts...")
        if follow_up:
            st.session_state.chat_messages.append({"role": "user", "content": follow_up})
            with st.chat_message("user"):
                st.markdown(follow_up)

            with st.chat_message("assistant"):
                with st.spinner("Thinking..."):
                    active_model = get_model(model_choice)
                    qa_prompt = PromptTemplate.from_template(
                        "You are a helpful research and learning assistant.\n"
                        "Topic: {topic}\n"
                        "Reference Material:\n{context}\n\n"
                        "Summary:\n{summary}\n\n"
                        "User Question: {question}\n"
                        "Provide a clear, accurate, and concise answer."
                    )
                    answer = (qa_prompt | active_model | parser).invoke(
                        {
                            "topic": st.session_state.active_report["topic"],
                            "context": st.session_state.active_report.get("context", ""),
                            "summary": st.session_state.active_report["summary"],
                            "question": follow_up,
                        }
                    )
                    st.markdown(answer)
            st.session_state.chat_messages.append({"role": "assistant", "content": answer})
            st.session_state.active_report["chat"] = list(st.session_state.chat_messages)

with history_tab:
    st.subheader("🕒 Recent Chats & Generated Reports")
    if not st.session_state.history:
        st.info("No recent chats yet. Generate a report in the **Research Studio** tab to see your history here!")
    else:
        if st.button("🗑️ Clear Recent History"):
            st.session_state.history = []
            st.session_state.active_report = None
            st.session_state.chat_messages = []
            st.rerun()

        for idx, item in enumerate(st.session_state.history):
            chat_count = len(item.get("chat", [])) // 2
            header = (
                f"📌 **{item['topic']}** — {item['source']} • {item['model']} "
                f"• {item['timestamp']} ({chat_count} follow-up Q&As)"
            )
            with st.expander(header, expanded=(idx == 0)):
                if st.button("🔄 Load into Research Studio", key=f"load_{item['id']}"):
                    st.session_state.active_report = item
                    st.session_state.chat_messages = list(item.get("chat", []))
                    st.success(f"Loaded **{item['topic']}** into Research Studio! Switch to the Research Studio tab.")
                render_report(item, key_prefix=f"hist_{item['id']}")
                if item.get("chat"):
                    st.markdown("#### 💬 Follow-up Q&A History")
                    for msg in item["chat"]:
                        with st.chat_message(msg["role"]):
                            st.markdown(msg["content"])
