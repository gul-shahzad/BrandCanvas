# agents/Dockerfile
FROM python:3.12-slim
WORKDIR /app

# Create a non-root user and switch to it
RUN adduser --disabled-password --gecos "" myuser && chown -R myuser:myuser /app

# Set up environment variables for user-site packages
ENV PATH="/home/myuser/.local/bin:$PATH"
ENV PYTHONUSERBASE="/home/myuser/.local"

ENV GOOGLE_GENAI_USE_VERTEXAI=1

# Install uv
RUN pip install uv google-adk

# Copy project files
COPY --chown=myuser:myuser ./ /app/

# Install dependencies as myuser
USER myuser
RUN uv sync --frozen --no-dev

EXPOSE 8000

# Run the ADK web UI
CMD ["/bin/sh", "-c", "exec adk web --host=0.0.0.0 --port=8000 --artifact_service_uri=gs://${GCS_BUCKET_NAME} ."]
