# CineLearn

**Personalized Educational Video Generation**

CineLearn is a personalized educational video generation system that creates learning videos based on a learner's knowledge level, existing skills, and personal interests.

## Features

- **Personalized Learning:** Adapts explanations according to beginner, intermediate, and advanced levels.
- **Interest-Based Examples:** Incorporates learner interests to make abstract concepts easier to understand.
- **LLM-Based Planning:** Generates structured teaching outlines and storyboards.
- **Code-Based Animation:** Uses Manim to generate educational animations.
- **Automated Narration:** Generates speech and synchronizes audio with video.
- **Visual Planning:** Supports visual planning for Manim animations, real-world photographs, and optional Blender-based visuals.
- **Feedback and Refinement:** Supports video feedback and animation-code refinement.

## Sample Videos

Click **Watch** to view the generated videos.

| Topic | Watch |
|---|---|
| Breadth First Search and Depth First Search | [▶ Watch](./sample_videos/Breadth_First_Search_and_Depth_First_Search.mp4) |
| BFS and DFS – Basketball | [▶ Watch](./sample_videos/Breadth_First_Search_and_Depth_First_Search_Basketball.mp4) |
| BFS and DFS – Cooking | [▶ Watch](./sample_videos/Breadth_First_Search_and_Depth_First_Search_Cooking.mp4) |
| BFS and DFS – Cricket | [▶ Watch](./sample_videos/Breadth_First_Search_and_Depth_First_Search_Cricket.mp4) |
| BFS and DFS – Adventure | [▶ Watch](./sample_videos/Breadth_First_Search_and_Depth_First_Search_adventure.mp4) |
| BFS and DFS – Dancing | [▶ Watch](./sample_videos/Breadth_First_Search_and_Depth_First_Search_dancing.mp4) |
| BFS and DFS – History | [▶ Watch](./sample_videos/Breadth_First_Search_and_Depth_First_Search_history.mp4) |
| BFS and DFS – Throwball | [▶ Watch](./sample_videos/Breadth_First_Search_and_Depth_First_Search_throwball.mp4) |
| BFS and DFS – Travelling | [▶ Watch](./sample_videos/Breadth_First_Search_and_Depth_First_Search_travelling.mp4) |
| BFS and DFS – Volleyball | [▶ Watch](./sample_videos/Breadth_First_Search_and_Depth_First_Search_volleyball.mp4) |
| BFS and DFS – Anime | [▶ Watch](./sample_videos/Breadth_First_Search_and_Depth_First_Search_watching_anime.mp4) |
| BFS and DFS – Korean Series | [▶ Watch](./sample_videos/Breadth_First_Search_and_Depth_First_Search_watching_korean_series.mp4) |
| BFS and DFS – Football | [▶ Watch](./sample_videos/Depth_First_Search_and_Breadth_First_Search_football.mp4) |
| Generative AI Introduction | [▶ Watch](./sample_videos/Generative_AI_Introduction.mp4) |
| Large Language Models | [▶ Watch](./sample_videos/Large_Language_Models.mp4) |
| Linear Transformations and Matrices | [▶ Watch](./sample_videos/Linear_transformations_and_matrices.mp4) |
| Retrieval-Augmented Generation (RAG) | [▶ Watch](./sample_videos/Retrieval-Augmented_Generation_%28RAG%29.mp4) |
| Supervised Learning | [▶ Watch](./sample_videos/Supervised_Learning.mp4) |

## Project Structure

```text
CineLearn/
├── assets/
├── figures/
├── prompts/
├── sample_videos/
├── src/
├── .gitignore
├── LICENSE
├── README.md
└── requirements.txt
```

## Installation

### 1. Clone the repository

```bash
git clone <YOUR_GITHUB_REPOSITORY_URL>
cd CineLearn
```

### 2. Create a virtual environment

**Windows:**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**Linux/macOS:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Install system requirements

CineLearn uses Manim and FFmpeg for video generation. Install the required system dependencies by following the [Manim installation guide](https://docs.manim.community/en/stable/installation.html).

Blender is an optional external application for the visual-asset pipeline and must be installed separately.

## API Configuration

CineLearn supports Gemini and other configured LLM providers.

Configure your API credentials locally before running the project. For Gemini, obtain an API key from [Google AI Studio](https://aistudio.google.com/).

**Do not upload API keys, `api_config.json`, or other secret credentials to GitHub.**

## Running the Project

If your `agent.py` file is located inside `src/`, run:

```powershell
python .\src\agent.py `
  --API Gemini `
  --knowledge_point "Breadth First Search and Depth First Search" `
  --learner_level beginner `
  --learner_skills "Python,Mathematics" `
  --learner_interests "History"
```

Available learner levels:

- `beginner`
- `intermediate`
- `advanced`

Skills and interests can be provided as comma-separated values.

For other command-line options, run:

```bash
python src/agent.py --help
```

## Visual Planning

The visual planning components support three visual types:

- **Manim:** Code-generated educational animations.
- **Real Images:** Photographs retrieved from Wikimedia Commons, with source and licence metadata.
- **Blender:** Optional photo-based 2.5D camera animations. These are not fully modelled 3D scenes.

The visual-asset processing components are included in the project. Their integration into the final video-generation workflow may require additional configuration.

## Acknowledgements

CineLearn builds upon the code-centric educational video generation approach of [Code2Video](https://github.com/showlab/Code2Video).
