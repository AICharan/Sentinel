# Hackathon Policy Compliance Review

Reference: user-provided "Global Codex Hackathon [Singapore] Participant Guide".

## Non-Compliant Items Found

1. **Banned project type: Streamlit Applications**
- Current repo originally runs via `streamlit run app.py`.
- Files:
  - `app.py`
  - `ui/pipeline_monitor.py`
  - `ui/investigation_feed.py`
  - `ui/lineage_view.py`
  - `ui/chat.py`
  - `ui/components.py`
- Why non-compliant:
  - Guide explicitly lists "Streamlit Applications" under strict NO anti-projects.
- Required change:
  - Replace runtime UI with non-Streamlit frontend.
- Implemented change:
  - Added React UI in `frontend/`.
  - Added FastAPI backend in `backend/api.py`.
  - Updated startup docs to use API + React.

2. **Dependency profile implied Streamlit runtime**
- Original dependencies included:
  - `streamlit>=1.32.0`
  - `streamlit-agraph>=0.0.45`
- Why non-compliant:
  - Keeps project on banned framework path.
- Required change:
  - Remove Streamlit dependencies from required runtime.
- Implemented change:
  - `requirements.txt` now uses API-focused backend dependencies (`fastapi`, `uvicorn`) and removes Streamlit packages.

## Compliant/No-Issue Against Provided Guide

1. Not an AI mental health advisor.
2. Not a basic RAG app.
3. Not an image analyzer app.
4. Not education chatbot / nutrition coach / job screener / personality analyzer.
5. No medical-advice generation intent in current scope.

## Recommended Submission Positioning

To stay safely compliant in judging:

1. Demo only React + FastAPI flow (do not run Streamlit UI in demo video).
2. In narration, explicitly state that Streamlit prototype was replaced due to policy.
3. Keep `app.py` and `ui/*` out of startup instructions and demo commands.

