# Velox.ai Flask API

This folder contains the extracted Flask backend. It replaces the Colab/ngrok-only notebook workflow with a local API that the React frontend can call.

## Requirements

- Python 3.10 or newer (Python 3.11 recommended)
- FFmpeg installed and available on `PATH` for YouTube audio conversion/transcription
- An OpenRouter API key for AI summarization

## Windows PowerShell setup

Run these commands from the repository root:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r backend/requirements.txt
Copy-Item backend/.env.example backend/.env
```

Open `backend/.env` and set `OPENROUTER_API_KEY`. Keep this key on the backend only. Never put it in a `VITE_*` variable or commit `backend/.env`.

Start the API from the repository root:

```powershell
python backend/app.py
```

The API runs at `http://127.0.0.1:5000`. Check `http://127.0.0.1:5000/health`.

## Frontend connection

At the repository root, create `.env` from `.env.example` if you have not already:

```powershell
Copy-Item .env.example .env
```

Set:

```env
VITE_API_BASE_URL=http://127.0.0.1:5000
```

Run the frontend in a second terminal:

```powershell
npm install
npm run dev
```

## API

### `GET /health`

Returns service status and whether an OpenRouter key is configured. It does not expose the key.

### `POST /summarize`

For PDF/DOCX, send `multipart/form-data`:
- `file`: file bytes
- `input_type`: `pdf` or `docx`

For text/YouTube, send JSON:

```json
{
  "input_type": "text",
  "input_source": "Paste learning material here."
}
```

Successful responses include `final_summary`, `extracted_text_length`, `chunk_count`, and processing timings. Errors return an `error` message with an appropriate HTTP status.

## Notes and limitations

- Scanned/image-only PDFs are not OCR'd in this build; they need selectable text.
- YouTube processing downloads audio with yt-dlp and transcribes it using faster-whisper. The first request may download the Whisper model and take longer.
- CPU/int8 Whisper is the default for portability. Set `WHISPER_DEVICE` and `WHISPER_COMPUTE_TYPE` in `backend/.env` if you have a supported GPU environment.
- Large documents are split into chunks and summarized sequentially to avoid launching unbounded concurrent provider requests.
- The API is intended for local development. Production deployment still needs authentication, persistent storage, job queueing, request throttling, stronger operational monitoring, and deployment-specific CORS settings.

## Tests

From the repository root, run `python -m unittest discover -s backend/tests -v`.
