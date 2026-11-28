import streamlit as st
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq
from langchain_openai import ChatOpenAI
from langchain_huggingface import HuggingFaceEndpoint, ChatHuggingFace
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import PromptTemplate
from langchain_core.runnables import RunnableParallel, RunnableBranch
from dotenv import load_dotenv
from typing import TypedDict
from pydantic import BaseModel
import requests
from bs4 import BeautifulSoup
import os

load_dotenv()
parser = StrOutputParser()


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
    return "\n".join(lines)[:3000]



summary_prompt = "You are an expert educator.\n Summarize the following topic: \n {topic} \n Reference: \n {context} \n Include: \n - Summary \n - Important Concepts"

key_concept_prompt = "You are an expert educator. \n List the key concepts for: \n {topic} \n Include: \n - Concept Name \n - Brief Explanation"

quiz_prompt_base = "You are an expert educator.\n Generate {num} quiz questions for: \n {topic} \n Include multiple choice options and correct answers."

flashcard_prompt = "You are an expert educator.\n Create 5 flashcards for: \n {topic} \n Each with Front: Term and Back: Definition."

roadmap_prompt = "You are an expert educator.\n Generate a learning roadmap for: \n {topic} \n Include step by step learning path."

project_prompt = "You are an expert educator.\n Suggest 5 project ideas for: \n {topic} \n Each with title, description and key skills."



st.sidebar.title("Setting")
model_choice = st.sidebar.selectbox(
    "Select Model",
    ["Groq (Free)", "Google Gemini", "Hugging Face", "OpenAI"],
    index=0,
)
difficulty_choice = st.sidebar.selectbox("Select Quiz Difficulty", ["Easy", "Medium", "Hard"])

st.sidebar.markdown("---")
st.sidebar.subheader("API Keys (Optional)")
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


def get_model(choice: str):
    if choice == "Groq (Free)":
        api_key = get_secret("GROQ_API_KEY")
        if not api_key:
            st.error("Groq API key is missing. Set GROQ_API_KEY in Streamlit Secrets.")
            st.stop()
        return ChatGroq(model="llama-3.1-8b-instant", api_key=api_key)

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


st.title("Research")
topic = st.text_input("Enter your Topic")

if st.button("Generate Report"):
    if not topic:
        st.warning("Please enter a topic first")
    else:
        active_model = get_model(model_choice)

        def gen_sec(template, variables, model):
            chain = PromptTemplate.from_template(template) | model | parser
            return chain.invoke(variables)

        try:
            with st.status("Generating research report...", expanded=True) as status:
                st.write("Fetching topic reference...")
                scraped_text = scrape_topic(topic)

                easy_chain = PromptTemplate.from_template(quiz_prompt_base.replace("{num}", "5")) | active_model | parser
                medium_chain = PromptTemplate.from_template(quiz_prompt_base.replace("{num}", "10")) | active_model | parser
                hard_chain = PromptTemplate.from_template(quiz_prompt_base.replace("{num}", "15")) | active_model | parser

                quiz_branch = RunnableBranch(
                    (lambda x: x["difficulty"] == "Hard", hard_chain),
                    (lambda x: x["difficulty"] == "Medium", medium_chain),
                    easy_chain,
                )

                st.write("Generating summary, quiz, flashcards, and project ideas in parallel...")
                wave1_chain = RunnableParallel(
                    summary=PromptTemplate.from_template(summary_prompt) | active_model | parser,
                    quiz=quiz_branch,
                    flashcards=PromptTemplate.from_template(flashcard_prompt) | active_model | parser,
                    projects=PromptTemplate.from_template(project_prompt) | active_model | parser,
                )
                wave1_results = wave1_chain.invoke(
                    {"topic": topic, "context": scraped_text, "difficulty": difficulty_choice}
                )
                summary = wave1_results["summary"]
                quiz_question = wave1_results["quiz"]

                st.write("Extracting key concepts...")
                key_concepts_seq = gen_sec(key_concept_prompt, {"topic": summary}, active_model)

                st.write("Building learning roadmap...")
                roadmap = gen_sec(roadmap_prompt, {"topic": key_concepts_seq}, active_model)

                parallel_results = {
                    "flashcards": wave1_results["flashcards"],
                    "projects": wave1_results["projects"],
                }
                status.update(label="Report generated!", state="complete", expanded=False)
        except Exception as exc:
            err_msg = str(exc)
            if "RESOURCE_EXHAUSTED" in err_msg or "429" in err_msg:
                st.error(
                    "API quota exhausted for the selected model. "
                    "Try switching to **Groq (Free)** in the sidebar — it has generous free limits."
                )
            elif "402" in err_msg or "Payment Required" in err_msg:
                st.error(
                    "Free inference credits are exhausted. "
                    "Try switching to **Groq (Free)** in the sidebar."
                )
            else:
                st.error(f"Failed to generate report: {err_msg}")
            st.stop()

        with st.expander("Summary"):
            st.write(summary)

        with st.expander("Key Concept"):
            st.write(key_concepts_seq)

        with st.expander("Flashcard"):
            st.write(parallel_results["flashcards"])

        with st.expander("Quiz Question"):
            st.write(quiz_question)

        with st.expander("Roadmap"):
            st.write(roadmap)

        with st.expander("Project Ideas"):
            st.write(parallel_results["projects"])
