import streamlit as st
import xxhash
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
hf_token = os.getenv("HUGGINGFACEHUB_API_KEY")
parser = StrOutputParser()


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
    response = requests.get(url, timeout=10)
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
model_choice = st.sidebar.selectbox("Select Model", ["OpenAI", "Hugging Face"])
difficulty_choice = st.sidebar.selectbox("Select Quiz Difficulty", ["Easy", "Medium", "Hard"])



openai_model = ChatOpenAI(model='gpt-5.4-nano-2026-03-17')

hf_model = ChatHuggingFace(llm=HuggingFaceEndpoint(
    repo_id='Qwen/Qwen2.5-7B-Instruct',
    task='text-generation',
    huggingfacehub_api_token=hf_token
))



st.title("Research")
topic = st.text_input("Enter your Topic")

if st.button("Generate Report"):
    if not topic:
        st.warning("Please enter a topic first")
    else:
        def gen_sec(template, variables, model):
            chain = PromptTemplate.from_template(template) | model | parser
            chain.get_graph().print_ascii()
            return chain.invoke(variables)
        

        
        scraped_text = scrape_topic(topic)                                             
        
        summary = gen_sec(summary_prompt,{"topic": topic,"context": scraped_text}, openai_model)  
        
        key_concepts_seq = gen_sec(key_concept_prompt,{"topic": summary},openai_model)             
        
        roadmap = gen_sec(roadmap_prompt,{"topic": key_concepts_seq}, hf_model)             


        easy_chain = PromptTemplate.from_template(quiz_prompt_base.replace("{num}", "5"))  | hf_model | parser
        
        medium_chain = PromptTemplate.from_template(quiz_prompt_base.replace("{num}", "10")) | hf_model | parser
        
        hard_chain = PromptTemplate.from_template(quiz_prompt_base.replace("{num}", "15")) | hf_model | parser

        quiz_branch = RunnableBranch(
            (lambda x: x["difficulty"] == "Hard",   hard_chain),
            (lambda x: x["difficulty"] == "Medium", medium_chain),
            easy_chain
        )

        quiz_question = quiz_branch.invoke({"topic": topic, "difficulty": difficulty_choice})
        quiz_branch.get_graph().print_ascii()

       
        parallel_chain = RunnableParallel(
            flashcards = PromptTemplate.from_template(flashcard_prompt) | openai_model | parser,
            projects = PromptTemplate.from_template(project_prompt) | hf_model | parser,
        )

        parallel_chain.get_graph().print_ascii()
        
        parallel_results = parallel_chain.invoke({"topic": topic})
        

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