# Q-Pix Local Agent — Docker build
# Use this if you want to containerize the web UI.
# Note: Desktop control (mouse/screenshot) requires X11/Windows display,
# so Docker is best for the web API + browser tools on Linux.
# For local Windows desktop control, run natively with install.bat.

FROM python:3.11-slim

WORKDIR /app

# System dependencies for Playwright
RUN apt-get update && apt-get install -y \
    wget \
    gnupg \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Install Playwright Chromium
RUN playwright install chromium

# Copy application
COPY app.py .
COPY templates/ ./templates/
COPY scripts/ ./scripts/

# Environment
# Set QPIX_REQUIRE_AUTH=1 and provide QPIX_PASSWORD at runtime via docker run -e or .env file.
# Never commit real passwords to this file.
ENV QPIX_REQUIRE_AUTH=0
ENV QPIX_USERNAME=admin
ENV QPIX_DEVICE_PROFILE=medium

EXPOSE 5000

CMD ["python", "app.py"]
