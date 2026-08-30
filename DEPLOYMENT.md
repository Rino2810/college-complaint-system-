# 🚀 Cloud Deployment Guide - CampusCare

This guide explains how to deploy **CampusCare (College Complaint Management System)** online for **24/7 access** using popular cloud hosting platforms.

---

## 🌟 Option 1: Render (Recommended - Free & Simplest)

Render provides free hosting for web services and natively supports FastAPI & Python.

### Step 1: Push Your Code to GitHub
1. Create a new repository on [GitHub](https://github.com/new).
2. Push your project code:
   ```bash
   git init
   git add .
   git commit -m "Initial commit for CampusCare"
   git branch -M main
   git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO_NAME.git
   git push -u origin main
   ```

### Step 2: Deploy on Render
1. Go to [Render Dashboard](https://dashboard.render.com/) and sign in with GitHub.
2. Click **New +** > **Web Service**.
3. Select your repository `campuscare-complaint-system`.
4. Render will auto-detect the configuration, or you can fill in:
   - **Name**: `campuscare-complaint-system`
   - **Environment**: `Python`
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `uvicorn backend.main:app --host 0.0.0.0 --port $PORT`
   - **Plan**: **Free**
5. Click **Create Web Service**.
6. In ~2 minutes, your live URL will be ready (e.g. `https://campuscare-complaint-system.onrender.com`).

---

## 🚂 Option 2: Railway (Fastest GitHub Sync)

Railway provides instant continuous deployment from GitHub.

1. Sign up at [Railway.app](https://railway.app/).
2. Click **+ New Project** -> **Deploy from GitHub repo**.
3. Select your repository.
4. Railway automatically detects `railway.json` / `Procfile` and builds the project.
5. In your project settings, click **Generate Domain** under Networking to get a public URL (e.g., `https://campuscare.up.railway.app`).

---

## 🪰 Option 3: Fly.io (Global Low-Latency Deployment)

Fly.io runs Docker containers close to your users.

1. Install the Fly CLI:
   - **Windows (PowerShell)**: `pwsh -c "iwr https://fly.io/install.ps1 -useb | iex"`
   - **Mac/Linux**: `curl -L https://fly.io/install.sh | sh`
2. Authenticate:
   ```bash
   fly auth login
   ```
3. In the project directory, run:
   ```bash
   fly launch
   ```
4. Follow the prompt to name your app and deploy. Fly uses the included `Dockerfile` and `fly.toml`.
5. View your deployed app:
   ```bash
   fly open
   ```

---

## 🐳 Option 4: Docker (Self-Hosted / VPS)

If you have a Linux VPS (DigitalOcean, Linode, AWS EC2, or campus server):

1. **Build image**:
   ```bash
   docker build -t campuscare .
   ```
2. **Run container**:
   ```bash
   docker run -d -p 8000:8000 -v campuscare_data:/app/uploads --name campuscare campuscare
   ```
3. Access at `http://YOUR_SERVER_IP:8000`.

---

## 🔑 Default Admin & Demo Credentials
Once deployed, log in using:
- **Admin**: `admin@campus.edu` / `password123`
- **IT Staff**: `dr.vance@campus.edu` / `password123`
- **Infra Staff**: `sarah.j@campus.edu` / `password123`
- **Student**: `alex.student@campus.edu` / `password123`
