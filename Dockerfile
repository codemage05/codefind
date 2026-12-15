FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8000
COPY requirements-web.txt .
RUN python -m pip install --no-cache-dir -r requirements-web.txt
COPY api.py snapshot.py codefind.py checksums.json requests-source.zip ./
COPY upstream ./upstream
COPY web ./web
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=4s --start-period=10s CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.environ['PORT']+'/api/health',timeout=3)"
CMD ["sh", "-c", "exec python -m uvicorn api:app --host 0.0.0.0 --port \"$PORT\" --no-access-log"]
