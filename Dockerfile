FROM python:3.12-slim AS build
WORKDIR /build
COPY scripts/runtime.py scripts/release.py scripts/
COPY site/ site/
RUN python scripts/runtime.py && python scripts/release.py

FROM python:3.12-slim
WORKDIR /app
COPY --from=build /build/site /app/site
COPY scripts/serve.py /app/serve.py
ENV PYTHONUNBUFFERED=1
RUN useradd --system --no-create-home appuser
USER appuser
EXPOSE 8080
CMD ["python", "/app/serve.py"]
