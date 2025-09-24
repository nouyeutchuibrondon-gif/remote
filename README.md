# NouyeutchuiBrondon/remote-door-lock

Remote door lock using an ESP32 (Arduino framework), React (frontend), and Flask (backend). This README explains the repository layout and gives detailed steps to run the system locally for development.

## Repository structure

Top-level layout (important folders and files):

- `backend/` — Flask API and server code (entrypoint: `backend/app.py`). This is where the database (SQLite by default), OAuth config, and API routes live.
- `frontend/` — React app (created with `create-react-app`). Start the dev server with `npm start`.
- `esp32/` — ESP32 (PlatformIO/Arduino) code for the hardware that polls the backend for lock state.
- `docs/` — schematics and images used in the README and documentation.
- `LICENSE` — project license.
- `README.md` — this file.

## Quick run (development)

Overview: run the backend and frontend locally. The backend listens on port `5000` and the frontend dev server runs on `3000`. The frontend calls the backend (cross-origin) and the app uses Google Sign‑in for user authentication in development.

Prerequisites

- Python 3.10+ (the code was tested with Python 3.13 in this environment). You will create a venv for the backend.
- Node.js (14+ recommended) and npm for the frontend. If you are running Node 20+ and hit Webpack/OpenSSL errors, use `NODE_OPTIONS=--openssl-legacy-provider` when starting the frontend.
- Optional: PlatformIO/Arduino toolchain to compile/upload ESP32 firmware.

Backend (detailed)

1. Change into the backend folder and create a virtual environment:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip setuptools wheel
```

2. Install Python dependencies:

```bash
pip install -r requirements.txt || pip install flask flask-cors flask-session redis flask-sqlalchemy pymysql oauthlib requests cryptography gunicorn python-dotenv
```

Note: this repository includes a `Pipfile` — you may also use `pipenv` if preferred.

3. Create a local `.env` file in `backend/` (a template is below). The app loads environment variables at startup; make sure `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` are present for Google OAuth. For local development the file can include `OAUTHLIB_INSECURE_TRANSPORT=1` to allow HTTP redirects.

Example `backend/.env` (development):

```
BACKEND_URL=http://localhost:5000
FRONTEND_URL=http://localhost:3000
GOOGLE_CLIENT_ID=your-google-client-id.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=your-google-client-secret
OAUTHLIB_INSECURE_TRANSPORT=1
INSECURE=1
```

4. Start the backend (from `backend/` with the venv active):

```bash
source .venv/bin/activate
python app.py
```

You should see the Flask server start and bind to `http://127.0.0.1:5000`.

Frontend (detailed)

1. Open a new terminal and change into the frontend folder:

```bash
cd frontend
```

2. Install dependencies (if not already installed):

```bash
npm install
```

3. Start the dev server:

If you are using Node 20+ and encounter the OpenSSL error, run:

```bash
export NODE_OPTIONS=--openssl-legacy-provider
npm start
```

Otherwise, simply run:

```bash
npm start
```

The frontend runs on `http://localhost:3000`. It expects the backend at `http://localhost:5000` unless you changed `REACT_APP_BACKEND_URL` in `frontend/.env`.

Authentication and sessions

- The app uses server-side sessions (Flask-Session). For cross-origin local development, `INSECURE=1` in `backend/.env` will relax cookie `SameSite` and `Secure` restrictions so the browser will accept the session cookie from the backend while the frontend runs on a different port.
- Google Sign-In must be configured with the redirect URI `http://localhost:5000/api/auth/login/callback` in your Google Console for the client ID used in `.env`.
- For fast local testing there is a dev-only endpoint: `POST /api/auth/dev-login` (available when `INSECURE=1`) which will set a test session without Google.

Database

- The repo includes `instance/remote_door_lock.db` (SQLite) for quick local testing. The DB schema is in `backend/database_models.py` and contains `User` and `Lock` tables.
- To list registered users (from the project root):

```bash
cd backend
source .venv/bin/activate
python - <<'PY'
import sys
sys.path.append('.')
from database_models import db, User
from app import app
with app.app_context():
	print([u.email for u in User.query.all()])
PY
```

Troubleshooting

- If the frontend buttons are inactive, check the browser devtools Console and Network tab — authentication and CORS/session cookie issues are the most common causes.
- If you see `oauthlib.oauth2.rfc6749.errors.InsecureTransportError`, set `OAUTHLIB_INSECURE_TRANSPORT=1` in `backend/.env` for local testing (only). In production you must use HTTPS.
- If `flask_cors` raises a TypeError about `origins`, make sure `FRONTEND_URL` is defined in `.env` or `INSECURE=1` is used so CORS is configured permissively for local dev.

Optional: build and run with Docker

The repo contains `docker-compose` files in `backend/` for production deployment. If you change the Docker image name (I updated it to `nouyeutchuibrondon/remote-door-lock`), update the image on your Docker Hub or set the image value back to the original.

Contributing and author info

If you want me to add an AUTHORS file, add your name automatically to other metadata files, or commit these README edits to git, tell me and I'll do that next.

---

Created and written by [NouyeutchuiBrondon](https://github.com/NouyeutchuiBrondon) - [nouyeutchtui.brondon@ictuniversity.edu.cm](mailto:nouyeutchtui.brondon@ictuniversity.edu.cm).
# remote
