# Orbit · AI Research & Learning Assistant

Orbit is a Streamlit research studio. Open any **Discover topics** card to try a short lesson, flip through flashcards, and take a quiz without an API key. Shuffle to see the other four lessons.

Use the sun or moon in the header to switch between light and dark mode. Orbit starts with your device preference and remembers your choice in this browser.

## Run locally

From the repository root, using Python 3.12, run

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Use the repository root so Streamlit loads `.streamlit/config.toml` and serves the local fonts. No JavaScript build is required. The notebook illustrations are bundled with the interface. Animations follow the reduced motion preference in Settings or your operating system.

## Research a topic

1. Choose a provider in **Settings** and enter a session key, or supply a key through the environment or Streamlit Secrets. The supported variables are `GROQ_API_KEY`, `GOOGLE_API_KEY`, `OPENAI_API_KEY` and `HUGGINGFACEHUB_API_TOKEN`.
2. Enter a topic or attach a PDF, TXT or MD file up to 12 MB. Use **Customize** to set a study focus and quiz difficulty.
3. Choose any extra study materials and select **Research**. You can add sections later, ask follow-up questions in **Chat**, and export the report as Markdown.

Topic-only requests try English Wikipedia first. If it is unavailable, the report identifies AI knowledge as the source. For uploads, the first 10,000 extracted characters are used as context. The selected provider receives your prompt and context and may charge for each generated section. The app displays Markdown if a provider returns exercises in an unexpected format.

Discover bookmarks and completion marks stay in browser storage. Generated reports, their bookmarks and chat history are session-only. Export reports you want to keep before reloading the page.

## Offline checks

```sh
python -m unittest discover -s tests -v
```

The tests use a local LangChain runnable. They cover the study workflow, lesson data, uploads, reference fallback and safe rendering of model output. The bundled fonts and Lucide icons include their licenses in `static/` and `ui/`.
