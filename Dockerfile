FROM python:3-alpine
# The date keys the build cache so this layer installs today's OS fixes; AppJet keeps it current on deploy.
RUN echo "os-refresh 2026-12-18" && apk upgrade --no-cache
WORKDIR /app
COPY . .
RUN [ -f requirements.txt ] && pip install --no-cache-dir -r requirements.txt || true
ENV PORT=3000
EXPOSE 3000
# IMPORTANT: your app MUST bind 0.0.0.0 and read os.environ['PORT'].
RUN mkdir -p /app /home/appjet && chown -R 10001:10001 /app /home/appjet
ENV HOME=/home/appjet
USER 10001:10001
CMD ["python3", "-m", "calculator.server"]
