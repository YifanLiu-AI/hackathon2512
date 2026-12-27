FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONUTF8=1
WORKDIR /app
COPY src/argus/__init__.py src/argus/__main__.py src/argus/folder.py src/argus/inspector.py src/argus/runtime.py /app/argus/
COPY examples/response.md /app/examples/
COPY LICENSE /app/
USER 65534:65534
ENTRYPOINT ["python", "-m", "argus"]
CMD ["--inspect", "examples/response.md", "--strict"]
