FROM python:3.13-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /lab
COPY --chown=65532:65532 app app
COPY --chown=65532:65532 tools tools
USER 65532:65532
EXPOSE 8080
CMD ["python", "-m", "app.server"]
