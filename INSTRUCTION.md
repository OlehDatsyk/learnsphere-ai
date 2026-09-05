# LearnSphere AI - Beginner-Friendly Setup & Usage Guide

This guide assumes no prior experience. Follow the steps in order.

## 1. What is LearnSphere AI?

LearnSphere AI is a learning and assessment web application that runs on your own computer (or in the cloud on Render). You create courses and topics, study lessons, take assessments, and the app tracks your real progress and mastery over time. It can optionally use AI (OpenAI, Anthropic Claude, or Google Gemini) to generate lessons and questions, mark open-ended answers, and give you personalised feedback - but it works perfectly well with no AI configured at all.

## 2. What You Need

- A Windows or macOS computer.
- About 15 minutes for first-time setup.
- (Optional) An API key from OpenAI, Anthropic, and/or Google, if you want AI features.

## 3. Installing Python

LearnSphere AI needs **Python 3.11 or newer**.

- **Windows**: go to [python.org/downloads](https://www.python.org/downloads/), download the latest Python 3 installer, run it, and make sure you tick **"Add Python to PATH"** before clicking Install.
- **macOS**: Python 3 is often already installed. To check, open **Terminal** and type `python3 --version`. If it's missing or older than 3.11, install it from [python.org/downloads](https://www.python.org/downloads/) or run `brew install python3` if you have Homebrew.

## 4. (Optional) Installing VS Code

VS Code is a free code editor, handy if you want to look at or tweak the project. Download it from [code.visualstudio.com](https://code.visualstudio.com/) and install it. It is not required just to run the app.

## 5. Getting the Project onto Your Computer

If you downloaded a ZIP file, extract it to a folder you'll remember, e.g. `Documents\learnsphere-ai` (Windows) or `~/learnsphere-ai` (Mac). If you're using Git, clone the repository into a folder.

## 6. Setting Up Your `.env` File

Inside the project folder there is a file called `.env.example`. This lists every setting the app understands, with no real values filled in. Copy it to a new file named exactly `.env` in the same folder:

- **Windows**: right-click `.env.example` -> Copy, then Paste, then rename the copy to `.env`.
- **Mac**: in Terminal, inside the project folder, run `cp .env.example .env`.

You can leave every AI key blank for now - the app runs fine without them. The `Start App` scripts (steps 12-13) will also create `.env` for you automatically if you forget this step.

## 7. (Optional) Setting Up OpenAI

1. Go to [platform.openai.com](https://platform.openai.com/) and create an account / sign in.
2. Create an API key under your account's API keys page.
3. Open `.env` in a text editor and paste it after `OPENAI_API_KEY=`, e.g. `OPENAI_API_KEY=sk-...`.

## 8. (Optional) Setting Up Claude (Anthropic)

1. Go to [console.anthropic.com](https://console.anthropic.com/) and create an account / sign in.
2. Create an API key.
3. Paste it after `ANTHROPIC_API_KEY=` in your `.env` file.

## 9. (Optional) Setting Up Gemini (Google)

1. Go to [aistudio.google.com](https://aistudio.google.com/) (Google AI Studio) and create an API key.
2. Paste it after `GEMINI_API_KEY=` in your `.env` file.

You do not need all three - one is enough to enable AI features, and having two or more enables automatic fallback if one is unavailable.

## 10. Installing Dependencies

You normally don't need to do this by hand - the `Start App` scripts (steps 12-13) do it automatically. If you want to do it manually, see the "Manual startup" section in `README.md`.

## 11. Manual Startup (Advanced)

If you prefer the command line directly:

```bash
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn app:app --host 127.0.0.1 --port 8000 --reload
```

Then open `http://localhost:8000` in your browser.

## 12. Starting the App on Windows

Double-click **`Start App.bat`** in the project folder. A window will open and:
1. Check for Python and create a virtual environment if needed.
2. Install all required packages (only takes a while the first time).
3. Create `.env` from `.env.example` if you skipped step 6.
4. Start the server in its own window.
5. Wait until the server responds to a health check.
6. Open the app in Chrome (or your default browser).

Keep the server window open while you use the app. Closing it (or pressing Ctrl+C inside it) stops the app.

## 13. Starting the App on macOS

The first time only, make the script executable. In Terminal, inside the project folder:
```bash
chmod +x "Start App (Mac).command"
```
Then double-click **`Start App (Mac).command`** in Finder (you may need to right-click -> Open the first time, since it's from an unidentified developer). It performs the same steps as the Windows script and opens `http://localhost:8000` in your browser. Server logs are written to `learnsphere_server.log` in the project folder.

## 14. Creating a Course

Open the app, go to **Courses**, and click **+ New Course**. Give it a name, subject, difficulty, description, and learning goal, then save. Your new course appears as a card and becomes selectable from the course switcher in the sidebar.

## 15. Creating Topics

Select your course (via the sidebar dropdown), go to **Topics**, and click **+ New Topic**. Topics belong to a course and can be reordered with the up/down buttons.

## 16. Generating a Lesson

Open a topic, go to its **Lessons** tab, and click **✨ Generate Lesson with AI** (requires at least one AI provider configured). Choose difficulty, duration, explanation style, and optionally paste source material to ground the lesson in. If no AI provider is configured, use **+ Add Lesson Manually** instead.

## 17. Studying a Lesson

Click a lesson to open the Lesson Reader: objectives, introduction, key concepts, detailed explanation, examples, important terms, common mistakes, a short knowledge check, summary and next steps. Click **Mark Lesson Complete** when you're done - this feeds into your topic's mastery score.

## 18. Creating an Assessment

From a topic's **Question Bank** tab, click **✨ Generate Assessment with AI** to auto-generate (and reuse existing) questions, or add questions manually first and then assemble an assessment from the **Assessments** view.

## 19. Taking an Assessment

Go to **Assessments**, click **Take Assessment**. Answer each question, then click **Submit Assessment**. You'll be marked and taken straight to your Results.

## 20. Understanding Marking

Multiple-choice, true/false and short-answer questions are marked instantly and exactly by the app itself - not by AI. You'll see a **"Deterministic"** badge on these. This is intentional and explained in the README's "Core Education Principle" section.

## 21. Open-Response AI Marking

Open-ended answers are marked by AI against a rubric you (or AI) defined when the question was created. You'll see an **"AI-Assisted Marking"** badge, the marks awarded per criterion, feedback, and a confidence score. If confidence is low, the answer is flagged **"needs_review"**. You can click **Re-Mark with AI** to try again - the previous marking is kept, not overwritten.

## 22. Mastery

The **Mastery** view shows each topic's mastery score (0-100) and level, plus a transparent breakdown of exactly how it was calculated (recent assessment average, lesson completion, knowledge check engagement, evidence confidence). This is never a single quiz score and never invented by AI.

## 23. Adaptive Difficulty

After every submitted assessment, the app deterministically checks your last couple of scores on that topic and recommends whether your next assessment should be easier, the same, or harder - shown on your Results page.

## 24. Revision Plan

Go to **Revision** and click **✨ Generate Revision Plan**. It prioritises your weakest topics (based on real mastery scores), with a reason, suggested duration, and an activity for each - plus a weekly study plan below.

## 25. AI Tutor

Go to **AI Tutor**, optionally pick a focus topic, and ask questions like "Explain this more simply" or "Why was my answer wrong?". The tutor only uses your current course/topic/lesson and your real weak areas - it will tell you when it's not sure rather than make something up.

## 26. Progress Dashboard

**Dashboard** shows real, calculated stats (active courses, lessons completed, assessments taken, average score, topics mastered, study streak, etc.). **Progress** shows charts: score over time, mastery by topic, correct vs incorrect, attempts over time, and revision completion - all from your real activity.

## 27. Reports

Go to **Reports**, pick a report type (course progress, topic mastery, revision, learning summary, or a specific assessment report), choose a format (view in-app, Markdown, HTML, or plain text), and click **Generate Report**. You can download the result.

## 28. Provider Fallback

If you have more than one AI provider configured, "Automatic" mode (the default everywhere) tries them in order (OpenAI -> Claude -> Gemini by default) and automatically falls back if one fails - you'll see which provider was actually used and whether a fallback happened. Visit **AI Providers** to test each one and see configured/available status and latency (API keys are never shown).

## 29. Troubleshooting

- **"Python was not found"**: reinstall Python and make sure "Add Python to PATH" was checked (Windows), or install via Homebrew (Mac).
- **The browser didn't open automatically**: manually visit `http://localhost:8000`.
- **Dependency installation failed**: check your internet connection, and that you have permission to write to the project folder.
- **Port 8000 already in use**: close whatever else is using it, or edit the startup script / manual command to use a different `--port`.
- **AI features say "No AI provider configured"**: this is expected until you add at least one key to `.env`, then restart the app.
- **AI features fail even with a key set**: check the key is correct and has available quota; visit **AI Providers** and click **Test** to see the specific error category (invalid key, rate limit, timeout, etc.).

## 30. Uploading to GitHub

```bash
cd learnsphere-ai
git init
git add .
git commit -m "Initial commit: LearnSphere AI"
git branch -M main
git remote add origin https://github.com/<your-username>/learnsphere-ai.git
git push -u origin main
```
Your `.env` file (with real keys, if any) is excluded automatically by `.gitignore` - only `.env.example` is uploaded.

## 31. Deploying to Render

1. Sign in to [render.com](https://render.com/) and connect your GitHub account.
2. Click **New +** -> **Web Service**, and pick your `learnsphere-ai` repository.
3. Set **Build Command** to `pip install -r requirements.txt`.
4. Set **Start Command** to `uvicorn app:app --host 0.0.0.0 --port $PORT`.
5. Click **Create Web Service**.

## 32. Render Environment Variables

In your Render service's **Environment** tab, add whichever of these you want (all optional except noted):
- `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`
- `OPENAI_MODEL`, `ANTHROPIC_MODEL`, `GEMINI_MODEL` (defaults are sensible if omitted)
- `DATABASE_URL` (recommended for production - a managed PostgreSQL URL; without it, SQLite is used, which does **not** persist across deploys on Render's free tier)
- `PASS_THRESHOLD_PERCENT`, `MASTERY_THRESHOLD_PERCENT`, `DEFAULT_QUIZ_SIZE`, `MAX_AI_RETRIES`, `MAX_UPLOAD_SIZE_MB` (all have working defaults)

## 33. Stopping the App

- **Windows**: close the "LearnSphere AI Server" window, or press Ctrl+C inside it.
- **macOS**: close the Terminal window running the script, or press Ctrl+C, or run `kill <PID>` using the process ID printed when it started.

---

Built by **Oleh Datsyk**
