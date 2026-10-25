FROM python:3.12-slim
WORKDIR /app
RUN useradd --create-home --uid 10001 riviera && mkdir /data && chown riviera:riviera /data
COPY --chown=riviera:riviera app /app/app
COPY --chown=riviera:riviera data /app/data
COPY --chown=riviera:riviera scripts/smoke_demo.py /app/scripts/smoke_demo.py
USER riviera
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 HOST=0.0.0.0 PORT=8000 DATABASE_PATH=/data/riviera.db
EXPOSE 8000
CMD ["python", "-m", "app.server"]
